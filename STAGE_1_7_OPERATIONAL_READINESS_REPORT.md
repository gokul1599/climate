# MONSOONVERSE — STAGE 1.7 OPERATIONAL READINESS REPORT

**Repository:** `gokul1599/climate` (branch `feature/conversational-location-explorer`, HEAD `5e3bcae`)  
**Scope:** Persistent Local Storage, Real Systemd Service & Timer Execution, Ingestion Idempotency, Operational Health & Security Audit, and Formal Stage 1 Closeout  
**Formal Stage 1 Closeout Decision:** **`STAGE_1_ENGINEERING_COMPLETE_DEPLOYMENT_PENDING`**

---

## Capability Classifications

| Capability | Status | Evidence |
| :--- | :---: | :--- |
| `IMPLEMENTED` | **YES** | Persistent local storage resolver, Windows migration, `ON CONFLICT` fix in `_save_forecast_run`, `_resolve_safe` concurrency fix, `get_operational_health()` extensions |
| `TESTED` | **YES** | `116 passed in 64.15s` (`pytest tests -v --tb=short`, zero failed, zero skipped) |
| `PERSISTENT-STORAGE-VERIFIED` | **YES** | `MONSOONVERSE_OBJECT_STORE_DIR` defaults to `%LOCALAPPDATA%\MonsoonVerse\object_store` (Windows) / `/var/lib/monsoonverse/object_store` (Linux prod) / `$XDG_DATA_HOME/monsoonverse/object_store` (Linux dev); 6 Windows objects migrated & SHA-256 verified |
| `SYSTEMD-TEMPLATE-VALIDATED` | **YES** | `systemd-analyze verify` run on `deploy/systemd/monsoonverse-worker.service` & `monsoonverse-worker.timer` |
| `SYSTEMD-RUNTIME-VERIFIED` | **YES** | Transient `systemd-run --user --wait --collect` executed `--health` (exit `0`, `1.736s`) and full `--once` tick (exit `0`, `4min 3.322s`, `167.3M` peak) with `journalctl` output |
| `TIMER-TRIGGER-VERIFIED` | **YES** | Transient `systemd-run --user --on-active=3s` fired `monsoonverse-stage17-timer-test.service`, ran `--health` to exit `0` (`1.941s`), and was cleaned up (`0` MonsoonVerse timers left active) |
| `IDEMPOTENCY-VERIFIED` | **YES** | Fixed 4-column `ON CONFLICT (provider_id, model_id, init_time_utc, model_version)` in `backend/forecast_archival.py`; verified `forecast_point_series` unique key, S3 `HEAD`-then-compare dedup/conflict guard, and worker locks |
| `OPERATIONAL-HEALTH-VERIFIED` | **YES** | Live `get_operational_health()` in WSL2 verified `workers`, `locks`, `provider_jobs`, `storage`, `storage_integrity` (`10/10`, `17,877,309` B), and `eccodes_host` (`2.45.0`) |
| `SECURITY-VERIFIED` | **YES** | `.env.neon-storage.local` & `.venv_wsl` gitignored/untracked, `0` secret matches in `dashboard/dist/assets/*.js`, frozen model hashes unchanged |
| `PRODUCTION-DEPLOYMENT-READY` | **PENDING OWNER ACTION** | Requires `sudo`/root to create `monsoonverse` OS user, `/var/lib/monsoonverse/object_store`, `/etc/monsoonverse/worker.env` (`chmod 600`), and install/enable `/etc/systemd/system/monsoonverse-worker.{service,timer}` |

---

## 1. Initial Repository & Runtime Audit
- **Git:** Branch `feature/conversational-location-explorer`, commit `5e3bcae`, `229` uncommitted entries preserved untouched.
- **Windows Python:** `Python 3.14.7` (`.venv\Scripts\python.exe`).
- **WSL2 Runtime:** `PID1=systemd`, `systemctl is-system-running` = `running`, `systemd 259 (259.5-0ubuntu3.3)`, `Python 3.14.4` (`.venv_wsl/bin/python`), `eccodes: 2.45.0`, `boto3: 1.44.15`, `psycopg: 3.3.2`.
- **WSL2 Privileges:** `UID=1000 (gokul)`, `sudo -n true` requires interactive auth (`SUDO_NOPASS=false`); `/var/lib/monsoonverse` and `/etc/monsoonverse` do not yet exist.
- **Neon Storage Config:** `.env.neon-storage.local` contains `DATABASE_URL`, `DATABASE_URL_UNPOOLED`, `NEON_BRANCH`, `NEON_BRANCH_ID`, `NEON_FUNCTION_HOST_SUFFIX`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `NEON_AI_GATEWAY_TOKEN`, `NEON_AI_GATEWAY_BASE_URL`, `MONSOONVERSE_S3_BUCKET`; verified ignored via `git check-ignore -v`.

