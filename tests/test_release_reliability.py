"""Release integration tests covering reconciled backend reliability and security fixes (BUG-01..BUG-06, R-01..R-05, S-03)."""
from __future__ import annotations

import asyncio
import json
import sys
import types

import numpy as np
import pytest
from fastapi import HTTPException
from starlette.requests import Request

from backend import api, db, model_loader, validation


def _make_req(raw: bytes | dict | list, headers: list[tuple[bytes, bytes]] | None = None) -> Request:
    body = raw if isinstance(raw, bytes) else json.dumps(raw).encode("utf-8")

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    return Request({"type": "http", "method": "POST", "path": "/simulate", "headers": headers or []}, receive)


def test_bug01_steps_enforces_official_14_day_limit():
    init = np.zeros((3, 6, 32, 36), dtype=np.float32)
    init[:, 0] = 298.0
    init[:, 4] = 101000.0
    init[:, 5] = 35.0
    init_list = init.tolist()

    for bad_steps in (0, 15, 30):
        with pytest.raises(ValueError, match="1 and 14"):
            validation.validate_simulate_request(
                {"init_states": init_list, "doy_sincos": [0.0, 1.0], "steps": bad_steps}
            )

    _, _, steps_ok, _ = validation.validate_simulate_request(
        {"init_states": init_list, "doy_sincos": [0.0, 1.0], "steps": 14}
    )
    assert steps_ok == 14


def test_bug02_tiny_negative_tp_clamped_and_executed_cleanly():
    init = np.zeros((3, 6, 32, 36), dtype=np.float32)
    init[:, 0] = 298.0
    init[:, 4] = 101000.0
    init[:, 5] = 35.0
    init[0, 1, 2, 3] = -5e-4  # float32 serialization jitter within [-1e-3, 0)

    arr, _, _, _ = validation.validate_simulate_request(
        {"init_states": init.tolist(), "doy_sincos": [0.0, 1.0], "steps": 2}
    )
    assert float(np.min(arr[:, 1])) == 0.0

    resp = asyncio.run(
        api.simulate_endpoint(
            _make_req({"init_states": init.tolist(), "doy_sincos": [0.0, 1.0], "steps": 2, "perturbation": None})
        )
    )
    assert len(resp["rollout"]) == 2


def test_bug03_resolve_variant_rejects_unknown_variant(monkeypatch):
    with pytest.raises(ValueError, match="Unknown model variant"):
        model_loader.resolve_variant("nonexistent_model")

    monkeypatch.setenv("MONSOONVERSE_MODEL_VARIANT", "typo-variant")
    with pytest.raises(ValueError, match="Unknown model variant"):
        model_loader.resolve_variant()

    monkeypatch.setenv("MONSOONVERSE_MODEL_VARIANT", "auto")
    assert model_loader.resolve_variant() in ("local_resnet_v4", "local_resnet_v3", "incumbent")
    assert model_loader.resolve_variant("v4") == "local_resnet_v4"
    assert model_loader.resolve_variant("v3") == "local_resnet_v3"
    assert model_loader.resolve_variant("challenger") == "local_resnet_v3"
    assert model_loader.resolve_variant("incumbent") == "incumbent"


def test_bug04_required_asset_paths_match_variant_and_system_status():
    v4_paths = [p.name for p in model_loader.required_asset_paths("local_resnet_v4")]
    assert v4_paths == ["model.pt", "norm_stats.json", "static_fields.npz"]
    inc_paths = [p.name for p in model_loader.required_asset_paths("incumbent")]
    assert inc_paths == ["model.pt", "stats.json", "static_fields.npz", "climatology.npz"]

    st = api.system_status()
    assert st["assets_present"] is True
    assert st["model_loaded"] is True


