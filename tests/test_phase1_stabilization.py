"""Phase 1 stabilization tests: concurrency, DB pooling, OIDC JWT auth, RLS, rate limiting, providers, storage."""
from __future__ import annotations

import asyncio
import json
import threading
import time
import types
from datetime import datetime, timedelta, timezone

import jwt
import numpy as np
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from backend import api, auth, db, rate_limit
from backend.contracts import INDIA_DOMAIN_BOUNDS, TemporalClass
from backend.inference_runtime import InferenceOverloadedError, InferenceRuntime
from backend.providers import (
    ECMWFOpenForecastAdapter,
    IMDPointObservationAdapter,
    ProviderError,
    ProviderErrorKind,
    ProviderRegistry,
    ProviderRequest,
)
from backend.storage import LocalArtifactObjectStore


def _req(
    method: str = "GET",
    path: str = "/api/simulations",
    body: dict | None = None,
    headers: dict[str, str] | None = None,
    client_host: str = "127.0.0.10",
) -> Request:
    raw = json.dumps(body).encode("utf-8") if body is not None else b""
    hdr_list = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    return Request(
        {
            "type": "http",
            "method": method,
            "path": path,
            "headers": hdr_list,
            "client": (client_host, 12345),
        },
        receive,
    )


def _generate_rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv_pem = key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    ).decode("utf-8")
    pub_pem = key.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("utf-8")
    return priv_pem, pub_pem


# ---------------------------------------------------------------------------
# 1. Inference Threadpool Isolation & Bounded Concurrency
# ---------------------------------------------------------------------------

def test_inference_runtime_runs_off_event_loop_and_bounds_concurrency():
    main_loop_thread = threading.current_thread().ident
    worker_threads: list[int | None] = []

    def slow_predict(x: int) -> int:
        worker_threads.append(threading.current_thread().ident)
        time.sleep(0.05)
        return x * 2

    runtime = InferenceRuntime(max_concurrent=2, acquire_timeout_s=0.08)

    async def _scenario():
        ticks = 0

        async def heartbeat():
            nonlocal ticks
            for _ in range(5):
                await asyncio.sleep(0.01)
                ticks += 1

        res_a, res_b, _ = await asyncio.gather(
            runtime.run_blocking(slow_predict, 3),
            runtime.run_blocking(slow_predict, 5),
            heartbeat(),
        )
        assert (res_a, res_b) == (6, 10)
        assert ticks == 5  # Event loop stayed unblocked during worker sleep
        assert all(tid is not None and tid != main_loop_thread for tid in worker_threads)

        # Saturate capacity=2 so 3rd request hits bounded InferenceOverloadedError cleanly
        with pytest.raises(InferenceOverloadedError):
            await asyncio.gather(
                runtime.run_blocking(lambda: time.sleep(0.25) or 1),
                runtime.run_blocking(lambda: time.sleep(0.25) or 2),
                runtime.run_blocking(lambda: 3),
            )

    asyncio.run(_scenario())


# ---------------------------------------------------------------------------
# 2. DB Pool Config & Neon PgBouncer Awareness
# ---------------------------------------------------------------------------

