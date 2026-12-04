"""FastAPI routes for Phase 9 Operational Health & Worker Trigger."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, FastAPI

from backend.worker_scheduler import get_operational_health, run_scheduled_cycle_tick

router = APIRouter(tags=["Phase 9 Operational Worker Health"])


@router.get("/api/operations/health")
def operations_health() -> dict[str, Any]:
    return get_operational_health()


@router.post("/api/operations/worker-tick")
def trigger_worker_tick() -> dict[str, Any]:
    return run_scheduled_cycle_tick(worker_id="api-triggered-tick")


def register_phase9_routes(app: FastAPI) -> None:
    app.include_router(router)
