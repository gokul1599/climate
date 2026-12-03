# STAGE 1.5 GFS / ECMWF LIVE TRANSFER REPORT

## Local Artifact Inventory
- **NOAA GFS GRIB2 (`%TEMP%\monsoonverse_object_store\forecasts\noaa-gfs\20261129\00z\`):** `f000.grib2` (`195,321` B), `f006.grib2` (`327,274` B), `f012.grib2` (`334,288` B), `f024.grib2` (`350,654` B).
- **ECMWF IFS GRIB2:** Previously decoded in WSL2 (`192` pts persisted in Neon `forecast_point_series`); `/tmp/monsoonverse_object_store` cleared on WSL2 reboot (can be re-fetched via `archive_ecmwf_ifs_cycle` when live Neon credentials are present).

## Live Transfer Status (`validation/stage-1-5/`)
- **Actually Uploaded:** None (`BLOCKED_MISSING_CREDENTIALS`).
- **Independently Downloaded:** None (`BLOCKED_MISSING_CREDENTIALS`).
- **Mock-Tested:** Duplicate skip, `OBJECT_CONFLICT`, `PermissionError`, `TimeoutError`, and `s3v4` + `addressing_style="path"` verified via mocked `boto3` tests.
