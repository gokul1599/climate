# STAGE 1.3 DURABLE STORAGE REPORT

## Objective
Independently evaluate S3-compatible providers against current pricing/docs, harden `backend/storage.py`, and verify live durable storage status.

## Provider Evaluation (Independent Comparison)
| Criterion | **Cloudflare R2 (Selected Primary)** | **AWS S3 (`ap-south-1` Mumbai)** |
| :--- | :--- | :--- |
| S3 API Compatibility | Full SigV4 S3 API (`https://<ACCOUNT_ID>.r2.cloudflarestorage.com`) | Native AWS S3 |
| Standard Storage | \$0.015 / GB-month | \$0.025 / GB-month (first 50 TB) |
| Internet Egress | **\$0 / GB (unlimited free egress)** | \$0.1093 / GB (after 100 GB/mo AWS-wide free tier) |
| Free Tier | **Permanent:** 10 GB/mo + 1M Class A + 10M Class B | 12-month: 5 GB + 20K GET + 2K PUT |
| Lifecycle / Retention | Bucket lifecycle rules + object metadata | S3 Lifecycle + Glacier tiers |
| **Recommendation** | **Cloudflare R2** (eliminates egress cost on repeated GRIB2 reads) | Enterprise alternative if AWS-only |

## Adapter Hardening ([backend/storage.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/storage.py))
- Bounded `boto3` `Config(connect_timeout=10, read_timeout=30, retries={"max_attempts": 1})`.
- Single non-retried `head_object` duplicate check in `put_bytes()`, SHA-256 & `retention_days` metadata, `list_keys(prefix)`, exponential backoff `_retry`.
- Mocked contract test `test_s3_compatible_store_upload_retry_list_and_dedup` passed (`0` live cloud claims).

## Live Configuration & Remaining Actions
- **Current State:** `DEV_LOCAL_ONLY` (`MONSOONVERSE_S3_BUCKET` and keys unset in `.env`; local `16/16` artifacts / `39,533,467` bytes SHA-256 verified).
- **Gates G3, G4, G5:** `BLOCKED_MISSING_CREDENTIALS`
- **Owner Action:** Provision an R2 (or S3) bucket + API token, populate `MONSOONVERSE_S3_BUCKET`, `MONSOONVERSE_S3_ENDPOINT`, `MONSOONVERSE_S3_ACCESS_KEY_ID`, `MONSOONVERSE_S3_SECRET_ACCESS_KEY` in `.env`, and run live upload/restart/checksum verification.
