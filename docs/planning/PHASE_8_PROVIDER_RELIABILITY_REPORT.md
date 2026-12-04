# Phase 8 — Provider Reliability Report

| Provider | Model | Retention Window | Live Status | Completeness & Error Handling |
|---|---|---|---|---|
| `noaa-gfs` (NOMADS / NODD) | `noaa-gfs-0p25` | Trailing 30 days | `COMPLETED` (`4/4` steps, `256` pts) | Bounded retries (max 3), SHA-256 checksums, partial-run preservation |
| `ecmwf-open-data` (AWS S3) | `ecmwf-ifs-0p25` | Trailing ~12 runs (2–3 days) | `PARTIAL` (`43` sfc index params) | Explicit `ECCODES_BINARY_DECODE_UNAVAILABLE` gate without `eccodes` |
| `noaa-ncei` (GHCN-Daily) | `noaa-ghcn-daily-india` | 1901–present | `HEALTHY_LIVE` (`145` pts synced) | `MFLAG`/`QFLAG`/`SFLAG` preservation + `PROVISIONAL`/`FINAL` maturity |