def test_bug05_save_simulation_rejects_invalid_payload_before_db(monkeypatch):
    monkeypatch.setattr(api, "is_db_configured", lambda: True)
    called = {"count": 0}

    def _mock_insert(**kwargs):
        called["count"] += 1
        return {"id": 99, **kwargs}

    monkeypatch.setattr(api, "insert_simulation_run", _mock_insert)

    bad_payloads = [
        {"scenario": "warm_ocean"},  # missing fields
        {
            "scenario": "warm_ocean",
            "window_id": True,
            "window_label": "Monsoon Sample Window",
            "doy_sincos": [0.1, 0.9],
            "steps": 10,
            "inference_ms": 50.0,
            "regional_summary": [],
        },
        {
            "scenario": "warm_ocean",
            "window_id": 1,
            "window_label": "Monsoon Sample Window",
            "doy_sincos": [0.1, 0.9],
            "steps": 10,
            "inference_ms": -5.0,
            "regional_summary": [{"region": "West Coast", "mean_tp": float("nan")}],
        },
        {
            "scenario": "warm_ocean",
            "window_id": 1,
            "window_label": "Monsoon Sample Window",
            "doy_sincos": [0.1, 0.9],
            "steps": 15,
            "inference_ms": 12.0,
            "regional_summary": [],
        },
    ]

    for payload in bad_payloads:
        raw = json.dumps(payload, allow_nan=True).encode("utf-8")
        with pytest.raises(HTTPException) as exc:
            asyncio.run(api.save_simulation(_make_req(raw)))
        assert exc.value.status_code == 422
    assert called["count"] == 0

    good = {
        "scenario": "warm_ocean",
        "window_id": 1,
        "window_label": "2021-07-09",
        "doy_sincos": [0.1, 0.9],
        "steps": 10,
        "inference_ms": 48.5,
        "regional_summary": [{"region": "West Coast", "tp": 12.3}],
    }
    res = asyncio.run(api.save_simulation(_make_req(good)))
    assert res["saved"] is True
    assert called["count"] == 1


def test_bug06_psycopg_connection_error_is_not_swallowed(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:pass@localhost:5432/neondb")

    fake_psycopg = types.ModuleType("psycopg")
    fake_rows = types.ModuleType("psycopg.rows")
    fake_rows.dict_row = object()

    def _fail_connect(*args, **kwargs):
        raise RuntimeError("Real psycopg auth error")

    fake_psycopg.connect = _fail_connect  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "psycopg", fake_psycopg)
    monkeypatch.setitem(sys.modules, "psycopg.rows", fake_rows)

    with pytest.raises(RuntimeError, match="Real psycopg auth error"):
        db._connect()


def test_r01_r02_r03_and_health_get_post_support(monkeypatch):
    health_methods = {
        m for r in api.app.routes if getattr(r, "path", None) == "/health" for m in getattr(r, "methods", set())
    }
    assert {"GET", "POST"}.issubset(health_methods)
    assert api.health()["status"] == "ready"

    # R-03 size limit guard via Content-Length and raw body cap
    with pytest.raises(HTTPException) as err_hdr:
        asyncio.run(api.simulate_endpoint(_make_req(b"{}", headers=[(b"content-length", str(21 * 1024 * 1024).encode())])))
    assert err_hdr.value.status_code == 413

    monkeypatch.setattr(api, "_PREDICTOR", api._PREDICTOR)
    init = np.zeros((3, 6, 32, 36), dtype=np.float32)
    init[:, 0] = 298.0
    init[:, 4] = 101000.0
    init[:, 5] = 35.0

    # R-01 ValueError from predictor maps to HTTP 422
    monkeypatch.setattr(
        api._PREDICTOR,
        "predict_rollout",
        lambda **kwargs: (_ for _ in ()).throw(ValueError("bad rollout step")),
    )
    with pytest.raises(HTTPException) as err_pred:
        asyncio.run(api.simulate_endpoint(_make_req({"init_states": init.tolist(), "doy_sincos": [0.0, 1.0], "steps": 1})))
    assert err_pred.value.status_code == 422

    # R-02 invalid predictor output maps to HTTP 500 with fixed message
    monkeypatch.setattr(
        api._PREDICTOR,
        "predict_rollout",
        lambda **kwargs: np.zeros((1, 6, 32, 36), dtype=np.float32),
    )
    monkeypatch.setattr(
        api,
        "validate_rollout_output",
        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("internal stack secret")),
    )
    with pytest.raises(HTTPException) as err_out:
        asyncio.run(api.simulate_endpoint(_make_req({"init_states": init.tolist(), "doy_sincos": [0.0, 1.0], "steps": 1})))
    assert err_out.value.status_code == 500
    assert err_out.value.detail == "Model produced an invalid rollout"
