# STAGE 1.2 DURABLE STORAGE VALIDATION

## 1. Provider Evaluation & Recommendation
| Criterion | **Cloudflare R2 (Recommended)** | **AWS S3 (`ap-south-1` Mumbai)** |
| :--- | :--- | :--- |
| S3 API Compatibility | Full S3-compatible (`boto3` `endpoint_url`) | Native AWS S3 |
| Egress Cost | **$0 / GB** (critical for GRIB2 re-reads & verification) | ~\$0.09 / GB internet egress |
| Storage Cost & Free Tier | \$0.015/GB-mo; **10 GB/mo + 1M Class A + 10M Class B free** | ~\$0.025/GB-mo; 12-mo 5 GB free tier |
| Lifecycle / Retention | Bucket lifecycle rules + object metadata | S3 Lifecycle rules + Glacier |
| Region / Latency | Global edge + APAC/India PoPs | Direct `ap-south-1` (Mumbai) |
| **Decision** | **Primary Recommended Provider** | Enterprise alternative if AWS-only |

## 2. Adapter Capabilities Implemented (`backend/storage.py`)
`S3CompatibleObjectStore` supports: upload (`put_bytes`), download (`get_bytes`), `list_keys(prefix)`, `exists`, `head` with `sha256` & `byte_size` metadata, `retention_days` metadata, bounded exponential-backoff retries (`_retry`), and duplicate-upload safety (idempotent skip when `sha256` & `byte_size` match).

## 3. Live Configuration & Integration Status
- **Environment Audit:** `MONSOONVERSE_S3_BUCKET`, `MONSOONVERSE_S3_ENDPOINT`, `AWS_ACCESS_KEY_ID`, `MONSOONVERSE_S3_ACCESS_KEY_ID` are `UNSET` in `.env`.
- **Current State:** `DEV_LOCAL_ONLY` (`durable_production_storage = false`).
- **Local Integrity Verified:** `16/16` local artifacts (`39,533,467` bytes, `0` corrupted).
- **Gate Status:** `BLOCKED_MISSING_CREDENTIALS` — live GFS/ECMWF S3 upload/restart/checksum proof awaits owner-supplied R2/S3 credentials in `.env`.
