"""Phase 9.4 Native ecCodes GRIB2 Decoder for ECMWF IFS 0.25° Open Data (Template 5.42 CCSDS/AEC).

Uses AWS S3 `ecmwf-forecasts` `.index` byte-ranges (`_offset`, `_length`) so only required
surface parameters (`2t`, `2d`, `10u`, `10v`, `msl`, `tp`) are downloaded instead of full global files.
Decodes using native C `eccodes` inside Linux (or any host where `eccodes` is installed).
"""
from __future__ import annotations

import hashlib
import json
import math
import tempfile
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np

from backend.contracts import QualityFlag
from backend.providers.catalog_loader import bounded_http_get, get_provider_config
from backend.providers.ghcn_observation_adapter import INDIA_GHCN_STATIONS
from backend.verification_engine import haversine_km
from backend.weather_store import get_runtime_object_store

TARGET_ECMWF_PARAMS = {"2t", "2d", "10u", "10v", "msl", "tp"}


def inspect_eccodes_runtime() -> dict[str, Any]:
    """Verify native ecCodes C library and Python binding availability."""
    try:
        import eccodes  # type: ignore[import-not-found]

        lib_ver = getattr(eccodes, "codes_get_api_version", lambda: "unknown")()
        return {
            "available": True,
            "python_eccodes_version": getattr(eccodes, "__version__", "unknown"),
            "c_library_version": str(lib_ver),
        }
    except Exception as exc:
        return {
            "available": False,
            "error": f"{type(exc).__name__}: {exc}",
        }


