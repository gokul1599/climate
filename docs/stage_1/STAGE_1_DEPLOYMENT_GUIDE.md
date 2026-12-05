# MONSOONVERSE — STAGE 1 DEPLOYMENT GUIDE

## 1. Prerequisites
- **Linux Host**: Ubuntu 24.04+ (or Docker host) with Python 3.12, `libeccodes0` (`ecCodes >= 2.45`), and outbound HTTPS access to NOAA NOMADS, ECMWF Open Data, NOAA NCEI/AWC, Ogimet, Neon PostgreSQL, and Neon S3.
- **Database**: Neon PostgreSQL (`neondb`) with migrations `001`–`013` applied and least-privileged `monsoonverse_app` role (`rolsuper=false, rolbypassrls=false`, `auth_audit_logs` `ar` append-only).
- **Object Storage**: Neon S3 bucket (`monsoonverse-artifacts`).

## 2. Deployment Options
- **Option A — GitHub Actions Scheduled Batch Runner (Configured on `main`)**:
  - Workflow: `.github/workflows/monsoonverse-forecast-ingestion.yml` (`refs/heads/main`-guarded, SHA-pinned, step-scoped secrets).
  - Requires owner configuration of `6` repository secrets (`DATABASE_URL`, `MONSOONVERSE_S3_BUCKET`, `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`).
- **Option B — Always-On Linux `systemd` Host (`HOST_NOT_PROVISIONED`)**:
  - Follow [`deploy/systemd/README.md`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/deploy/systemd/README.md) to create the `monsoonverse` system user, `/etc/monsoonverse/worker.env` (`0600`), install `monsoonverse-worker.service` & `monsoonverse-worker.timer`, and enable `systemctl enable --now monsoonverse-worker.timer`.
  - Alternative container build: `Dockerfile.worker` + `docker-compose.worker.yml`.
