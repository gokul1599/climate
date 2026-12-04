# STAGE 1.5 STORAGE CAPACITY AND COST REPORT

## Neon Free Plan Allowance (Zero-Card)
- **PostgreSQL Storage:** `1 GB` per project
- **Object Storage:** `5 GB` per project
- **Compute:** `100 CU-hours` / month
- **Public Network Transfer:** `5 GB` / month

## Current Measured Usage & Guardrails
- **Local Forecast/Observation Artifacts:** `39,533,467` bytes (~`0.037 GB`, **0.74%** of 5 GB free allowance; `4.963 GB` remaining if uploaded).
- **Implemented Guardrail (`check_storage_quota_status` in [backend/storage.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/storage.py)):**
  - `< 50%`: `NORMAL`
  - `50%–75%`: `MONITOR`
  - `75%–90%`: `WARNING`
  - `90%–95%`: `STOP_OPTIONAL_ARCHIVAL`
  - `>= 95%`: `BLOCK_NON_ESSENTIAL_UPLOADS`
- Zero paid upgrades, zero cards, and zero silent data deletion.
