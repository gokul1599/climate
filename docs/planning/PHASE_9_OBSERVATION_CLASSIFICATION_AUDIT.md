# Phase 9 — Observation Classification Audit (GHCN-Daily `readme.txt`)

## Official NOAA Evidence (`https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt`)
- **`MFLAG = H`:** For `TMAX`/`TMIN`/`TAVG`, highest/lowest/average of hourly values; for `PRCP`, *"Station reported '0' as the amount for the day ... but at least one occurrence of precipitation was noted ... This could indicate that a trace occurred (or more if the value is missing)."*
- **`SFLAG = 2`:** *"Synoptic Summary of the Day (SSOD) 'version 2', the successor to GSOD (source 'S')"*.
- **`MFLAG = A`:** *"precipitation total from one report of 6-hour precipitation amount"* (partial-day, NOT multi-day).

## Corrections Applied
1. Reclassified `SFLAG='2'` from `SYNOPTIC_24H_PERIOD` to `SOURCE_INTERVAL_UNVERIFIED` until SSOD v2 cutoff semantics are verified.
2. Updated all `145` Bengaluru `SFLAG='2'` rows in Neon `weather_observations` with `145` audit entries in `observation_revisions` (`provider_version='phase9-ssod-v2-audit'`).
3. Excluded `SOURCE_INTERVAL_UNVERIFIED` and `PARTIAL_DAY_ACCUMULATION` from automated forecast matching.
