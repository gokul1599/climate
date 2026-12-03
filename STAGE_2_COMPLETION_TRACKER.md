# STAGE 2 COMPLETION TRACKER

| Subphase | Scope | Status | Key Evidence |
| :--- | :--- | :---: | :--- |
| **Stage 2.1A** | Forecast Data Audit, Unified Contracts, Multi-Model Comparison, Verification & Trust UI | `DONE` | `backend/forecast_intelligence.py`, `backend/forecast_intelligence_routes.py`, `ForecastTrustCenterPage.tsx`, Browser QA HTTP 200 |
| **Stage 2.1B** | Genuine ECMWF IFS `enfo` (`type=pf/ef`) Ensemble Ingestion, Stats & Threshold Probabilities | `DONE` | 50/50 members (`2t`, `tp`, `f024`, `35,866,256` B) archived in Neon S3 & decoded via `ecCodes 2.45.0` |
| **Stage 2.1D** | Ensemble Member/Summary/Probability Persistence, Accumulation & Valid-Time Verification | `ENGINEERING_DONE_ACCUMULATING` | Migration `011` applied; `800` members, `16` summaries, `16` probs persisted; `1` cycle (`AWAITING_VALID_TIME`); `126` pytest + `69` vitest passed |
| **Stage 2.1C** | Model Skill & Statistical Calibration | `DEFERRED_ACCUMULATION` | Cluster-bootstrap CIs implemented; calibration marked `DEFERRED` until ≥30 init cycles & ≥120 matched pairs |
| **Stage 2.2A** | ERA5 & ERA5-Land Reanalysis via Open-Meteo Historical API (No-Key) + CDS Optional Fallback | `DONE_LIVE_PILOT_VERIFIED` | Live Telangana `era5` (`30` rows, `7,062` B) & `era5_land` (`54` rows, `11,405` B) archived in Neon S3 (`roundtrip_verified`), `78` non-torch pytest + `69` vitest + Browser QA passed |
| **Stage 2.2B** | ERA5 / ERA5-Land Historical Backfill & 1991–2020 WMO Normals | `IMPLEMENTED_AND_VALIDATED` | `1991–2020` Telangana pilot (`60/60` chunks, `120` manifest rows, `504,068` daily rows, `16,560` monthly aggregates, `782` `WMO_1203_METHOD_CRITERIA_MET` normals); Neon S3 `145.06 MiB` (`2.83%`) |
| **Stage 2.2B.1** | Scientific Integrity Audit, Independent Reproduction & Data Quality Validation | `SCIENTIFICALLY_VALIDATED_WITH_LIMITATIONS` | Circular `wind_dir_deg`, WMO Sec. 4.4 parameter-specific completeness, day-weighted normals, `WMO_1203_METHOD_CRITERIA_MET` label, `10/10` independent reproductions, `6/6` S3 read-back SHA-256 checks; `7/7` Stage 2.2B pytest + `69/69` vitest + Browser QA passed (Torch/NetCDF tests blocked on Windows by `WinError 4551`) |
| **Stage 2.3** | CMIP6 Future Scenarios (`ssp126/245/585`) | `METADATA_DESIGN_READY` | `TemporalClass.PROJECTION` schema & India-focused variable plan (`tas`, `tasmax`, `pr`) documented |
