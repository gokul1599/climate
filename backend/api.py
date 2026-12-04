"""FastAPI application implementing the exact MonsoonVerse R1 API contract + hardened Phase 1 routes."""
from __future__ import annotations

import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from backend.auth import (
    ensure_simulation_owner,
    get_auth_status,
    is_auth_required,
    require_permission,
    resolve_principal,
)
from backend.contracts import ProvenanceMeta, TemporalClass, build_simulation_provenance
from backend.db import (
    close_db_pool,
    delete_simulation_run,
    get_db_status,
    get_simulation_run,
    init_db_pool,
    insert_simulation_run,
    is_db_configured,
    list_simulation_runs,
    update_simulation_run,
)
from backend.inference_runtime import (
    InferenceOverloadedError,
    InferenceTimeoutError,
    get_inference_runtime,
)
from backend.model_loader import get_model_info, load_predictor, required_asset_paths
from backend.rate_limit import enforce_rate_limit, get_rate_limiter
from backend.response_formatter import format_simulation_response
from backend.validation import (
    validate_rollout_output,
    validate_save_simulation_payload,
    validate_simulate_request,
)

ROOT_DIR = Path(__file__).resolve().parents[1]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db_pool()
    try:
        yield
    finally:
        close_db_pool()


app = FastAPI(title="MonsoonVerse API", version="1.1.0", lifespan=lifespan)

_DEFAULT_ORIGINS = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
    "http://127.0.0.1:4173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
]
_extra_origins = [
    o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_DEFAULT_ORIGINS + _extra_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

# Load model and inference assets eagerly at startup; degrade gracefully to 503 if OS blocks torch runtime
try:
    _PREDICTOR = load_predictor()
except (OSError, ImportError):
    _PREDICTOR = None
_INFERENCE_RUNTIME = get_inference_runtime()


@app.post("/health")
@app.get("/health")
def health() -> dict[str, str]:
    if _PREDICTOR is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    return {"status": "ready", "model_name": "MonsoonVerse"}


@app.post("/simulate")
async def simulate_endpoint(request: Request, response: Response = None) -> dict[str, Any]:
    if _PREDICTOR is None:
        raise HTTPException(status_code=503, detail="Model not loaded")
    principal = resolve_principal(request, require_auth=False)
    enforce_rate_limit(request, response, tier="simulate", principal_id=principal.user_id)

    t0 = time.perf_counter()
    from backend.validation import MAX_SIMULATE_BODY_BYTES

    content_len = request.headers.get("content-length")
    if content_len is not None:
        try:
            if int(content_len) > MAX_SIMULATE_BODY_BYTES:
                raise HTTPException(status_code=413, detail="Request payload exceeds 20 MB limit")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Invalid Content-Length header") from exc

    try:
        raw_body = await request.body()
        if len(raw_body) > MAX_SIMULATE_BODY_BYTES:
            raise HTTPException(status_code=413, detail="Request payload exceeds 20 MB limit")
        body = json.loads(raw_body)
        init_states, doy_sincos, steps, perturbation = validate_simulate_request(body)
    except HTTPException:
        raise
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"Malformed request: {exc}") from exc

    try:
        raw_out = await _INFERENCE_RUNTIME.run_blocking(
            _PREDICTOR.predict_rollout,
            init_states=init_states,
            doy_sincos=doy_sincos,
            steps=steps,
            perturbation=perturbation,
        )
    except InferenceOverloadedError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except InferenceTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    try:
        out = validate_rollout_output(raw_out, steps=steps)
    except RuntimeError as exc:
        raise HTTPException(status_code=500, detail="Model produced an invalid rollout") from exc

    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return format_simulation_response(out, elapsed_ms)


@app.get("/api/contracts/provenance")
def provenance_contract() -> dict[str, Any]:
    """Expose canonical Phase 1 TemporalClass values, JSON schema, and active model provenance."""
    info = get_model_info()
    return {
        "schema_version": "1.0",
        "temporal_classes": [t.value for t in TemporalClass],
        "provenance_schema": ProvenanceMeta.model_json_schema(),
        "default_simulation_provenance": build_simulation_provenance(
            is_scenario=False,
            model_name=info["model_name"],
        ).model_dump(mode="json"),
    }


@app.get("/api/sample-windows")
def sample_windows() -> dict[str, Any]:
    """Return bundled 3-day validation sample windows for the interactive dashboard."""
    p = ROOT_DIR / "artifacts" / "sample_windows.npz"
    if not p.is_file():
        raise HTTPException(status_code=404, detail="Sample windows not generated yet")
    z = np.load(p)
    labels = ["Monsoon Season (Jul)", "Winter Season (Jan)", "Post-Monsoon (Oct)"]
    windows = []
    for i, label in enumerate(labels):
        if i < len(z["init_states"]):
            windows.append(
                {
                    "id": i,
                    "label": label,
                    "init_states": z["init_states"][i].tolist(),
                    "doy_sincos": z["doy_sincos"][i].tolist(),
                }
            )
    return {"windows": windows}


