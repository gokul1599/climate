# Stage 1 — Scheduler & Recovery Report

- **Concurrency & Lock Recovery:** `worker_locks` enforces single-worker execution per cycle; expired-TTL recovery verified in `test_worker_lock_recovery_after_expired_ttl` (`crashed-worker` -> `recovered-worker`).
- **Graceful Shutdown & Heartbeats:** `worker_cli.py` handles `SIGINT`/`SIGTERM` and records live heartbeats in `worker_heartbeats` (`wsl-linux-worker-1`).
