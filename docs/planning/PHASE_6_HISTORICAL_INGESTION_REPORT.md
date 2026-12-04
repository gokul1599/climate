# Phase 6 — Historical Ingestion Report

## 1. Bounded Ingestion Design
`HistoricalIngestionService` ([historical_ingestion.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/historical_ingestion.py)) enforces:
- Maximum 366 days per ingestion job (`end_date >= start_date`).
- Validated location resolution via `resolve_location(location_key=...)`.
- Credential gating for `copernicus-cds-era5` and `copernicus-cds-era5-land` (`ACCESS_REQUIRES_CREDENTIALS` / `error_category='CREDENTIALS_MISSING'` when `CDSAPI_KEY` is unset).

## 2. Live NASA POWER Verification
Executed live `POST /api/historical/ingest` against `http://127.0.0.1:8000/api/historical/ingest` for `mumbai` (`2026-11-01` to `2026-11-15`, 7 variables: `t2m`, `t2m_max`, `t2m_min`, `tp`, `rh`, `ws10m`, `sw_down`):
- **Job ID:** `hist-nasa-power-mumbai-609a707d`
- **Status:** `COMPLETED` (`progress_pct: 100`)
- **Records Ingested:** `105` (15 days × 7 variables)
- **Object Store URI:** `local://historical/nasa-power/mumbai/2026-11-01_2026-11-15.json` (`2735` bytes)
- **SHA-256:** `3c87e9056d964b726cad359c9cff933fddbe91e52f0a5b625b1b6ac0b0881c33`
- **Temporal Class:** `reanalysis` (`US-Gov-Public-Domain`)
