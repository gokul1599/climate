# STAGE 2.1J — OWNER ACTIVATION CHECKLIST

1. **Review Exact Manifest & Diff**: Inspect [`STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_EXACT_RELEASE_FILE_MANIFEST.md) and confirm only the `10` tracked + `15` untracked files are selected (excluding the `88` CRLF-only files).
2. **Selectively Stage**: Run the exact `git add` commands in [`STAGE_2_1J_PUBLICATION_PACKAGE.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/STAGE_2_1J_PUBLICATION_PACKAGE.md) — **never** `git add -A`.
3. **Commit & Push**: Commit on `feature/conversational-location-explorer` and run `git push origin feature/conversational-location-explorer`.
4. **Open Pull Request**: Create PR `feature/conversational-location-explorer` → `main` on `https://github.com/gokul1599/climate` using the title and body in `STAGE_2_1J_PUBLICATION_PACKAGE.md`.
5. **Review PR & Security**: Verify `MonsoonVerse CI` passes, confirm `if: github.ref == 'refs/heads/main' && ...`, `permissions: contents: read`, `cancel-in-progress: false`, and SHA-pinned actions.
6. **Merge PR to `main`**: Required so `schedule:` triggers become eligible on the default branch.
7. **Configure 6 Repository Secrets**: In `Settings → Secrets and variables → Actions`, add `DATABASE_URL` (`monsoonverse_app`), `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, and `AWS_SECRET_ACCESS_KEY`.
8. **Verify Workflow Visibility**: Confirm **MonsoonVerse Autonomous Forecast Accumulation** is enabled under `https://github.com/gokul1599/climate/actions`.
9. **Run `workflow_dispatch` Smoke Test on `main`**: Confirm runner startup, `ecCodes` init, Neon DB/S3 connectivity, lock acquisition/release, no duplicate downloads, and zero exposed secrets in logs.
10. **Verify Neon Persistence**: Query `worker_heartbeats` (`worker_id = gha-<run_id>`), `forecast_ingestion_jobs`, `forecast_point_series`, and `s3://monsoonverse-artifacts` checksums.
11. **Observe Real Cron Run**: Wait for a `schedule`-triggered execution (`04:23`, `10:23`, `16:23`, or `22:23 UTC`) before classifying `SCHEDULED_EXECUTION_VERIFIED`.
