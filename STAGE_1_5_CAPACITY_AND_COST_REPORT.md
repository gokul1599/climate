# STAGE 1.5 CAPACITY AND COST REPORT

- **Plan:** Neon Free (zero-card; `5.0 GB` Object Storage, `1.0 GB` PostgreSQL, `100 CU-hours`/mo, `5.0 GB`/mo public network transfer).
- **Local Artifact Footprint:** `4` NOAA GFS GRIB2 files (`1,207,537` bytes) + earlier `39.5 MB` collection (`0.74%` of `5.0 GB` free quota).
- **Remote Usage:** Not yet measurable programmatically (`BLOCKED_MISSING_CREDENTIALS`; owner can inspect in Neon Console → **Object Storage**).
- **Guardrails:** `check_storage_quota_status()` enforces `50%` (`MONITOR`), `75%` (`WARNING`), `90%` (`STOP_OPTIONAL_ARCHIVAL`), `95%` (`BLOCK_NON_ESSENTIAL_UPLOADS`).
