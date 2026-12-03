# STAGE 1.2 SCHEDULER RECURRENCE REPORT

## 1. Mandatory 8-Job Scheduled Pipeline (`backend/worker_scheduler.py`)
Every `run_scheduled_cycle_tick()` executes under a PostgreSQL distributed lock (`worker_locks`) with `worker_heartbeats`:
1. NOAA GFS cycle detection & ingestion (`archive_noaa_gfs_cycle`)
2. ECMWF IFS cycle detection & ingestion (`archive_ecmwf_ifs_cycle`)
3. GHCN observation refresh (`ingest_ghcn_station_observations`)
4. NOAA AWC METAR refresh (`ingest_awc_metar_india`)
5. Observation revision reconciliation (`reconcile_observation_revisions`)
6. Forecast verification (`run_live_verification_snapshot`)
7. Provider health summary (`probe_provider_health_summary`)
8. Artifact integrity verification (`verify_object_store_integrity`)

## 2. Two-Tick Independent Scheduled Recurrence Evidence (WSL2 Ubuntu)
- **Tick 1 (`wsl-scheduler-tick-1`):**
  - Trigger: `2026-11-29T07:20:17.553512+00:00` | Completion: `2026-11-29T07:22:36.076242+00:00`
  - Lock Key: `cycle-tick-20261129-07`
  - GFS Job: `fcst-job-gfs-20261129-00z-015d50` (`COMPLETED`, `256` pts)
  - ECMWF Job: `fcst-job-ecmwf-ifs-20261128-12z-3d6cf6` (`COMPLETED`, `192` pts)
  - AWC METAR: `800` rows | Storage Integrity: `VERIFIED` | Verification: GFS `30` (`PROVISIONAL_VERIFICATION`), ECMWF `18` (`INSUFFICIENT_DATA`)
- **Tick 2 (`wsl-scheduler-tick-2`):**
  - Trigger: `2026-11-29T07:22:39.292160+00:00` | Completion: `2026-11-29T07:24:47.006083+00:00`
  - GFS Job: `fcst-job-gfs-20261129-00z-9275e9` (`COMPLETED`, `256` pts)
  - ECMWF Job: `fcst-job-ecmwf-ifs-20261128-12z-593db5` (`COMPLETED`, `192` pts)
  - AWC METAR: `800` rows | Storage Integrity: `VERIFIED` | Verification: GFS `30` (`PROVISIONAL_VERIFICATION`), ECMWF `18` (`INSUFFICIENT_DATA`)

## 3. Concurrency, Contention & Crash Recovery Evidence
- **Lock Contention:** `worker-B-contender` attempting `cycle-tick-20261129-07` while `worker-A-active` held the lock returned `{"skipped": true, "reason": "LOCK_HELD_BY_ANOTHER_WORKER", "lock_key": "cycle-tick-20261129-07"}`.
- **Expired TTL / Crash Recovery:** `test-crash-recovery-lock` acquired by `crashed-worker` with `ttl_seconds=-1` was cleanly taken over by `recovered-worker` (`VERIFIED`).
- **Distinction:** Local WSL2 recurrence is verified; deployed 24/7 container recurrence awaits Docker/cloud host deployment.
