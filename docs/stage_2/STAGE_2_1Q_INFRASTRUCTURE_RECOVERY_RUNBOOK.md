# STAGE 2.1Q — NEON INFRASTRUCTURE RECOVERY & ACTIVATION RUNBOOK

## 1. Neon PostgreSQL Recovery Checklist
1. **Verify Project & Account Quota:** Log into Neon Console for the `ep-proud-sun-biqngtnp` project and inspect compute-hour, storage, and egress quotas (`ERROR: Your account or project has exceeded the quota`).
2. **Restore Service Availability:** Owner authorizes quota/plan restoration in Neon Console (never modify billing or bypass quota from code).
3. **Verify Connectivity & Pool Behaviour:**
   ```bash
   python -c "from backend import db; db.init_db_pool(); print(db.get_db_status())"
   ```
   Confirm `NEON_APP_DATABASE_URL` uses the least-privileged `monsoonverse_app` role (`-pooler` PgBouncer with `min_size=0, max_size=4`).
4. **Run Read-Only Schema & RLS Verification:**
   - Verify `db/migrations/013_auth_audit_logs_append_only_privileges.sql` (`monsoonverse_app=ar/neondb_owner`).
   - Run `pytest tests/test_phase1_1_closure.py tests/test_stage2_1o_audit_log_privileges.py -q`.
5. **Run Worker Lock & Durability Tests:**
   - Run `pytest tests/test_stage1_operational_foundation.py tests/test_phase9_linux_worker.py -q`.

---

## 2. Neon Object Storage (`monsoonverse-artifacts`) Recovery Checklist
1. **Verify Account Unblock:** Confirm `SlowDown: Requests for this account are currently blocked` is cleared in Neon/S3 object storage console. Do **not** issue tight retry loops while blocked.
2. **Verify Read-Only Integrity (Zero Destructive Cleanup):**
   ```bash
   python -c "from backend.worker_scheduler import verify_object_store_integrity; print(verify_object_store_integrity(sample_limit=5, head_only=True))"
   ```
   Expect `status: "VERIFIED"` (never delete historical objects or overwrite immutable keys).
3. **Throttling Prevention:** Keep `sample_limit <= 20` on integrity checks, rely on content-addressed GHCN revision keys (`{sid}_{start}_{end}_{sha256[:12]}.csv`), and preserve exponential backoff.

---

## 3. Scheduled Workflow & Scientific Activation Checklist
1. **Workflow Verification (`.github/workflows/monsoonverse-forecast-ingestion.yml`):**
   - `workflow_dispatch` + `schedule: cron "23 4,10,16,22 * * *"` UTC on `main` only.
   - `DATABASE_URL` + `NEON_APP_DATABASE_URL` mapped from `secrets.DATABASE_URL`, plus `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`.
2. **Manual Activation (ONLY after Neon DB & S3 recovery + owner approval):**
   ```bash
   gh workflow run monsoonverse-forecast-ingestion.yml -R gokul1599/climate --ref main
   ```
   Verify `ghcn_refresh` (`IN009010100`), `awc_metar` (`COMPLETED`), `noaa_gfs`, `ecmwf_ifs`, and `ecmwf_ifs_ensemble` (`PARTIAL` or `COMPLETED` without 180s kill).
3. **Scheduled Execution:** Observe a passing `event=schedule` run on `main`.
4. **Scientific Data:** Accumulate `>= 30` cycles & `>= 120` pairs per population (`S2-03`), optionally set `CDSAPI_KEY` (`S2-04`), and authorize regional CMIP6 NetCDF subset download (`S2-06`).
