# STAGE 1.5 NEON REGION AND CREDENTIAL AUDIT

## Region Audit
- Existing Neon PostgreSQL host `ep-proud-sun-biqngtnp-pooler.c-5.ap-southeast-1.aws.neon.tech` is in **`aws-ap-southeast-1` (Singapore)** — directly eligible for Neon Object Storage without creating a separate project or migrating the database.

## Credential Preflight (No Secrets Printed)
- `NEON_API_KEY`: `False` (unset)
- `AWS_ACCESS_KEY_ID`: `False` (unset)
- `AWS_SECRET_ACCESS_KEY`: `False` (unset)
- `AWS_ENDPOINT_URL_S3`: `False` (unset)
- `AWS_REGION`: `UNSET`
- `MONSOONVERSE_S3_BUCKET`: `UNSET`

## Required Owner Setup (Zero-Card Neon Console)
1. Open the existing Neon project (`aws-ap-southeast-1`) in Neon Console → **Object Storage** → **Create Bucket** named `monsoonverse-artifacts` (**Private**).
2. Generate least-privilege storage credentials (`storage:read`, `storage:write`) for the active branch.
3. Add to untracked `.env` (and `/etc/monsoonverse/worker.env` for systemd):
   ```dotenv
   MONSOONVERSE_S3_BUCKET=monsoonverse-artifacts
   AWS_ENDPOINT_URL_S3=<branch-storage-endpoint-from-neon-console>
   AWS_REGION=ap-southeast-1
   AWS_ACCESS_KEY_ID=<storage-access-key-id>
   AWS_SECRET_ACCESS_KEY=<storage-secret-access-key>
   ```
