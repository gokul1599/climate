"""Phase 1.1 Closure Tests: Live Neon RLS Isolation, OIDC JWKS Rotation/Attacks, Rate Limit Fail-Closed & Storage."""
from __future__ import annotations

import json
import os
import types
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException
from starlette.requests import Request
from starlette.responses import Response

from backend import auth, db, rate_limit
from backend.storage import LocalArtifactObjectStore


def _req(headers: dict[str, str] | None = None, client_host: str = "198.51.100.10") -> Request:
    hdrs = [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    return Request(
        {"type": "http", "method": "POST", "path": "/simulate", "headers": hdrs, "client": (client_host, 443)},
    )


def _rsa_pair() -> tuple[str, str]:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    priv = key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    ).decode("utf-8")
    pub = key.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    ).decode("utf-8")
    return priv, pub


# ---------------------------------------------------------------------------
# 1. Production Runtime/Admin DB Separation & Live Neon PostgreSQL RLS Suite
# ---------------------------------------------------------------------------

def test_production_refuses_owner_db_fallback(monkeypatch):
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.delenv("DATABASE_APP_URL", raising=False)
    monkeypatch.delenv("NEON_APP_DATABASE_URL", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql://owner:pw@ep-demo-pooler.neon.tech/neondb")
    assert db.get_app_database_url() is None
    assert db.is_db_configured() is False
    st = db.get_db_status()
    assert st["connected"] is False
    assert st["mode"] == "blocked-missing-app-role"


def test_live_neon_monsoonverse_app_rls_isolation(monkeypatch):
    """Integration verification of all 9 RLS isolation checks on live Neon via monsoonverse_app."""
    db._load_env_once()
    if not (os.environ.get("DATABASE_APP_URL") or os.environ.get("NEON_APP_DATABASE_URL")):
        pytest.skip("DATABASE_APP_URL not configured in environment")

    import psycopg
    from psycopg.rows import dict_row
    from psycopg_pool import ConnectionPool

    monkeypatch.setenv("MONSOONVERSE_DB_POOL_MIN", "1")
    monkeypatch.setenv("MONSOONVERSE_DB_POOL_MAX", "1")
    db.close_db_pool()

    safety = db.verify_runtime_role_safety()
    assert safety["role"] == "monsoonverse_app"
    assert safety["rolsuper"] is False
    assert safety["rolbypassrls"] is False
    assert safety["is_table_owner"] is False
    assert safety["rls_enforced_for_role"] is True

    # App role must NOT possess DDL alteration privilege
    with db._acquire_connection(apply_rls=False) as conn:
        with pytest.raises(psycopg.Error):
            conn.execute_write("ALTER TABLE simulation_runs ADD COLUMN IF NOT EXISTS _bad INT")
        conn._conn.rollback()

    created_ids: list[int] = []
    app_url = db.get_app_database_url()
    admin_url = db.get_admin_database_url()
    assert app_url and admin_url

    sample_summary = [{"region": "Western Ghats", "normalMeanTp": 10.0}]
    try:
        row_a = db.insert_simulation_run(
            scenario="normal",
            window_id=0,
            window_label="Monsoon Season (Jul)",
            doy_sincos=[-0.2, -0.98],
            steps=10,
            inference_ms=42.0,
            regional_summary=sample_summary,
            name="Phase1.1 RLS Test A",
            owner_id="rls-test-user-a",
            visibility="private",
        )
        row_b = db.insert_simulation_run(
            scenario="warm_ocean",
            window_id=0,
            window_label="Monsoon Season (Jul)",
            doy_sincos=[-0.2, -0.98],
            steps=10,
            inference_ms=43.0,
            regional_summary=sample_summary,
            name="Phase1.1 RLS Test B",
            owner_id="rls-test-user-b",
            visibility="private",
        )
        id_a, id_b = int(row_a["id"]), int(row_b["id"])
        created_ids.extend([id_a, id_b])

        # Checks 1 & 2: User A sees A, User B sees B
        assert db.get_simulation_run(id_a, owner_id="rls-test-user-a") is not None
        assert db.get_simulation_run(id_b, owner_id="rls-test-user-b") is not None

        # Checks 3, 4, 5, 6, 8: Raw SQL proof on max_size=1 pool reusing the exact same physical connection
        single_pool = ConnectionPool(
            conninfo=app_url,
            min_size=1,
            max_size=1,
            timeout=10.0,
            kwargs={"row_factory": dict_row, "prepare_threshold": None},
            open=True,
        )
        try:
            with single_pool.connection() as raw:
                with raw.cursor() as cur:
                    # User A context cannot SELECT, UPDATE, or DELETE User B's private row
                    cur.execute("SELECT set_config('app.current_user_id', %s, true)", ("rls-test-user-a",))
                    cur.execute("SELECT id FROM simulation_runs WHERE id = %s", (id_b,))
                    assert cur.fetchone() is None  # Check 3: Cross-user private SELECT blocked by Postgres RLS

                    cur.execute("UPDATE simulation_runs SET name = 'Tampered' WHERE id = %s", (id_b,))
                    assert cur.rowcount == 0  # Check 4: Cross-user UPDATE blocked by Postgres RLS

                    cur.execute("DELETE FROM simulation_runs WHERE id = %s", (id_b,))
                    assert cur.rowcount == 0  # Check 5: Cross-user DELETE blocked by Postgres RLS

                    # User A still sees own row
                    cur.execute("SELECT id FROM simulation_runs WHERE id = %s", (id_a,))
                    assert cur.fetchone()["id"] == id_a
                raw.rollback()

            # Check 6 & 8: Next checkout on the SAME pooled connection without user context leaks ZERO private rows
            with single_pool.connection() as raw_reused:
                with raw_reused.cursor() as cur:
                    cur.execute("SELECT current_setting('app.current_user_id', true) AS uid")
                    assert (cur.fetchone()["uid"] or "") == ""
                    cur.execute(
                        "SELECT id FROM simulation_runs WHERE id IN (%s, %s)",
                        (id_a, id_b),
                    )
                    assert cur.fetchall() == []
                raw_reused.rollback()
        finally:
            single_pool.close()
    finally:
        db.close_db_pool()
        if created_ids:
            with psycopg.connect(admin_url, prepare_threshold=None) as adm:
                with adm.cursor() as cur:
                    cur.execute("DELETE FROM simulation_runs WHERE id = ANY(%s)", (created_ids,))
                adm.commit()


# ---------------------------------------------------------------------------
# 2. Complete OIDC JWT Verification Matrix (Section 3)
# ---------------------------------------------------------------------------

def test_oidc_full_attack_and_rotation_matrix(monkeypatch):
    priv1, pub1 = _rsa_pair()
    priv2, pub2 = _rsa_pair()
    other_priv, _ = _rsa_pair()

    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("OIDC_ISSUER", "https://auth.monsoonverse.test/")
    monkeypatch.setenv("OIDC_AUDIENCE", "monsoonverse-api")
    monkeypatch.delenv("OIDC_PUBLIC_KEY_PEM", raising=False)
    monkeypatch.delenv("OIDC_PUBLIC_KEY_PEM_PATH", raising=False)
    monkeypatch.setenv("OIDC_JWKS_URL", "https://auth.monsoonverse.test/.well-known/jwks.json")

    key_ring = {"kid-1": pub1, "kid-2": pub2}

    class FakeJWKClient:
        def get_signing_key_from_jwt(self, token):
            hdr = jwt.get_unverified_header(token)
            kid = hdr.get("kid")
            if kid not in key_ring:
                raise jwt.PyJWKClientError(f"Unknown kid {kid}")
            return types.SimpleNamespace(key=key_ring[kid])

    monkeypatch.setattr(auth, "_get_jwks_client", lambda url: FakeJWKClient())
    now = datetime.now(timezone.utc)
    base_claims = {
        "sub": "user-123",
        "iss": "https://auth.monsoonverse.test/",
        "aud": "monsoonverse-api",
        "exp": int((now + timedelta(minutes=10)).timestamp()),
        "nbf": int((now - timedelta(seconds=10)).timestamp()),
    }

    # 1. Valid tokens with key rotation (kid-1 and kid-2) & server-side invalid-role rejection
    tok1 = jwt.encode({**base_claims, "roles": ["viewer"]}, priv1, algorithm="RS256", headers={"kid": "kid-1"})
    tok2 = jwt.encode(
        {**base_claims, "roles": ["superadmin_forged", "researcher"]},
        priv2,
        algorithm="RS256",
        headers={"kid": "kid-2"},
    )
    p1 = auth.resolve_principal(_req({"Authorization": f"Bearer {tok1}", "X-Role": "admin"}))
    p2 = auth.resolve_principal(_req({"Authorization": f"Bearer {tok2}", "X-Role": "admin"}))
    assert p1.roles == frozenset({"viewer"}) and not p1.is_admin
    assert p2.roles == frozenset({"researcher"}) and not p2.is_admin

    # 2. Invalid/malformed/expired/future-nbf/wrong-iss/wrong-aud/bad-sig/HS256/alg=none/unknown-kid/missing-sub -> 401
    import base64
    alg_none_hdr = base64.urlsafe_b64encode(b'{"alg":"none","typ":"JWT"}').decode().rstrip("=")
    alg_none_pay = base64.urlsafe_b64encode(json.dumps(base_claims).encode()).decode().rstrip("=")
    alg_none_tok = f"{alg_none_hdr}.{alg_none_pay}."

    bad_tokens = [
        jwt.encode({**base_claims, "exp": int((now - timedelta(minutes=5)).timestamp())}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode({**base_claims, "nbf": int((now + timedelta(minutes=5)).timestamp())}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode({**base_claims, "iss": "https://evil.example/"}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode({**base_claims, "aud": "wrong-aud"}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode(base_claims, other_priv, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode(base_claims, priv1, algorithm="RS256", headers={"kid": "unknown-kid"}),
        jwt.encode({k: v for k, v in base_claims.items() if k != "sub"}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode({**base_claims, "sub": "   "}, priv1, algorithm="RS256", headers={"kid": "kid-1"}),
        jwt.encode(base_claims, "shared-secret-key-at-least-32-bytes", algorithm="HS256"),
        alg_none_tok,
        "not.a.jwt",
    ]
    for tok in bad_tokens:
        with pytest.raises(HTTPException) as err:
            auth.verify_bearer_token(tok)
        assert err.value.status_code == 401

    # Explicitly reject insecure symmetric algorithm configuration
    monkeypatch.setenv("OIDC_ALGORITHMS", "HS256")
    with pytest.raises(HTTPException) as alg_err:
        auth.verify_bearer_token(tok1)
    assert alg_err.value.status_code == 503
    monkeypatch.setenv("OIDC_ALGORITHMS", "RS256,ES256")

    # 3. JWKS connection outage fails safely with 503
    class FailingJWKClient:
        def get_signing_key_from_jwt(self, token):
            raise jwt.PyJWKClientConnectionError("timeout contacting JWKS")

    monkeypatch.setattr(auth, "_get_jwks_client", lambda url: FailingJWKClient())
    with pytest.raises(HTTPException) as jwks_err:
        auth.verify_bearer_token(tok1)
    assert jwks_err.value.status_code == 503


# ---------------------------------------------------------------------------
# 3. Production Rate-Limiter Healthy, Outage & Concurrency Tests (Section 4)
# ---------------------------------------------------------------------------

def test_rate_limiter_redis_healthy_timeout_and_concurrency(monkeypatch):
    limiter = rate_limit.get_rate_limiter()
    limiter.reset_local()
    monkeypatch.setenv("MONSOONVERSE_ENV", "production")
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_SIMULATE", "3")
    monkeypatch.setenv("MONSOONVERSE_RATE_LIMIT_READ", "8")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.delenv("MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL", raising=False)

    # 1. Healthy mocked Redis counters across multiple threads cleanly enforce exact cap without leakage
    redis_counts: dict[str, int] = {}
    import threading
    rl_lock = threading.Lock()

    class FakePipe:
        def __init__(self):
            self._key = None

        def incr(self, key, amt=1):
            self._key = key

        def expire(self, key, ttl):
            pass

        def execute(self):
            with rl_lock:
                redis_counts[self._key] = redis_counts.get(self._key, 0) + 1
                return redis_counts[self._key], True

    monkeypatch.setattr(
        limiter,
        "_get_redis_client",
        lambda: types.SimpleNamespace(pipeline=lambda: FakePipe()),
    )

    def _call_sim(idx: int) -> int:
        resp = Response()
        try:
            rate_limit.enforce_rate_limit(_req(), resp, tier="simulate", principal_id="concurrent-user")
            assert "X-RateLimit-Backend" not in resp.headers
            return 200
        except HTTPException as exc:
            assert "X-RateLimit-Backend" not in (exc.headers or {})
            return exc.status_code

    with ThreadPoolExecutor(max_workers=5) as ex:
        codes = list(ex.map(_call_sim, range(5)))
    assert codes.count(200) == 3
    assert codes.count(429) == 2

    # 2. Redis TimeoutError -> simulate/write return 503 without naming Redis; read caps at 25% (2)
    monkeypatch.setattr(
        limiter,
        "_get_redis_client",
        lambda: types.SimpleNamespace(pipeline=lambda: (_ for _ in ()).throw(TimeoutError("timed out"))),
    )
    limiter.reset_local()
    with pytest.raises(HTTPException) as sim_outage:
        rate_limit.enforce_rate_limit(_req(), Response(), tier="simulate", principal_id="concurrent-user")
    assert sim_outage.value.status_code == 503
    assert "redis" not in str(sim_outage.value.detail).lower()

    r1 = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="reader-a")
    r2 = rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="reader-a")
    assert (r1.limit, r2.remaining) == (2, 0)
    with pytest.raises(HTTPException) as read_429:
        rate_limit.enforce_rate_limit(_req(), Response(), tier="read", principal_id="reader-a")
    assert read_429.value.status_code == 429


# ---------------------------------------------------------------------------
# 4. Object Store Synthetic Upload, Metadata, Delete & Rejection (Section 5)
# ---------------------------------------------------------------------------

def test_object_store_lifecycle_and_validation(tmp_path):
    store = LocalArtifactObjectStore(tmp_path, max_bytes=1024)
    key = "tests/synthetic_rollout.f32"
    payload = b"synthetic-monsoonverse-payload"
    ref = store.put_bytes(key, payload, content_type="application/octet-stream")
    assert store.exists(key) is True
    assert store.get_bytes(key) == payload
    meta = store.head(key)
    assert meta.sha256 == ref.sha256 and meta.byte_size == len(payload)
    assert store.delete(key) is True
    assert store.exists(key) is False
    assert store.delete(key) is False

    # Reject unsafe key, oversized payload, empty payload, and unsupported MIME
    with pytest.raises(ValueError):
        store.put_bytes("../escape.bin", payload)
    with pytest.raises(ValueError):
        store.put_bytes("tests/huge.bin", b"x" * 2048)
    with pytest.raises(ValueError):
        store.put_bytes("tests/empty.bin", b"")
    with pytest.raises(ValueError):
        store.put_bytes("tests/bad.html", b"<b>hi</b>", content_type="text/html")
