# Phase 7 — Historical Backtest Report

## 1. Frozen Model Split Boundaries & Leakage Prevention
Inspected [manifest.json](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/artifacts/local_resnet_v4/manifest.json):
- **Training Split:** `2005-01-01 .. 2019-12-31`
- **Validation Split:** `2020-01-01 .. 2021-12-31`
- **Held-Out Verification Split:** `>= 2022-01-01` (enforced by `check_temporal_leakage()` in [backtest_engine.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/backtest_engine.py)).

## 2. Backtest Classification & Status
- Any hindcast run initialized from ERA5-derived fields and verified against IMD gridded rainfall is classified as `CONTROLLED_HISTORICAL_HINDCAST` (never operational forecast).
- Live `GET /api/verification/backtest` reports `supported_leads_days: [1, 2, 4, 6, 8]` and `experiments: []` until a full held-out (`>= 2022`) IMD gridded rainfall year is staged locally (`imdpune.gov.in` is TLS-gated).
- All 3 frozen checkpoints remain byte-identical.
