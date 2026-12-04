# Phase 9 — ecCodes Installation & Validation

## Native ecCodes 2.45.0 Verification (WSL2 Ubuntu Linux)
1. **Runtime Check (`python3 -m backend.worker_cli --health`):**
   `{"status": "ok", "eccodes": {"available": true, "python_eccodes_version": "2.45.0", "c_library_version": "2.45.0"}}`
2. **Real NOAA GFS 0.25° GRIB2 Decode (`2026-11-29 00z f024`):**
   Decoded `12` GRIB2 messages via `eccodes.codes_grib_new_from_file`: `prmsl` (`145×129`, mean `101897.874 Pa`), `t`, `2t` (`286.894 K`), `2r` (`59.636 %`), `tmax` (`18-24`, `288.219 K`), `tmin` (`18-24`, `286.769 K`).
3. **GRIB2 Template 5.42 (CCSDS/AEC) Encode + Decode Test:**
   `packingType = grid_ccsds`, `496` points, mean `297.5` — confirming `libaec0` + CCSDS support in `ecCodes 2.45.0`.
