# STAGE 1.5 NEON OBJECT STORAGE REPORT

## Neon Project & Region Compatibility
- **Existing Hostname (non-sensitive):** `ep-proud-sun-biqngtnp-pooler.c-5.ap-southeast-1.aws.neon.tech`
- **Database:** `neondb` (connected & operational)
- **Region:** `aws-ap-southeast-1` (**AWS Asia Pacific — Singapore**, which is both a supported Neon Object Storage region and the preferred region).

## Object Storage Activation & S3 Compatibility Status
- **Provisioning Status:** `NOT_PROVISIONED_CREDENTIALS_ABSENT` (`AWS_ENDPOINT_URL_S3`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `MONSOONVERSE_S3_BUCKET`, and `NEON_API_KEY` are unset in `.env`; no Neon CLI `neonctl` installed).
- **Adapter Verification (Unit-Tested):** `boto3` configured with `signature_version="s3v4"` and `s3={"addressing_style": "path"}`.
- **Documented Neon Limitations Acknowledged:**
  - Bucket access is managed through Neon Console/CLI (not S3 ACL/policy writes).
  - Lifecycle expiration & versioning configurations are stored but **not enforced** by Neon Object Storage.
  - Bucket notifications and cross-region replication/CDN are not supported.
