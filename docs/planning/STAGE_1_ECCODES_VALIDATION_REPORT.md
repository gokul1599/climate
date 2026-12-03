# Stage 1 — ecCodes Validation Report

1. `python3 -m backend.worker_cli --health` in WSL2 Ubuntu: `{"status": "ok", "eccodes": {"available": true, "python_eccodes_version": "2.45.0", "c_library_version": "2.45.0"}}`.
2. **Real NOAA GFS 0.25° (`2026-11-29 00z f024`) Decode:** `12` GRIB2 messages decoded (`prmsl`, `t`, `2t`, `2r`, `tmax`, `tmin`).
3. **Real ECMWF IFS 0.25° (`2026-11-28 12z`) Decode:** `192` station points decoded (`10u`, `10v`, `2d`, `2t`, `msl`, `tp`) via `eccodes.codes_grib_new_from_file`.
4. **Template 5.42 CCSDS/AEC Verification:** `packingType: grid_ccsds`, `496` points, mean `297.5`.