## 2. Persistent-Storage Architecture Decision
- Added `is_ephemeral_path()` and `resolve_persistent_object_store_dir()` in `backend/storage.py` and wired `get_runtime_object_store()` in `backend/weather_store.py` to use `resolve_persistent_object_store_dir()` instead of `tempfile.gettempdir()`.
- Primary configuration variable: `MONSOONVERSE_OBJECT_STORE_DIR` (with backward-compatible fallback to `MONSOONVERSE_LOCAL_OBJECT_STORE`).
- Defaults:
  - **Windows:** `%LOCALAPPDATA%\MonsoonVerse\object_store` (never `%TEMP%`, never hardcoded username).
  - **Linux (`MONSOONVERSE_ENV=production`):** `/var/lib/monsoonverse/object_store` (fails loudly with `StorageError("PERSISTENT_DIR_UNAVAILABLE", ...)` if not writable; rejects `/tmp` or `/var/tmp` with `StorageError("EPHEMERAL_STORAGE_FORBIDDEN", ...)`).
  - **Linux non-root dev:** Uses `/var/lib/monsoonverse/object_store` if writable, else `$XDG_DATA_HOME/monsoonverse/object_store` (`~/.local/share/monsoonverse/object_store`).
- Also fixed a Windows `ThreadPoolExecutor` concurrency race in `LocalArtifactObjectStore._resolve_safe()` by using `Path(os.path.abspath(self.root_dir / clean)).is_relative_to(self.root_dir)`.

## 3. Windows Storage Migration Evidence
Non-destructive migration from `C:\Users\gokul\AppData\Local\Temp\monsoonverse_object_store` to `C:\Users\gokul\AppData\Local\MonsoonVerse\object_store`:
- **Count:** `6` objects, **Total Bytes:** `5,691,299`, **`all_matched: true`**, original `%TEMP%` source retained untouched (safe to remove after owner confirmation).

| Object Key | Bytes | SHA-256 | Match |
| :--- | ---: | :--- | :---: |
| `forecasts/noaa-gfs/20261129/00z/f000.grib2` | 195,321 | `db1520675cf3d3d0e6d72c5e52313008eb4b194eefb429e9d68d2144f8e61940` | `true` |
| `forecasts/noaa-gfs/20261129/00z/f006.grib2` | 327,274 | `20a85c166bf2e1a32ae2b52df6cffda13c4ed3c59e7e2fbc0322da04f7c64e33` | `true` |
| `forecasts/noaa-gfs/20261129/00z/f012.grib2` | 334,288 | `00da996d78db2ba4c9981801cb507c8d024361a4e90e590af4c6d3ed4bc049b9` | `true` |
| `forecasts/noaa-gfs/20261129/00z/f024.grib2` | 350,654 | `e823193894ea0faa6e2f05b165ba55844c1a5fd51cd15310c52209517f6581dd` | `true` |
| `historical/nasa-power/mumbai/2026-11-01_2026-11-15.json` | 2,735 | `91b67ac778c8e9185d4ab77b9a85d7a1419afed12bfb78488f103dd26740532c` | `true` |
| `observations/ghcn/IN009010100_2026-10-01_2026-11-18.csv` | 4,481,027 | `660e9026cd18c6776cb53b74253355dfb6b86848e0ae76c592cdbbd4084c8cd8` | `true` |

## 4. WSL2 Persistent-Storage Evidence
- In WSL2 (`get_operational_health()`), `storage` reported `backend: "s3_compatible"`, `durable_production_storage: true`, `local_storage_persistent: true`, `persistent_object_store_dir: "/home/gokul/.local/share/monsoonverse/object_store"`.
- The 16 historical `/tmp` objects from Stages 1.1–1.4 remain lost as previously documented; no recovery was fabricated.

## 5. Object Counts, Sizes & Checksum Comparisons
- Windows local persistent store: `6` objects / `5,691,299` bytes (`all_matched: true`).
- Live Neon Object Storage (`verify_object_store_integrity(sample_limit=10)` during `get_operational_health()`): `10/10` objects verified, `17,877,309` bytes, `corrupted_keys: []`, `status: "VERIFIED"` (and `15/15` / `39,441,795` bytes verified during the `--once` systemd run).

## 6. Actual Systemd Service Execution Evidence
- **`monsoonverse-stage17-health.service`** (`systemd-run --user --wait --collect`): `code=exited, status=0/SUCCESS`, `1.736s`, `78.7M` memory peak.
- **`monsoonverse-stage17-once.service`** (`systemd-run --user --wait --collect --property=EnvironmentFile=.env --property=EnvironmentFile=.env.neon-storage.local --property=Environment=MONSOONVERSE_STORAGE_BACKEND=s3 ... --once --lock-ttl-seconds 600 --worker-id systemd-stage17-once`):
  - `Finished with result: success`, `code=exited, status=0/SUCCESS`, `Service runtime: 4min 3.322s`, `CPU time: 11.591s`, `Memory peak: 167.3M`.
  - Executed live NOAA GFS (`fcst-job-gfs-20261130-06z-20bcaa`, `256` pts), ECMWF IFS (`fcst-job-ecmwf-ifs-20261130-00z-e1a61c`, `192` pts, `eccodes_available: true`), GHCN (`IN009010100` `105` rows), NOAA AWC METAR (`800` rows), forecast verification (`42` GFS + `24` ECMWF matched pairs), and Neon S3 integrity check (`15/15`, `39,441,795` B).

