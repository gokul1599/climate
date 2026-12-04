# MONSOONVERSE STAGE 1.6 — END-TO-END NEON WORKER VERIFICATION REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`)  
**Scope:** End-to-End Ingestion Worker, Neon Object Storage (`monsoonverse-artifacts`, `aws-ap-southeast-1`) Durable Archival, Failure Recovery, Systemd Template Verification & Regression Gate  
**Status Classification:**
- `LIVE-PROVIDER-VERIFIED` (Live NOAA NOMADS GFS + ECMWF Open Data IFS fetches)
- `LIVE-NEON-ARCHIVED` (Live GRIB2 uploads into `s3://monsoonverse-artifacts/...`)
- `LIVE-ROUNDTRIP-VERIFIED` (Independent `get_bytes` download + SHA-256 verification + `verify_object_store_integrity`)
- `DATABASE-METADATA-VERIFIED` (Neon PostgreSQL `forecast_ingestion_jobs` rows verified via WSL2 `.venv_wsl`)
- `FAILURE-RECOVERY-VERIFIED` (Mocked provider 503, S3 upload failure, and remote `head()` byte-size mismatch tests pass)
- `SYSTEMD-TEMPLATE-VALIDATED` (`systemd-analyze verify` exited 0 on updated unit/timer templates)
- **Not claimed:** `SYSTEMD-RUNTIME-VERIFIED` and `PRODUCTION-READY` (systemd units are not installed into `/etc/systemd/system/` or run 24/7 without explicit owner authorization).

---

## 1. Local Object Inventory Reconciliation

Earlier Stage 1.1–1.4 reports cited `16` local objects (`39,533,467` bytes), whereas the current local workspace inspection found `6` objects (`5,691,299` bytes):
- **Windows `%TEMP%\monsoonverse_object_store`** (`C:\Users\gokul\AppData\Local\Temp\monsoonverse_object_store`): **6 objects / 5,691,299 bytes**:
  - `forecasts/noaa-gfs/20261129/00z/f000.grib2`: `195,321` B (`db1520675cf3d3d0e6d72c5e52313008eb4b194eefb429e9d68d2144f8e61940`)
  - `forecasts/noaa-gfs/20261129/00z/f006.grib2`: `327,274` B (`20a85c166bf2e1a32ae2b52df6cffda13c4ed3c59e7e2fbc0322da04f7c64e33`)
  - `forecasts/noaa-gfs/20261129/00z/f012.grib2`: `334,288` B (`00da996d78db2ba4c9981801cb507c8d024361a4e90e590af4c6d3ed4bc049b9`)
  - `forecasts/noaa-gfs/20261129/00z/f024.grib2`: `350,654` B (`e823193894ea0faa6e2f05b165ba55844c1a5fd51cd15310c52209517f6581dd`)
  - `historical/nasa-power/mumbai/2026-11-01_2026-11-15.json`: `2,735` B (`91b67ac778c8e9185d4ab77b9a85d7a1419afed12bfb78488f103dd26740532c`)
  - `observations/ghcn/IN009010100_2026-10-01_2026-11-18.csv`: `4,481,027` B (`660e9026cd18c6776cb53b74253355dfb6b86848e0ae76c592cdbbd4084c8cd8`)
- **WSL2 `/tmp/monsoonverse_object_store`, `/var/tmp/monsoonverse_object_store`, `/var/lib/monsoonverse/object_store`:** `0` files (`No such file or directory`).
- **`artifacts/object_store` and `data/weather_store`:** `EXISTS: False`.
- **Root Cause:** Stage 1.1–1.4 WSL2 workers wrote their `16` objects (`39,533,467` bytes) into Linux `/tmp/monsoonverse_object_store`, which was wiped on WSL2 VM stop/restart, while Windows `%TEMP%` retained the `6` Windows objects (`5,691,299` bytes). This ephemeral `/tmp` loss directly motivated external durable archival in Neon Object Storage.

---

## 2. Ingestion Pipeline Hardening & Systemd Unit Validation