def test_db_pool_detects_neon_pooler_and_manages_lifecycle(monkeypatch):
    monkeypatch.delenv("DATABASE_APP_URL", raising=False)
    monkeypatch.delenv("NEON_APP_DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://user:pass@ep-demo-pooler.us-east-2.aws.neon.tech/neondb?sslmode=require",
    )
    cfg = db._pool_config(db.get_database_url() or "")
    assert cfg["neon_pooler"] is True
    assert cfg["prepare_threshold"] is None
    assert cfg["min_size"] == 0
    assert cfg["max_size"] <= 4

    direct = db._pool_config("postgresql://user:pass@db.internal:5432/monsoon")
    assert direct["neon_pooler"] is False
    assert direct["prepare_threshold"] == 5

    # Mock psycopg_pool cleanly to verify startup, RLS set_config, rollback clear, and shutdown
    calls: list[str] = []

    class FakeCursor:
        description = [("id",)]

        def execute(self, sql, params=()):
            calls.append(f"SQL:{sql}:{params}")

        def fetchone(self):
            return {"id": 1}

        def fetchall(self):
            return []

        def close(self):
            pass

        rowcount = 1

    class FakeConn:
        def cursor(self):
            return FakeCursor()

        def commit(self):
            calls.append("COMMIT")

        def rollback(self):
            calls.append("ROLLBACK")

        def close(self):
            calls.append("CLOSE")

    class FakeCtx:
        def __enter__(self):
            return FakeConn()

        def __exit__(self, *args):
            return False

    class FakePool:
        def __init__(self, **kwargs):
            calls.append(f"POOL_INIT:{kwargs['max_size']}:{kwargs['kwargs']['prepare_threshold']}")

        def connection(self):
            return FakeCtx()

        def close(self):
            calls.append("POOL_CLOSE")

    fake_pool_mod = types.ModuleType("psycopg_pool")
    fake_pool_mod.ConnectionPool = FakePool  # type: ignore[attr-defined]
    monkeypatch.setitem(__import__("sys").modules, "psycopg_pool", fake_pool_mod)
    db.close_db_pool()

    with db._acquire_connection(user_id="alice", bypass_rls=False) as conn:
        assert conn.fetch_one("SELECT 1 AS id") == {"id": 1}
    db.close_db_pool()

    assert any(c.startswith("POOL_INIT:4:None") for c in calls)
    assert any("set_config('app.current_user_id'" in c and "'alice'" in c for c in calls)
    assert "ROLLBACK" in calls  # Defensive session state cleanup on return to pool
    assert "POOL_CLOSE" in calls


# ---------------------------------------------------------------------------
# 3. OIDC JWT Verification, RBAC & Cross-User Simulation Ownership Isolation
# ---------------------------------------------------------------------------

def test_oidc_jwt_verification_and_client_role_spoof_rejection(monkeypatch):
    priv_pem, pub_pem = _generate_rsa_pair()
    other_priv, _ = _generate_rsa_pair()

    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("OIDC_ISSUER", "https://auth.monsoonverse.test/")
    monkeypatch.setenv("OIDC_AUDIENCE", "monsoonverse-api")
    monkeypatch.setenv("OIDC_PUBLIC_KEY_PEM", pub_pem)

    # Missing token rejected in production with 401
    with pytest.raises(HTTPException) as exc_missing:
        auth.resolve_principal(_req())
    assert exc_missing.value.status_code == 401

    # Valid RS256 token signed by trusted key succeeds; forged X-Role header ignored
    now = datetime.now(timezone.utc)
    alice_jwt = jwt.encode(
        {
            "sub": "user-alice",
            "iss": "https://auth.monsoonverse.test/",
            "aud": "monsoonverse-api",
            "exp": int((now + timedelta(minutes=10)).timestamp()),
            "roles": ["researcher"],
        },
        priv_pem,
        algorithm="RS256",
    )
    principal = auth.resolve_principal(
        _req(headers={"Authorization": f"Bearer {alice_jwt}", "X-Role": "admin"})
    )
    assert principal.user_id == "user-alice"
    assert principal.is_admin is False
    assert principal.has_permission("simulation:create")

    # Wrong signature, wrong issuer, wrong audience, and expired token must all return 401
    for bad_token in [
        jwt.encode(
            {"sub": "alice", "iss": "https://auth.monsoonverse.test/", "aud": "monsoonverse-api", "exp": int((now + timedelta(minutes=10)).timestamp())},
            other_priv,
            algorithm="RS256",
        ),
        jwt.encode(
            {"sub": "alice", "iss": "https://evil.example/", "aud": "monsoonverse-api", "exp": int((now + timedelta(minutes=10)).timestamp())},
            priv_pem,
            algorithm="RS256",
        ),
        jwt.encode(
            {"sub": "alice", "iss": "https://auth.monsoonverse.test/", "aud": "wrong-aud", "exp": int((now + timedelta(minutes=10)).timestamp())},
            priv_pem,
            algorithm="RS256",
        ),
        jwt.encode(
            {"sub": "alice", "iss": "https://auth.monsoonverse.test/", "aud": "monsoonverse-api", "exp": int((now - timedelta(minutes=5)).timestamp())},
            priv_pem,
            algorithm="RS256",
        ),
    ]:
        with pytest.raises(HTTPException) as bad_exc:
            auth.verify_bearer_token(bad_token)
        assert bad_exc.value.status_code == 401


