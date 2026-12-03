# Phase 8 — Observation Harmonisation Report

## Phase 7 Audit Finding & Fix
Inspection of Neon `weather_observations` for Bengaluru (`IN009010100`) showed all `145` records carry GHCN attributes `H,,2` (`MFLAG='H'`, `QFLAG=''`, `SFLAG='2'`), indicating daily summaries derived from hourly/synoptic reports.

## Harmonisation Rules Implemented
- `classify_ghcn_reporting_interval(mflag, sflag)` in [ghcn_observation_adapter.py](file:///c:/Users/gokul/OneDrive/Documents/projects/Yugaantar-Track2/MonsoonVerse/backend/providers/ghcn_observation_adapter.py):
  - `MFLAG='H'` or `SFLAG in ('S','2')` → `SYNOPTIC_24H_PERIOD` (`23:59 UTC`, not `08:30 IST`)
  - `SFLAG in ('I','0','1','N')` → `LOCAL_STANDARD_DAY` (`08:30 IST` = `03:00 UTC`)
  - `MFLAG='A'` → `MULTI_DAY_ACCUMULATION` (rejected for daily matching)
  - Otherwise → `UNKNOWN_REPORTING_INTERVAL` (rejected for daily matching)
- **Maturity Status:** `PROVISIONAL` (`< 60` days old) vs `FINAL` (`>= 60` days old); re-synced `145` Bengaluru rows to Neon with `mflag`, `qflag`, `sflag`, `reporting_interval`, and `maturity_status`.