- **`backend/forecast_archival.py`:** Hardened `archive_noaa_gfs_cycle()` to perform immediate `store.head(obj_ref.key)` byte-size and SHA-256 verification after `store.put_bytes(...)` before recording step completion.
- **`backend/providers/ecmwf_grib_decoder.py`:** Hardened `fetch_and_decode_ecmwf_step()` to perform immediate `store.head(obj_ref.key)` byte-size and SHA-256 verification after `store.put_bytes(...)`.
- **`deploy/systemd/monsoonverse-worker.service`:** Updated `Environment=PATH=/opt/monsoonverse/.venv_wsl/bin:/usr/local/bin:/usr/bin:/bin` and `ExecStart=/usr/bin/env python3 -m backend.worker_cli --once --lock-ttl-seconds 600 --worker-id systemd-linux-worker`.
- **`systemd-analyze verify`:** Executed in WSL2 on `deploy/systemd/monsoonverse-worker.service` and `deploy/systemd/monsoonverse-worker.timer`; exited with code `0`.

---

## 3. Live End-to-End Neon Archival, Roundtrip & Repeat Execution

### A. NOAA GFS (`noaa-gfs-0p25`) Live Archival + Repeat Test
- **Primary Job ID:** `fcst-job-gfs-20261130-06z-26e864` (`COMPLETED`, `steps_requested: 1`, `steps_completed: 1`, `points_persisted: 72`)
- **Repeat/Duplicate Job ID:** `fcst-job-gfs-20261130-06z-cc23eb` (`COMPLETED`, `steps_requested: 1`, `steps_completed: 1`, `points_persisted: 72`)
- **Neon Object Key / URI:** `s3://monsoonverse-artifacts/forecasts/noaa-gfs/20261130/06z/f024.grib2`
- **Byte Size:** `345,978` bytes
- **Source & Downloaded SHA-256:** `0b8cadeaf2a2b3ce99d664f115af29406344cd92f0da72c704aad27fd5b4eb46` (`sha256_match: true`, `repeat_sha256_match: true`)
- **DB Timestamps (`forecast_ingestion_jobs`):** `2026-11-30 09:50:41.691432+00:00` → `2026-11-30 09:50:53.523721+00:00` (primary); `2026-11-30 09:50:54.924901+00:00` → `2026-11-30 09:51:02.173150+00:00` (repeat)

### B. ECMWF IFS (`ecmwf-ifs-0p25`) Live WSL2 (`ecCodes 2.45.0`) Archival Test
- **Job ID:** `fcst-job-ecmwf-ifs-20261130-00z-f4a5de` (`COMPLETED`, `eccodes_available: true`, `steps_requested: 1`, `steps_completed: 1`, `points_persisted: 48`)
- **Neon Object Key / URI:** `s3://monsoonverse-artifacts/forecasts/ecmwf-ifs/20261130/00z/f024.grib2`
- **Byte Size:** `3,080,012` bytes
- **Source & Downloaded SHA-256:** `830f1eb0ed1d3b587d9a19eca736284d0f0ef5e079ef64fb6e73936d77c130bb` (`sha256_match: true`)
- **DB Timestamps (`forecast_ingestion_jobs`):** `2026-11-30 09:50:58.701678+00:00` → `2026-11-30 09:51:52.314736+00:00`

### C. Remote Object Store Integrity Check (`verify_object_store_integrity(sample_limit=20)`)
Executed from WSL2 `.venv_wsl/bin/python` with `MONSOONVERSE_STORAGE_BACKEND=s3`:
- `backend`: `S3CompatibleObjectStore`
- `checked_count`: `2`
- `verified_count`: `2`
- `total_bytes_verified`: `3,425,990` (`345,978 + 3,080,012`)
- `corrupted_keys`: `[]`
- `status`: `VERIFIED`

---

## 4. Failure Recovery, Test Suite, Validators, Security & Frozen Checkpoints

- **Failure Recovery (`tests/test_stage1_6_closeout.py`):**
  - `test_gfs_archival_fails_cleanly_when_provider_unavailable`: `PASSED`
  - `test_gfs_archival_never_succeeds_when_s3_upload_or_verification_fails`: `PASSED` (covers both S3 upload outage and remote `head()` byte-size mismatch).
- **Full Backend Pytest Suite:** `110 passed in 71.31s` (`pytest tests -v --tb=short`, zero skipped, zero failed).
- **Repository & API Schema Validators:**
  - `python -m monsoon_r1.repo_scan .`: exited `0`.
  - `python -m monsoon_r1.schema_validator http://127.0.0.1:8000`: `RESULT: all checks passed`.
- **Frozen Model SHA-256 Checksums (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`
- **Secret Hygiene:** `0` secret matches in `dashboard/dist/assets/*.js`; `.env.neon-storage.local` and `.venv_wsl` do not appear in `git status --short`.