## 7. Timer-Triggered Execution Evidence
- Launched transient timer via `systemd-run --user --on-active=3s --unit=monsoonverse-stage17-timer-test ... --health`.
- Timer triggered `monsoonverse-stage17-timer-test.service` at `Nov 30 10:30:51 UTC`; `journalctl --user` recorded `{"status": "ok", "eccodes": {"available": true, "python_eccodes_version": "2.45.0", "c_library_version": "2.45.0"}}` and `Consumed 2.561s CPU time over 1.941s wall clock time, 45.5M memory peak`.
- Stopped and reset transient units; `systemctl --user list-timers --all --no-pager` confirmed `0` MonsoonVerse timers remain active.

## 8. Worker Logs & Exit Codes
- `monsoonverse-stage17-health.service`: exit `0`
- `monsoonverse-stage17-once.service`: exit `0` (JSON tick payload captured in `journalctl --user`)
- `monsoonverse-stage17-timer-test.service`: exit `0` (`journalctl --user` confirmed)

## 9. Ingestion Idempotency Assessment & 10. Database Constraint Assessment
- **Schema Audit:** `forecast_point_series` enforces `UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable)`; `forecast_runs` enforces `UNIQUE (provider_id, model_id, init_time_utc, model_version)`; `weather_observations` enforces `UNIQUE (provider_id, station_id, observed_at_utc, variable)`; `worker_locks` enforces `PRIMARY KEY (lock_key)`.
- **Bug Found & Fixed:** `backend/forecast_archival.py` `_save_forecast_run()` previously used a 3-column `ON CONFLICT (provider_id, model_id, init_time_utc)` clause, which did not match `forecast_runs`'s 4-column unique constraint `(provider_id, model_id, init_time_utc, model_version)` and was silently ignored by `except Exception: pass`. Updated to `ON CONFLICT (provider_id, model_id, init_time_utc, model_version) DO UPDATE SET`.
- **Object Storage:** `S3CompatibleObjectStore.put_bytes()` uses `HEAD`-then-compare to return existing `ObjectRef` on identical content and raise `StorageError("OBJECT_CONFLICT", ...)` on mismatch.

## 11. Operational Health, 12. Neon Connectivity & 13. Provider Readiness
Live WSL2 `get_operational_health()` output:
- **Neon S3:** `S3CompatibleObjectStore` connected (`10/10` objects verified, `17,877,309` B, `4.983 GB / 5.0 GB (NORMAL)` remaining).
- **Providers (`forecast_ingestion_jobs`):** `noaa-gfs` (`18` `COMPLETED`, latest `2026-11-30 10:27:49 UTC`); `ecmwf-open-data` (`13` `COMPLETED`, latest `2026-11-30 10:28:51 UTC`; `1` historical `FAILED`, `1` historical `PARTIAL` from `2026-11-29`).
- **Workers & Locks:** Latest heartbeat `systemd-stage17-once` (`IDLE`, `last_success_at_utc: 2026-11-30 10:30:45 UTC`), `locks: []`.

## 14. Security Scan, 15. Backend Tests, 16. Validators & 17. Frozen Model Hashes
- **`pytest tests -v --tb=short`:** `116 passed in 64.15s` (0 failed, 0 skipped; includes `tests/test_stage1_7_operational_readiness.py`).
- **`python -m monsoon_r1.repo_scan .`:** exited `0`.
- **`python -m monsoon_r1.schema_validator http://127.0.0.1:8000`:** `RESULT: all checks passed`.
- **Secret Scan (`dashboard/dist/assets/*.js`):** `0` matches; `.env.neon-storage.local` and `.venv_wsl` ignored by Git.
- **Frozen Model Checkpoints (Unchanged):**
  - `artifacts/local_resnet_v4/model.pt`: `5773532ACA4B9D59F335AA6E547F3F19BA6FF685EA028AC27F7E6D4D3EDFA6F4`
  - `artifacts/local_resnet_v3/model.pt`: `9BE5FF49724110B3BE1483EAA130A6155DDA30A96432F98BFBE1F917F62A0C3E`
  - `artifacts/model.pt`: `1EBA8C5C2F09AA83F98B071872296EAE94C83BF255C48216874DB00EEAF1B208`

## 18. External Deployment Requirements, 19. Remaining Blockers & 20. Closeout Decision
- **Owner-Controlled Deployment Actions (Non-Root Gap):** Create `monsoonverse` Linux user, create `/var/lib/monsoonverse/object_store`, place credentials in `/etc/monsoonverse/worker.env` (`chmod 600`), install `deploy/systemd/monsoonverse-worker.{service,timer}` into `/etc/systemd/system/`, and run `systemctl enable --now monsoonverse-worker.timer` when ready for unattended 24/7 operation.
- **Formal Decision:** **`B. STAGE_1_ENGINEERING_COMPLETE_DEPLOYMENT_PENDING`** — all Stage 1 engineering, durability, idempotency, systemd runtime, and security gates are verified; MonsoonVerse is ready to advance to **Stage 2**.
