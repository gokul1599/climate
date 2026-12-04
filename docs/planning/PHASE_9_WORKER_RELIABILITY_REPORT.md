# Phase 9 — Worker Reliability Report

- **DB-Backed Single-Run Lock:** `acquire_worker_lock()` / `release_worker_lock()` on `worker_locks` prevents two worker instances from running the same cycle simultaneously (`test_worker_lock_storage_durability_and_dockerfile` verified).
- **Heartbeats & Graceful Shutdown:** `worker_cli.py` handles `SIGINT`/`SIGTERM`, records `worker_heartbeats` (`wsl-linux-worker-1`, `Linux 6.18.33.2-microsoft-standard-WSL2`, `eccodes_available: true`), and preserves partial/failed job states in `forecast_ingestion_jobs`.
