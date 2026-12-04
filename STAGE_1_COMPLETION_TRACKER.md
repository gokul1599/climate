# STAGE 1, 1.1–1.7 COMPLETION TRACKER

| Track / Gate | Status | Notes / Evidence |
| :--- | :---: | :--- |
| Native Linux WSL2 + `ecCodes 2.45.0` + `.venv_wsl` (`boto3 1.44.15`) | `DONE` | Live Neon Object Storage smoke test passed from both Windows & WSL2 |
| Neon Object Storage Live Smoke Test (`monsoonverse-artifacts`, `ap-southeast-1`) | `DONE` | `LIVE-CONNECTED`, `LIVE-UPLOAD-VERIFIED`, `LIVE-DOWNLOAD-VERIFIED`, `LIVE-CLEANUP-VERIFIED` |
| Persistent Local Storage (`MONSOONVERSE_OBJECT_STORE_DIR`) & Windows Migration | `DONE` | `%LOCALAPPDATA%\MonsoonVerse\object_store` (`6` objects / `5,691,299` B migrated & SHA-256 verified); `/var/lib/monsoonverse/object_store` Linux prod default |
| Live End-to-End GFS & ECMWF Archival to Neon S3 + DB Metadata | `DONE` | `systemd-stage17-once` (`fcst-job-gfs-20261130-06z-20bcaa`, `fcst-job-ecmwf-ifs-20261130-00z-e1a61c`), `verify_object_store_integrity` `VERIFIED` |
| Systemd Service & Transient Timer Runtime Verification | `DONE` | `systemd-run --user` `--once` (`exit 0`, `4m3.3s`), transient timer `--on-active=3s` (`exit 0`), `0` persistent timers left |
| Ingestion Idempotency & DB Constraint Audit | `DONE` | Fixed 4-col `ON CONFLICT` in `_save_forecast_run`; verified `forecast_point_series` & S3 `HEAD`-compare guards |
| Safe `.env.neon-storage.local` Loader & Partial-Config Guard | `DONE` | Storage-only keys loaded with `override=False`; partial config fails loudly |
| Scientific Verification & Trust Center | `DONE` | `per_lead`, `EXPLORATORY_CLUSTER_LIMITED`, `—`/`0` fix |
| Full Regression, Validators, Security & Frozen Hashes | `DONE` | `116` pytest passed (`64.15s`), `repo_scan` & `schema_validator` passed, `0` leaks, frozen hashes unchanged |
| Production Systemd Installation (`STAGE_1_ENGINEERING_COMPLETE_DEPLOYMENT_PENDING`) | `OWNER_ACTION` | Requires `sudo` to provision `monsoonverse` user, `/etc/monsoonverse/worker.env` (`600`), and `/etc/systemd/system/` units |
