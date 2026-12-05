# MONSOONVERSE — STAGE 1 OPERATIONAL RUNBOOK

## 1. Routine Health & Status Checks
- **Worker & `ecCodes` Health**: `PYTHONPATH=. python -m backend.worker_cli --health` (expects `{"status": "ok", "eccodes": {"available": true, ...}}`).
- **API Operational Health**: `GET /api/operations/health` (verifies worker heartbeat, `ecCodes`, lock state, Neon S3 durability, and 6-population readiness).
- **Single-Tick Bounded Execution**: `PYTHONPATH=. python -m backend.worker_cli --once --isolation subprocess --catchup-hours 48 --lock-ttl-seconds 1200 --worker-id <id>`.

## 2. Failure Triage & Recovery
- **Provider Unavailable / Timeout**: Subprocess isolation terminates stalled provider jobs via `os.killpg(SIGTERM -> SIGKILL)` without corrupting completed providers; `execution_status` reports `PARTIAL_SUCCESS` or `FAILED`. Re-run `--once --catchup-hours 48` once upstream recovers.
- **Expired or Orphaned Lock**: `worker_locks.expires_at_utc` auto-expires after `1200s`; `is_lock_owned_by` prevents stale workers from overwriting finalized job state.
- **Duplicate Execution**: Rejected cleanly by `acquire_worker_lock` (`ON CONFLICT` / `_LOCAL_MEM_LOCKS`); `forecast_point_series` and S3 keys are idempotent.
- **GitHub Actions Workflow**: Trigger **MonsoonVerse Autonomous Forecast Accumulation** (`monsoonverse-forecast-ingestion.yml`) on `main` via `workflow_dispatch`; scheduled cron runs at `23 4,10,16,22 * * *` UTC (`09:53, 15:53, 21:53, 03:53` IST).