@app.get("/api/evaluation")
def evaluation_data() -> dict[str, Any]:
    """Serve verified evaluation outputs, manifests, uncertainty bands, and challenger comparisons."""
    ten_day_path = ROOT_DIR / "evaluation" / "results" / "ten_day_forecast_metrics.json"
    val_path = ROOT_DIR / "reports" / "validation_results.json"
    meta_path = ROOT_DIR / "artifacts" / "model_metadata.json"
    data_meta_path = ROOT_DIR / "data_pipeline" / "metadata.json"
    inc_man_path = ROOT_DIR / "artifacts" / "incumbent_manifest.json"
    inc_unc_path = ROOT_DIR / "artifacts" / "incumbent_uncertainty_bands.json"
    chg_man_path = ROOT_DIR / "artifacts" / "local_resnet_v3" / "manifest.json"
    chg_unc_path = ROOT_DIR / "artifacts" / "local_resnet_v3" / "uncertainty_bands.json"
    v4_man_path = ROOT_DIR / "artifacts" / "local_resnet_v4" / "manifest.json"
    v4_unc_path = ROOT_DIR / "artifacts" / "local_resnet_v4" / "uncertainty_bands.json"
    cmp_path = ROOT_DIR / "reports" / "incumbent_vs_local_resnet_v3.json"
    op70_path = ROOT_DIR / "reports" / "operation_70_70_experiment_matrix.json"

    def _read_json(p: Path) -> Any:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else None

    return {
        "ten_day": _read_json(ten_day_path),
        "validation": _read_json(val_path),
        "model_metadata": _read_json(meta_path),
        "dataset_metadata": _read_json(data_meta_path),
        "active_model": get_model_info(),
        "incumbent_manifest": _read_json(inc_man_path),
        "incumbent_uncertainty_bands": _read_json(inc_unc_path),
        "challenger_manifest": _read_json(v4_man_path) or _read_json(chg_man_path),
        "challenger_uncertainty_bands": _read_json(v4_unc_path) or _read_json(chg_unc_path),
        "model_comparison": _read_json(cmp_path),
        "operation_70_70_matrix": _read_json(op70_path),
    }


@app.get("/api/system-status")
def system_status() -> dict[str, Any]:
    """Independent live health and asset diagnostics for the System Status dashboard page."""
    db_st = get_db_status()
    info = get_model_info()
    assets_ok = all(p.is_file() for p in required_asset_paths(info["active_variant"]))
    model_ready = _PREDICTOR is not None and assets_ok
    return {
        "fastapi": "operational",
        "model_loaded": bool(model_ready),
        "model_name": info["model_name"],
        "active_variant": info["active_variant"],
        "architecture_summary": info["architecture_summary"],
        "checkpoint_sha256": info["checkpoint_sha256"],
        "challenger_available": info["challenger_available"],
        "inference_mode": "cpu-offline",
        "assets_present": assets_ok,
        "climatology_loaded": bool(getattr(_PREDICTOR, "clim_norm_366", None) is not None),
        "neon": db_st,
        "inference_runtime": _INFERENCE_RUNTIME.stats(),
        "auth": get_auth_status(),
        "rate_limiter": get_rate_limiter().status(),
    }


@app.get("/api/db-status")
def db_status() -> dict[str, Any]:
    """Report Neon PostgreSQL connectivity status (offline-disabled when no DATABASE_URL)."""
    return get_db_status()


@app.get("/api/simulations")
def get_simulations(
    limit: int = 20,
    offset: int = 0,
    search: str | None = None,
    scenario: str | None = None,
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    """List saved simulation summaries scoped by visibility/owner with filtering and pagination."""
    if limit < 1 or limit > 100:
        raise HTTPException(status_code=422, detail="'limit' must be between 1 and 100")
    if offset < 0:
        raise HTTPException(status_code=422, detail="'offset' must be >= 0")

    owner_id: str | None = None
    is_admin = False
    if request is not None:
        principal = resolve_principal(request, require_auth=False)
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)
        owner_id = principal.user_id if principal.authenticated else "anonymous-local"
        is_admin = principal.is_admin

    if not is_db_configured():
        return {"enabled": False, "runs": [], "total": 0}
    try:
        runs, total = list_simulation_runs(
            limit=limit,
            offset=offset,
            search=search,
            scenario=scenario,
            owner_id=owner_id,
            is_admin=is_admin,
        )
        return {"enabled": True, "runs": runs, "total": total}
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Database unavailable ({type(exc).__name__})"
        ) from exc


