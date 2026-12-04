# STAGE 2.1I — GITHUB ACTIONS SECRET INVENTORY

All environment variables below were verified directly against `backend/` source code (`backend/db.py`, `backend/storage.py`, `backend/worker_cli.py`) and [`.github/workflows/monsoonverse-forecast-ingestion.yml`](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/.github/workflows/monsoonverse-forecast-ingestion.yml). **No secret values are stored or printed in this repository.**

---

## 1. Required GitHub Repository Secrets (6 Total)

| # | Secret Name | Purpose | Consuming Module(s) | Required Permissions / Scope | Credential Source |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | `DATABASE_URL` | Neon PostgreSQL connection string for forecast/obs/worker persistence | `backend/db.py` (`get_database_url`) | Least-privileged role `monsoonverse_app` (`rolsuper=False`, `rolbypassrls=False`); read/write on forecast, observation, ensemble, and worker tables | Neon Console → Connection Details (`monsoonverse_app`) |
| 2 | `MONSOONVERSE_S3_BUCKET` | Target Neon Object Storage bucket name (`monsoonverse-artifacts`) | `backend/storage.py` (`S3CompatibleObjectStore`) | Bucket identifier | Neon Console → Storage |
| 3 | `AWS_ENDPOINT_URL_S3` | Neon S3-compatible endpoint URL | `backend/storage.py` (`S3CompatibleObjectStore`) | HTTPS endpoint URL | Neon Console → Storage |
| 4 | `AWS_REGION` | S3 region configured for the Neon bucket | `backend/storage.py` (`S3CompatibleObjectStore`) | Region string | Neon Console → Storage |
| 5 | `AWS_ACCESS_KEY_ID` | S3v4 access key ID for Neon Object Storage | `backend/storage.py` (`S3CompatibleObjectStore`) | Bucket-scoped `GetObject`, `PutObject`, `HeadObject`, `ListBucket` | Neon Console → Storage Credentials |
| 6 | `AWS_SECRET_ACCESS_KEY` | S3v4 secret key paired with `AWS_ACCESS_KEY_ID` | `backend/storage.py` (`S3CompatibleObjectStore`) | Paired with `AWS_ACCESS_KEY_ID` | Neon Console → Storage Credentials |

---

## 2. Optional Secrets (Not Required for Core Scheduled Accumulation)
- `IMD_API_KEY`, `CDSAPI_KEY`, `OPENAQ_API_KEY`, `NASA_EARTHDATA_TOKEN`, `FIRMS_MAP_KEY`: Consumed only by optional/secondary endpoints; **not** required by `monsoonverse-forecast-ingestion.yml` (which ingests NOAA GFS, ECMWF IFS, ECMWF IFS ENS, NOAA GHCN, NOAA AWC METAR, and WMO SYNOP Ogimet).

---

## 3. Security & Role Verification
- **PostgreSQL Role**: Live inspection verified `DATABASE_URL` connects as `monsoonverse_app` (`rolsuper = False`, `rolbypassrls = False`) — **not** a superuser role.
- **Neon Object Storage**: Uses static S3v4 credentials (`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`). GitHub OIDC federation is **not** assumed.
- **Public-Repo Guard**: `monsoonverse-forecast-ingestion.yml` triggers only on `schedule` and `workflow_dispatch` (`if: github.event_name == 'schedule' || github.event_name == 'workflow_dispatch'`), never on `pull_request` or `pull_request_target`.

---

## 4. Owner Configuration, Rotation & Revocation Procedure
1. **Configure**: In GitHub (`https://github.com/gokul1599/climate`), open **Settings → Secrets and variables → Actions → New repository secret** and add each of the 6 secret names above directly. Never paste secret values into chat or commit `.env` files.
2. **Rotate**: Generate new credentials in the Neon Console (PostgreSQL password or Storage S3 key pair), update the corresponding GitHub Repository Secret(s), run one `workflow_dispatch` smoke test, and then revoke the old credential in Neon.
3. **Revoke**: Immediately delete or disable the compromised key in Neon Console and remove/replace the secret in GitHub Repository Settings.
