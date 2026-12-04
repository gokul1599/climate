# Stage 1 — GHCN Reporting Interval Audit

- **Official Source:** `https://www.ncei.noaa.gov/pub/data/ghcn/daily/readme.txt` (`HTTP 200`).
- **Audit Corrections:**
  - `SFLAG='2'` (SSOD v2) → `SOURCE_INTERVAL_UNVERIFIED` (not assumed `SYNOPTIC_24H_PERIOD` or `08:30 IST`).
  - `MFLAG='H'` on `PRCP` → flagged as `QualityFlag.DEGRADED_PROVIDER` (`value=None`) due to zero/trace ambiguity.
  - `MFLAG='A'` on `PRCP` → `PARTIAL_DAY_ACCUMULATION` (6-hour report, excluded from 24h daily verification).
- **Revision Trail:** `145` audit rows recorded in `observation_revisions`.
