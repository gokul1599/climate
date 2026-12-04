# STAGE 1.4 DURABLE STORAGE REPORT

## Provider Selection
- **Primary Recommended Provider:** **Cloudflare R2** (`\$0` internet egress, `\$0.015/GB-mo` Standard, permanent `10 GB/mo + 1M Class A + 10M Class B` free tier, S3-compatible SigV4 API).
- **Alternative:** AWS S3 `ap-south-1` (Mumbai).

## Adapter Audit ([backend/storage.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/storage.py))
- `put_bytes` (with single non-retried `head_object` duplicate check + `sha256` & `retention_days` metadata), `get_bytes`, `list_keys(prefix)`, `exists`, `head`, bounded `boto3` timeouts (`10s` connect / `30s` read), and exponential backoff `_retry` all implemented and unit-tested.

## Live Provisioning Status
- `MONSOONVERSE_S3_BUCKET`: `False` | `MONSOONVERSE_S3_ENDPOINT`: `False` | `S3_KEYS_SET`: `False`
- **Current State:** `DEV_LOCAL_ONLY` (`16/16` local artifacts / `39,533,467` bytes SHA-256 verified).
- **Remaining Owner Action:** Provision a Cloudflare R2 bucket + API token, set `MONSOONVERSE_S3_BUCKET`, `MONSOONVERSE_S3_ENDPOINT`, `MONSOONVERSE_S3_ACCESS_KEY_ID`, and `MONSOONVERSE_S3_SECRET_ACCESS_KEY` in `.env`, and run live GFS/ECMWF upload, worker restart, and SHA-256 retrieval checks.