def test_cross_user_mutation_blocked_and_admin_allowed(monkeypatch):
    priv_pem, pub_pem = _generate_rsa_pair()
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("OIDC_ISSUER", "https://auth.monsoonverse.test/")
    monkeypatch.setenv("OIDC_AUDIENCE", "monsoonverse-api")
    monkeypatch.setenv("OIDC_PUBLIC_KEY_PEM", pub_pem)
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_MODE", "disabled")  # prod ignores disabled
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL", "true")

    now = int((datetime.now(timezone.utc) + timedelta(minutes=10)).timestamp())
    alice_tok = jwt.encode(
        {"sub": "alice", "iss": "https://auth.monsoonverse.test/", "aud": "monsoonverse-api", "exp": now, "roles": ["researcher"]},
        priv_pem,
        algorithm="RS256",
    )
    bob_tok = jwt.encode(
        {"sub": "bob", "iss": "https://auth.monsoonverse.test/", "aud": "monsoonverse-api", "exp": now, "roles": ["researcher"]},
        priv_pem,
        algorithm="RS256",
    )
    admin_tok = jwt.encode(
        {"sub": "ops-admin", "iss": "https://auth.monsoonverse.test/", "aud": "monsoonverse-api", "exp": now, "roles": ["admin"]},
        priv_pem,
        algorithm="RS256",
    )

    store: dict[int, dict] = {
        42: {
            "id": 42,
            "name": "Alice Private Run",
            "owner_id": "alice",
            "visibility": "private",
        },
        43: {
            "id": 43,
            "name": "Alice Public Run",
            "owner_id": "alice",
            "visibility": "public",
        },
    }
    monkeypatch.setattr(api, "is_db_configured", lambda: True)
    monkeypatch.setattr(
        api,
        "get_simulation_run",
        lambda run_id, owner_id=None, is_admin=False: (
            store.get(run_id)
            if is_admin or (store.get(run_id, {}).get("visibility") == "public") or (store.get(run_id, {}).get("owner_id") == owner_id)
            else None
        ),
    )
    monkeypatch.setattr(
        api,
        "update_simulation_run",
        lambda run_id, name=None, notes=None, owner_id=None, is_admin=False: {
            **store[run_id],
            "name": name or store[run_id]["name"],
        },
    )

    # Bob cannot read nor discover Alice's private run (404 prevents private-ID enumeration)
    with pytest.raises(HTTPException) as bob_read:
        api.get_simulation(42, _req(headers={"Authorization": f"Bearer {bob_tok}"}), Response())
    assert bob_read.value.status_code == 404

    with pytest.raises(HTTPException) as bob_patch_priv:
        asyncio.run(
            api.patch_simulation(
                42,
                _req("PATCH", body={"name": "Hijacked"}, headers={"Authorization": f"Bearer {bob_tok}"}),
                Response(),
            )
        )
    assert bob_patch_priv.value.status_code == 404

    # Bob also cannot mutate Alice's public run (403 Forbidden by ownership guard)
    with pytest.raises(HTTPException) as bob_patch_pub:
        asyncio.run(
            api.patch_simulation(
                43,
                _req("PATCH", body={"name": "Hijacked"}, headers={"Authorization": f"Bearer {bob_tok}"}),
                Response(),
            )
        )
    assert bob_patch_pub.value.status_code == 403

    # Alice can patch her own run; admin can also patch
    ok_alice = asyncio.run(
        api.patch_simulation(
            42,
            _req("PATCH", body={"name": "Alice Updated"}, headers={"Authorization": f"Bearer {alice_tok}"}),
            Response(),
        )
    )
    assert ok_alice["updated"] is True
    ok_admin = asyncio.run(
        api.patch_simulation(
            42,
            _req("PATCH", body={"name": "Admin Audited"}, headers={"Authorization": f"Bearer {admin_tok}"}),
            Response(),
        )
    )
    assert ok_admin["updated"] is True


# ---------------------------------------------------------------------------
# 4. Rate Limiting & Redis Outage Fail-Safe Fallback
# ---------------------------------------------------------------------------

