# STAGE 1.5 STORAGE FAILURE AND SECURITY REPORT

## Failure-Mode & Duplicate-Protection Coverage (Unit/Mock-Tested)
- **Missing Credentials:** Raises `StorageError` (`MONSOONVERSE_S3_BUCKET ...`).
- **Different SHA-256 Conflict (`put_bytes`):** Raises `StorageError("OBJECT_CONFLICT")` with `put_object` call count = `0` (original preserved).
- **Same SHA-256 Duplicate:** Skips re-upload and returns existing `ObjectRef`.
- **Head `AccessDenied` / `PermissionError`:** Propagated immediately (`put_object` not called).
- **Put `PermissionError` / Get `TimeoutError`:** Retried up to `max_attempts`, then raised cleanly (no silent fallback to local).

## Security & Secret Hygiene
- `.gitignore` excludes `.env`, `.env.local`, `.env*.local`, `.env.neon-storage.local`, `worker.env`, `*.env`, `.venv_wsl/`.
- `SECRET_LEAKS_FOUND: 0` in `dashboard/dist/assets/*.js`.
- Zero credentials printed in logs or reports.
