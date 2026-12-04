# STAGE 1.5 NEON CREDENTIAL AND ENDPOINT AUDIT

## Credential & Endpoint Presence (No Secrets Printed)
- `NEON_API_KEY`: `False`
- `AWS_ACCESS_KEY_ID`: `False`
- `AWS_SECRET_ACCESS_KEY`: `False`
- `AWS_ENDPOINT_URL_S3`: `False`
- `AWS_REGION`: `False`
- `MONSOONVERSE_S3_BUCKET`: `False`
- `.env.neon-storage.local`: Does not exist yet (added to `.gitignore`).

## Python Environment Audit (Separate Runtimes)
1. **Windows `.venv`:** `C:\Users\gokul\OneDrive\Documents\projects\Yugaantar-Track2\.venv\Scripts\python.exe` — `boto3 1.44.13` installed.
2. **WSL2 System Python (`/usr/bin/python3`):** `ecCodes 2.45.0`, `psycopg 3.3.2`, no `pip` / no `boto3` (PEP-668 protected).
3. **Actual WSL2 Worker Python (`.venv_wsl`):** `/mnt/c/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.venv_wsl/bin/python` — `boto3 1.44.15`, `ecCodes 2.45.0`, `psycopg 3.3.2`. Verified `S3CompatibleObjectStore` (`s3v4`, `addressing_style="path"`).
