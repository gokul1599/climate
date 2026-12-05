# MONSOONVERSE — STAGE 1 OWNER ACTIONS

Stage 1 engineering, Linux/ecCodes worker verification, live GFS/IFS/GHCN ingestion, Neon DB/S3 persistence, recovery tests, and reproducible verification are complete. Only owner-gated activation remains:

1. **Merge Local Stage 1 Fixes to `main`**: Open a PR from `feature/conversational-location-explorer` → `main` so `.github/workflows/monsoonverse-forecast-ingestion.yml` (with the Python `eccodes` fix), `deploy/systemd/*`, `tests/test_stage1_completion_recovery.py`, and `docs/stage_1/*` land on `main`.
2. **Configure `6` GitHub Repository Secrets** (`https://github.com/gokul1599/climate/settings/secrets/actions`):
   - `DATABASE_URL` (using least-privileged `monsoonverse_app` role)
   - `MONSOONVERSE_S3_BUCKET`
   - `AWS_ENDPOINT_URL_S3`
   - `AWS_REGION`
   - `AWS_ACCESS_KEY_ID`
   - `AWS_SECRET_ACCESS_KEY`
2. **Run Manual `workflow_dispatch` Smoke Test on `main`**: Trigger `.github/workflows/monsoonverse-forecast-ingestion.yml` and confirm Neon/S3 writes and lock release.
3. **Observe Scheduled Cron Run**: Verify at least one `schedule` execution (`23 4,10,16,22 * * *` UTC = `09:53, 15:53, 21:53, 03:53` IST).
4. **Provision Always-On Linux Host (Optional for 24/7 `systemd`)**: Follow [`docs/stage_1/STAGE_1_DEPLOYMENT_GUIDE.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/docs/stage_1/STAGE_1_DEPLOYMENT_GUIDE.md) and [`deploy/systemd/README.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/deploy/systemd/README.md) when an approved Linux VM/container host is provisioned.