@app.post("/api/simulations", status_code=201)
async def save_simulation(request: Request, response: Response = None) -> dict[str, Any]:
    """Persist a simulation run summary owned by the verified principal to Neon PostgreSQL."""
    principal = resolve_principal(request)
    require_permission(principal, "simulation:create")
    enforce_rate_limit(request, response, tier="write", principal_id=principal.user_id)

    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Neon DATABASE_URL not configured")
    try:
        body = await request.json()
        validated = validate_save_simulation_payload(body)
    except (ValueError, TypeError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=f"Invalid simulation payload: {exc}") from exc

    visibility = "private" if principal.authenticated else "public"
    try:
        model_version = validated["model_version"] or get_model_info()["model_name"]
        row = insert_simulation_run(
            name=validated["name"],
            scenario=validated["scenario"],
            window_id=validated["window_id"],
            window_label=validated["window_label"],
            doy_sincos=validated["doy_sincos"],
            steps=validated["steps"],
            inference_ms=validated["inference_ms"],
            model_version=model_version,
            configuration=validated["configuration"],
            regional_summary=validated["regional_summary"],
            anomalies=validated["anomalies"],
            notes=validated["notes"],
            owner_id=principal.user_id,
            visibility=visibility,
        )
        return {"saved": True, "run": row}
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Failed to persist simulation ({type(exc).__name__})"
        ) from exc


@app.get("/api/simulations/{run_id}")
def get_simulation(
    run_id: int,
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    principal = resolve_principal(request, require_auth=False) if request is not None else None
    if request is not None and principal is not None:
        enforce_rate_limit(request, response, tier="read", principal_id=principal.user_id)

    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Neon DATABASE_URL not configured")
    try:
        row = get_simulation_run(
            run_id,
            owner_id=principal.user_id if principal else None,
            is_admin=principal.is_admin if principal else False,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Database unavailable ({type(exc).__name__})"
        ) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Simulation run not found")
    return {"run": row}


@app.patch("/api/simulations/{run_id}")
async def patch_simulation(
    run_id: int,
    request: Request,
    response: Response = None,
) -> dict[str, Any]:
    principal = resolve_principal(request)
    require_permission(principal, "simulation:write_own")
    enforce_rate_limit(request, response, tier="write", principal_id=principal.user_id)

    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Neon DATABASE_URL not configured")
    try:
        body = await request.json()
    except Exception as exc:
        raise HTTPException(status_code=400, detail="Invalid JSON body") from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=422, detail="PATCH body must be a JSON object")
    name = body.get("name")
    notes = body.get("notes")
    if name is not None and not str(name).strip():
        raise HTTPException(status_code=422, detail="Name cannot be empty")
    try:
        existing = get_simulation_run(run_id, owner_id=principal.user_id, is_admin=principal.is_admin)
        if existing is None:
            raise HTTPException(status_code=404, detail="Simulation run not found")
        ensure_simulation_owner(principal, existing)
        row = update_simulation_run(
            run_id,
            name=str(name) if name is not None else None,
            notes=str(notes) if notes is not None else None,
            owner_id=principal.user_id,
            is_admin=principal.is_admin,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Database unavailable ({type(exc).__name__})"
        ) from exc
    if row is None:
        raise HTTPException(status_code=404, detail="Simulation run not found")
    return {"updated": True, "run": row}


@app.delete("/api/simulations/{run_id}")
def remove_simulation(
    run_id: int,
    request: Request = None,  # type: ignore[assignment]
    response: Response = None,  # type: ignore[assignment]
) -> dict[str, Any]:
    if request is not None:
        principal = resolve_principal(request)
        require_permission(principal, "simulation:write_own")
        enforce_rate_limit(request, response, tier="write", principal_id=principal.user_id)
    else:
        if is_auth_required():
            raise HTTPException(status_code=401, detail="Authentication required")
        principal = None

    if not is_db_configured():
        raise HTTPException(status_code=503, detail="Neon DATABASE_URL not configured")
    try:
        existing = get_simulation_run(
            run_id,
            owner_id=principal.user_id if principal else None,
            is_admin=principal.is_admin if principal else False,
        )
        if existing is None:
            raise HTTPException(status_code=404, detail="Simulation run not found")
        if principal is not None:
            ensure_simulation_owner(principal, existing)
        deleted = delete_simulation_run(
            run_id,
            owner_id=principal.user_id if principal else None,
            is_admin=principal.is_admin if principal else False,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Database unavailable ({type(exc).__name__})"
        ) from exc
    if not deleted:
        raise HTTPException(status_code=404, detail="Simulation run not found")
    return {"deleted": True, "id": run_id}
