# STAGE 1.5 R2 LIVE INTEGRATION REPORT

## Secure Configuration Preflight (No Values Printed)
- `MONSOONVERSE_S3_BUCKET`: **Not configured** (`False`)
- `MONSOONVERSE_S3_ENDPOINT`: **Not configured** (`False`, HTTPS check: `False`)
- `MONSOONVERSE_S3_ACCESS_KEY_ID` / `AWS_ACCESS_KEY_ID`: **Not configured** (`False`)
- `MONSOONVERSE_S3_SECRET_ACCESS_KEY` / `AWS_SECRET_ACCESS_KEY`: **Not configured** (`False`)
- **Active Storage Backend:** `LocalArtifactObjectStore` (`DEV_LOCAL_ONLY`)

## Live Integration Status
- **Status:** **BLOCKED (Not Executed — Credentials Absent)**
- Per Stage 1.5 rules, live R2 tests (A–G) were **not** fabricated or substituted with mocked tests.
- Mocked contract tests in [test_stage1_2_closeout.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage1_2_closeout.py) and [test_stage1_5_closeout.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/tests/test_stage1_5_closeout.py) verify adapter behavior (`put_bytes`, `get_bytes`, `list_keys`, `head`, duplicate skip, `PermissionError`, `TimeoutError`, `CREDENTIALS_MISSING`).

## Note on Retention
`retention_days` (`MONSOONVERSE_S3_RETENTION_DAYS`, default `90`) is stored as object metadata (`Metadata={"sha256": ..., "retention_days": ...}`) and **does not enforce automatic object expiration**; an actual Cloudflare R2 bucket lifecycle rule must be configured by the owner if automatic deletion is desired.
