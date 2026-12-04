# Phase 7 — Blockers & Readiness Report

## 1. Provider Operational Readiness Matrix
| Provider / Dataset | Configured | Accessible | Ingesting | Data Validated | Scientifically Usable | Production-Ready |
|---|---|---|---|---|---|---|
| `noaa-ghcn-daily-india` (NOAA NCEI) | Yes | Yes (HTTP 200) | Yes (`145` rows Bengaluru) | Yes (unit/QFLAG/08:30 IST) | Yes (`TemporalClass.OBSERVATION`) | Yes (point verification) |
| `nasa-power` (MERRA-2 / CERES) | Yes | Yes (HTTP 200, UTC) | Yes (`105` rows Mumbai) | Yes (UTC, native/derived units) | Yes (`TemporalClass.REANALYSIS`, not obs) | Yes (historical reanalysis) |
| `imd-gridded-rainfall-0p25` (IMD) | Yes | Blocked (`TLS_OR_PORTAL_GATED`) | Local NetCDF/GRD ready | Yes (`135×129` + QC) | Yes (once staged) | Blocked by IMD TLS/licensing |
| `imd-dsp-station-obs` (IMD DSP) | No | Portal login (`HTTP 200`) | No | No | Pending DSP license | Blocked by DSP registration |
| `copernicus-cds-era5` / `-land` | No (`CDSAPI_KEY` unset) | Gated | No | Contract ready | Pending `CDSAPI_KEY` | Blocked by `CDSAPI_KEY` |

## 2. Remaining Blockers (Separated)
- **Access / Infrastructure:** `imdpune.gov.in` TLS certificate chain failure (`CERTIFICATE_VERIFY_FAILED`); `dsp.imdpune.gov.in` portal registration; `CDSAPI_KEY` not configured.
- **Licensing:** IMD 0.25° and DSP datasets prohibit commercial redistribution (`IMD-Research-NonCommercial` / `IMD-DSP-Restricted`).
- **Data / Verification:** `forecast_runs` stores run-level metadata without daily point forecast values overlapping `2026-10-01..2026-11-18` GHCN-Daily observations, leaving live matched pairs at `0 / 20` (`INSUFFICIENT_DATA`) and calibration `DEFERRED`.

## 3. Recommended Next Phase (Independent Assessment)
**Operational Point-Forecast Archival & Automated Daily GHCN-Daily + IMD Verification Pipeline** (persisting daily NWP forecast point values at WMO station coordinates so live `matched_samples` crosses `>= 20` and `>= 90` naturally over 30–90 days, enabling genuine live skill scoring and conditional calibration before any CMIP6 work).