def fetch_and_decode_ecmwf_step(
    *,
    date_str: str,
    cycle_hh: str,
    step_hours: int,
    model: str = "ifs",
    mirror_base_url: str | None = None,
) -> dict[str, Any]:
    """Fetch byte-ranged ECMWF IFS 0.25° GRIB2 messages via `.index` and decode via native ecCodes."""
    import eccodes  # type: ignore[import-not-found]

    cfg = get_provider_config("ecmwf-open-data")
    base = mirror_base_url or "https://storage.googleapis.com/ecmwf-open-data"
    idx_url = f"{base}/{date_str}/{cycle_hh}z/{model}/0p25/oper/{date_str}{cycle_hh}0000-{step_hours}h-oper-fc.index"
    grib_url = idx_url.replace(".index", ".grib2")

    idx_resp = bounded_http_get(idx_url, provider_id="ecmwf-open-data", timeout_s=20.0, max_attempts=4)
    entries = [json.loads(line) for line in idx_resp.text.splitlines() if line.strip()]
    selected = [
        e for e in entries
        if e.get("levtype") == "sfc" and e.get("param") in TARGET_ECMWF_PARAMS and "_offset" in e and "_length" in e
    ]
    if not selected:
        raise ValueError(f"No target surface parameters found in {idx_url}")

    # Download each selected parameter via HTTP Range header with S3 503 backoff
    chunks: list[bytes] = []
    for e in selected:
        start = int(e["_offset"])
        end = start + int(e["_length"]) - 1
        for attempt in range(4):
            try:
                req = urllib.request.Request(
                    grib_url,
                    headers={"User-Agent": "MonsoonVerse-LinuxWorker/1.0", "Range": f"bytes={start}-{end}"},
                )
                with urllib.request.urlopen(req, timeout=25) as r:
                    chunks.append(r.read())
                time.sleep(0.35)
                break
            except urllib.error.HTTPError as exc:
                if exc.code in (429, 503) and attempt < 3:
                    time.sleep(1.5 * (attempt + 1))
                    continue
                raise

    grib_bytes = b"".join(chunks)
    sha256 = hashlib.sha256(grib_bytes).hexdigest()
    store = get_runtime_object_store()
    obj_ref = store.put_bytes(
        f"forecasts/ecmwf-ifs/{date_str}/{cycle_hh}z/f{step_hours:03d}.grib2",
        grib_bytes,
        content_type="application/octet-stream",
    )
    verified_ref = store.head(obj_ref.key)
    if verified_ref.byte_size != len(grib_bytes) or (verified_ref.sha256 and verified_ref.sha256 != sha256):
        raise ValueError(f"Remote ECMWF artifact verification mismatch for {obj_ref.key}")
    artifact_uri = getattr(obj_ref, "uri", str(obj_ref))

    init_dt = datetime.strptime(f"{date_str}{cycle_hh}", "%Y%m%d%H").replace(tzinfo=timezone.utc)
    valid_dt = init_dt + timedelta(hours=step_hours)
    run_id = f"ifs-{date_str}-{cycle_hh}z"

    station_points: list[dict[str, Any]] = []
    decoded_params: list[str] = []

    with tempfile.NamedTemporaryFile(suffix=".grib2", delete=True) as tmp:
        tmp.write(grib_bytes)
        tmp.flush()
        with open(tmp.name, "rb") as fh:
            while True:
                gid = eccodes.codes_grib_new_from_file(fh)
                if gid is None:
                    break
                try:
                    short_name = str(eccodes.codes_get(gid, "shortName"))
                    units = str(eccodes.codes_get(gid, "units"))
                    step_type = str(eccodes.codes_get(gid, "stepType"))
                    start_step = int(eccodes.codes_get(gid, "startStep"))
                    end_step = int(eccodes.codes_get(gid, "endStep"))
                    step_range = str(eccodes.codes_get(gid, "stepRange"))
                    param_id = int(eccodes.codes_get(gid, "paramId"))
                    ni = int(eccodes.codes_get(gid, "Ni"))
                    nj = int(eccodes.codes_get(gid, "Nj"))
                    lat1 = float(eccodes.codes_get(gid, "latitudeOfFirstGridPointInDegrees"))
                    lon1 = float(eccodes.codes_get(gid, "longitudeOfFirstGridPointInDegrees"))
                    di = float(eccodes.codes_get(gid, "iDirectionIncrementInDegrees"))
                    dj = float(eccodes.codes_get(gid, "jDirectionIncrementInDegrees"))
                    i_neg = int(eccodes.codes_get(gid, "iScansNegatively"))
                    j_pos = int(eccodes.codes_get(gid, "jScansPositively"))
                    vals = np.asarray(eccodes.codes_get_values(gid), dtype=np.float64).reshape((nj, ni))

                    lats = (lat1 + np.arange(nj, dtype=np.float64) * dj) if j_pos else (lat1 - np.arange(nj, dtype=np.float64) * dj)
                    lons = (lon1 - np.arange(ni, dtype=np.float64) * di) if i_neg else (lon1 + np.arange(ni, dtype=np.float64) * di)
                    lons = ((lons + 180.0) % 360.0) - 180.0
                    decoded_params.append(short_name)

                    canon_map = {
                        "2t": ("t2m", "degC", "K"),
                        "2d": ("td2m", "degC", "K"),
                        "10u": ("u10", "m/s", "m/s"),
                        "10v": ("v10", "m/s", "m/s"),
                        "msl": ("msl", "hPa", "Pa"),
                        "tp": ("tp", "mm", "m"),
                    }
                    if short_name not in canon_map:
                        continue
                    var_name, norm_unit, native_unit = canon_map[short_name]

                    for loc_key, st in INDIA_GHCN_STATIONS.items():
                        slat, slon = float(st["lat"]), float(st["lon"])
                        slon_norm = ((slon + 180.0) % 360.0) - 180.0
                        i = int(np.argmin(np.abs(lats - slat)))
                        j = int(np.argmin(np.abs(lons - slon_norm)))
                        raw_v = float(vals[i, j])
                        if math.isnan(raw_v):
                            continue
                        if native_unit == "K":
                            norm_v = round(raw_v - 273.15, 2)
                        elif native_unit == "Pa":
                            norm_v = round(raw_v / 100.0, 2)
                        elif native_unit == "m" and var_name == "tp":
                            norm_v = round(raw_v * 1000.0, 3)  # ECMWF tp is in meters -> mm
                        else:
                            norm_v = round(raw_v, 3)

                        dist_km = round(haversine_km(slat, slon, float(lats[i]), float(lons[j])), 2)
                        is_accum = step_type == "accum" or var_name == "tp"
                        iv_start = (init_dt + timedelta(hours=start_step)) if is_accum else None
                        iv_end = (init_dt + timedelta(hours=end_step)) if is_accum else None
                        acc_hrs = (end_step - start_step) if is_accum else None
                        temp_agg = "accumulation" if step_type == "accum" else ("instantaneous" if step_type == "instant" else step_type)
                        station_points.append(
                            {
                                "run_id": run_id,
                                "provider_id": "ecmwf-open-data",
                                "model_id": "ecmwf-ifs-0p25",
                                "cycle_label": f"{cycle_hh}z",
                                "init_time_utc": init_dt,
                                "lead_hours": end_step if is_accum else step_hours,
                                "valid_time_utc": iv_end if iv_end is not None else valid_dt,
                                "valid_interval_start_utc": iv_start,
                                "valid_interval_end_utc": iv_end,
                                "accumulation_hours": acc_hrs,
                                "temporal_aggregation": temp_agg,
                                "station_id": st["station_id"],
                                "location_key": loc_key,
                                "station_lat": slat,
                                "station_lon": slon,
                                "grid_lat": float(lats[i]),
                                "grid_lon": float(lons[j]),
                                "grid_distance_km": dist_km,
                                "spatial_method": "nearest_grid_0p25_eccodes",
                                "variable": var_name,
                                "source_param": f"{short_name}:sfc",
                                "value": norm_v,
                                "native_value": round(raw_v, 5),
                                "native_unit": native_unit,
                                "unit": norm_unit,
                                "quality_flag": QualityFlag.VALID.value,
                                "provenance": {
                                    "dataset_id": "ifs-0p25-oper",
                                    "index_url": idx_url,
                                    "artifact_uri": artifact_uri,
                                    "artifact_sha256": sha256,
                                    "license_id": "CC-BY-4.0",
                                    "attribution": "ECMWF Open Data (CC BY 4.0)",
                                    "decoder": "native_eccodes_linux",
                                    "grib_param_id": param_id,
                                    "grib_step_type": step_type,
                                    "grib_start_step": start_step,
                                    "grib_end_step": end_step,
                                    "grib_step_range": step_range,
                                    "grib_units": units,
                                },
                            }
                        )
                finally:
                    eccodes.codes_release(gid)

    return {
        "run_id": run_id,
        "init_time_utc": init_dt,
        "cycle_label": f"{cycle_hh}z",
        "step_hours": step_hours,
        "decoded_params": sorted(set(decoded_params)),
        "artifact_uri": artifact_uri,
        "artifact_sha256": sha256,
        "station_points": station_points,
    }