def test_rate_limiter_enforces_429_and_redis_outage_degraded_cap(monkeypatch):
    limiter = rate_limit.get_rate_limiter()
    limiter.reset_local()
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_WRITE", "4")
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_READ", "8")
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.delenv("MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL", raising=False)

    # Sensitive/expensive tiers fail closed (503) in production when distributed Redis is unavailable
    with pytest.raises(HTTPException) as exc_503:
        rate_limit.enforce_rate_limit(_req(), Response(), tier="write", principal_id="alice")
    assert exc_503.value.status_code == 503
    assert int(exc_503.value.headers["Retry-After"]) >= 1

    # Read tier uses stricter 25% local-degraded cap (2) when Redis unavailable
    r1 = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="alice")
    assert r1.backend == "local-degraded"
    assert r1.limit == 2
    r2 = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="alice")
    assert r2.remaining == 0

    with pytest.raises(HTTPException) as err_429:
        rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="alice")
    assert err_429.value.status_code == 429
    assert int(err_429.value.headers["Retry-After"]) >= 1

    # Different principal remains isolated
    r_bob = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="bob")
    assert r_bob.allowed is True

    # Simulate Redis throwing ConnectionError -> read uses degraded cap; simulate fails closed 503
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setattr(
        limiter,
        "_get_redis_client",
        lambda: types.SimpleNamespace(
            pipeline=lambda: (_ for _ in ()).throw(ConnectionError("redis down"))
        ),
    )
    limiter.reset_local()
    with pytest.raises(HTTPException) as sim_503:
        rate_limit.enforce_rate_limit(_req(), Response(), tier="simulate", principal_id="carol")
    assert sim_503.value.status_code == 503
    degraded_read = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="carol")
    assert degraded_read.backend == "local-degraded"


# ---------------------------------------------------------------------------
# 5. Provider Adapters & Storage Foundations
# ---------------------------------------------------------------------------

def test_provider_adapters_normalize_without_cross_provider_overwrite():
    imd = IMDPointObservationAdapter()
    ecmwf = ECMWFOpenForecastAdapter()
    reg = ProviderRegistry()
    reg.register(imd)
    reg.register(ecmwf)

    now_ist = (datetime.now(timezone(timedelta(hours=5, minutes=30))) - timedelta(hours=1)).isoformat()
    imd_data = imd.parse_and_normalize(
        {"observations": [{"station_id": "43295", "observed_ist": now_ist, "temp_c": 26.4, "rainfall_mm": 12.0}]},
        ProviderRequest(dataset_id="aws-current-weather", variables=["t2m", "tp"], lat=12.97, lon=77.59),
    )
    assert imd_data.provenance.temporal_class == TemporalClass.OBSERVATION
    assert imd_data.provenance.valid_from_utc is not None
    assert imd_data.provenance.valid_from_utc.tzinfo == timezone.utc
    reg.store_dataset("imd-india", imd_data)

    ecmwf_data = ecmwf.parse_and_normalize(
        {
            "issued_utc": datetime.now(timezone.utc).isoformat(),
            "steps": [{"lead_hours": 24, "t2m": 300.15, "msl": 100900.0}],
        },
        ProviderRequest(dataset_id="ifs-0p25-india", variables=["t2m", "msl"], lat=13.0, lon=77.5),
    )
    assert ecmwf_data.provenance.temporal_class == TemporalClass.FORECAST
    assert ecmwf_data.records[0]["value"] == pytest.approx(27.0, abs=1e-3)
    assert ecmwf_data.records[1]["value"] == pytest.approx(1009.0, abs=1e-3)

    # Error classification & cross-provider protection
    rate_err = imd.classify_http_error("imd-india", 429, {"Retry-After": "45"})
    assert rate_err.kind == ProviderErrorKind.RATE_LIMITED and rate_err.retry_after_s == 45
    with pytest.raises(ProviderError, match="isolation violation"):
        reg.store_dataset("ecmwf-open-data", imd_data)


def test_local_object_store_sha256_and_path_traversal_guard(tmp_path):
    store = LocalArtifactObjectStore(tmp_path)
    arr = np.zeros((10, 6, 32, 36), dtype=np.float32).tobytes()
    ref = store.put_bytes("forecasts/ifs/sample.bin", arr, content_type="application/octet-stream")
    assert store.exists("forecasts/ifs/sample.bin")
    assert ref.byte_size == len(arr)
    assert store.get_bytes("forecasts/ifs/sample.bin") == arr

    with pytest.raises(ValueError, match="Unsafe object key"):
        store.put_bytes("../../outside.bin", b"bad")
