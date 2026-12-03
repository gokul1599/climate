# STAGE 1.1 SCHEDULER EXECUTION REPORT

## 1. Automated Cycle Tick Architecture
`backend/worker_scheduler.py` (`run_scheduled_cycle_tick`) now executes the full Stage 1.1 operational pipeline under a distributed PostgreSQL lock (`worker_locks`) and live heartbeat telemetry (`worker_heartbeats`):
1. `noaa-gfs-archive`: `archive_noaa_gfs_cycle(lead_hours=[0, 6, 12, 24])`
2. `ecmwf-ifs-archive`: `archive_ecmwf_ifs_cycle(step_hours_list=[0, 6, 12, 24])`
3. `ghcn-refresh`: `ingest_ghcn_station_observations` across India GHCN stations
4. `awc-metar-refresh`: `ingest_awc_metar_india(hours=48)` for 6 Indian WMO/ICAO stations (`VABB`, `VIDP`, `VOMM`, `VECC`, `VOBL`, `VOHS`)
5. `storage-integrity`: `verify_object_store_integrity(sample_limit=20)`

## 2. Live WSL2 Worker Execution Evidence (`wsl-linux-worker-1`)
- **Lock Key:** `cycle-tick-20261129-06`
- **NOAA GFS:** `COMPLETED` (`run_id`: `gfs-20261129-00z`, `4/4` steps, `256` points persisted, `artifact_uri`: `local://forecasts/noaa-gfs/20261129/00z/f024.grib2`)
- **ECMWF IFS:** `COMPLETED` (`init_time_utc`: `2026-11-28T12:00:00+00:00`, `eccodes_available`: `true`, `4/4` steps, `192` points persisted, `decoded_params`: `["10u", "10v", "2d", "2t", "msl", "tp"]`)
- **GHCN-Daily Refresh:** `101` rows persisted for `bengaluru` (`IN009010100`)
- **AWC METAR Refresh:** `800` rows parsed and persisted across `6` stations (`UTC_INSTANT_SYNOP`)
- **Storage Integrity:** `16/16` artifacts verified (`39,533,467` bytes, `0` corrupted)

## 3. Distributed Lock Contention & Stale Lock Recovery Evidence
- **Contention Gate:** When `cycle-tick-20261129-06` was held in `worker_locks` by an earlier aborted run (`wsl-linux-worker-1\r`), invoking `python3 -m backend.worker_cli --once --worker-id wsl-linux-worker-1` returned `{"skipped": true, "reason": "LOCK_HELD_BY_ANOTHER_WORKER", "lock_key": "cycle-tick-20261129-06"}`, proving duplicate cycle execution is blocked.
- **Unit-Tested Contention & TTL Recovery:** Verified via `test_scheduler_skips_when_lock_held` (`tests/test_stage1_1_closeout.py`) and `test_worker_lock_recovery_after_expired_ttl` (`tests/test_stage1_operational_foundation.py`).
