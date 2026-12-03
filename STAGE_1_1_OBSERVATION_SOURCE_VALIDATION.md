# STAGE 1.1 OBSERVATION SOURCE VALIDATION

## 1. GHCN-Daily Observation Integrity (Unchanged Honest Gate)
- **Provider:** `noaa-ncei` (`noaa-ghcn-daily-india`)
- **Inspection Result:** India GHCN-Daily station records (e.g., `IN009010100` Bengaluru) carry `SFLAG = '2'` (GTS/synoptic exchange without documented local accumulation window boundary).
- **Classification:** Kept strictly as `ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED` (`t2m_max`, `tp`).
- **Verification Behavior:** Live query `GET /api/verification/model-comparison?location_key=bengaluru&variable=t2m_max&lead_hours=24` returned `0` matched samples (`INSUFFICIENT_DATA`), refusing to match daily GHCN against 00 UTC forecast cycles.

## 2. New Live Ground-Station Source: NOAA AWC METAR (WMO/ICAO)
- **Adapter:** `backend/providers/awc_metar_adapter.py`
- **Endpoint:** `https://aviationweather.gov/api/data/metar?ids=VABB,VIDP,VOMM,VECC,VOBL,VOHS&hours=48&format=json`
- **License:** `US-Gov-Public-Domain` (zero API key required)
- **Temporal Class:** `TemporalClass.OBSERVATION` (`observation`)
- **Reporting Interval:** `ObservationReportingInterval.UTC_INSTANT_SYNOP`
- **Maturity Status:** `PROVISIONAL`
- **Stations & Coverage (Live Neon `GET /api/operations/health`):**
  - `mumbai` (`VABB`): `67` `t2m` + `67` `wind_speed` (`2026-11-27` to `2026-11-29`)
  - `delhi` (`VIDP`): `66` `t2m` + `66` `wind_speed`
  - `chennai` (`VOMM`): `67` `t2m` + `67` `wind_speed`
  - `kolkata` (`VECC`): `68` `t2m` + `68` `wind_speed`
  - `bengaluru` (`VOBL`): `67` `t2m` + `67` `wind_speed`
  - `hyderabad` (`VOHS`): `66` `t2m` + `66` `wind_speed`
  - **Total ingested by `wsl-linux-worker-1`:** `800` normalized rows (`t2m` in `degC`, `wind_speed` in `m/s`).
