"""Phase 7.2 IMD 0.25° × 0.25° Gridded Rainfall Observation Adapter.

Supports official IMD Pai et al. (2014) NetCDF (.nc) and Binary GRD (.grd) formats:
- Validates 135 longitude (66.5E..100.0E) × 129 latitude (6.5N..38.5N) grid at 0.25° spacing
- Enforces leap-year day count (365 vs 366)
- Detects missing values (-999.0 / NaN / >1e10), negative rainfall, extremes (>1000 mm/day)
- Never replaces missing values with zero
- Stores raw gridded files in LocalArtifactObjectStore and metadata/QC in Neon
"""
from __future__ import annotations

import calendar
import hashlib
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

import numpy as np
import xarray as xr

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.weather_store import get_runtime_object_store

IMD_EXPECTED_NLON = 135
IMD_EXPECTED_NLAT = 129
IMD_LON_MIN = 66.5
IMD_LON_MAX = 100.0
IMD_LAT_MIN = 6.5
IMD_LAT_MAX = 38.5
IMD_MISSING_THRESHOLD = -900.0
IMD_EXTREME_MM_DAY = 1000.0


def probe_imd_netcdf_portal(timeout_s: float = 10.0) -> dict[str, Any]:
    """Check live TLS/HTTP accessibility of IMD 0.25° NetCDF portal without bypassing SSL."""
    url = "https://imdpune.gov.in/cmpg/Griddata/Rainfall_25_NetCDF.html"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "MonsoonVerse-Audit/1.0"})
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            return {"reachable": True, "status": resp.status, "url": url}
    except Exception as exc:
        return {
            "reachable": False,
            "error_type": type(exc).__name__,
            "reason": str(exc),
            "url": url,
            "status": "TLS_OR_PORTAL_GATED",
        }


def parse_imd_netcdf_file(path: str | Path, *, year: int | None = None) -> dict[str, Any]:
    """Parse and quality-control an IMD 0.25° NetCDF file."""
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"IMD NetCDF file not found: {p}")

    with xr.open_dataset(p) as ds:
        var_name = next((v for v in ("RAINFALL", "rf", "rain", "tp", "precipitation") if v in ds.data_vars), None)
        if var_name is None:
            raise ValueError(f"No recognized rainfall variable in {list(ds.data_vars)}")

        da = ds[var_name]
        lat_name = next((c for c in da.dims if "lat" in c.lower()), None)
        lon_name = next((c for c in da.dims if "lon" in c.lower()), None)
        time_name = next((c for c in da.dims if "time" in c.lower()), None)
        if not (lat_name and lon_name and time_name):
            raise ValueError(f"Missing required (time, lat, lon) dimensions: {da.dims}")

        da = da.transpose(time_name, lat_name, lon_name)
        lats = np.asarray(ds[lat_name].values, dtype=np.float64)
        lons = np.asarray(ds[lon_name].values, dtype=np.float64)
        arr = np.asarray(da.values, dtype=np.float32)

        # Normalize descending latitude to ascending 6.5N -> 38.5N
        if lats.size > 1 and lats[0] > lats[-1]:
            lats = lats[::-1]
            arr = arr[:, ::-1, :]

        units = str(da.attrs.get("units", "mm")).strip()
        times_raw = ds[time_name].values
        inferred_year = year or int(str(times_raw[0])[:4])
        attrs = {str(k): str(v) for k, v in ds.attrs.items()}

    return _validate_imd_grid_and_qc(
        arr=arr,
        lats=lats,
        lons=lons,
        year=inferred_year,
        units=units,
        raw_bytes=p.read_bytes(),
        source_format="netcdf",
        attrs=attrs,
    )


def parse_imd_grd_bytes(raw_bytes: bytes, *, year: int) -> dict[str, Any]:
    """Parse an official IMD 0.25° binary .grd file (little-endian float32, T × 129 × 135)."""
    expected_days = 366 if calendar.isleap(year) else 365
    expected_floats = expected_days * IMD_EXPECTED_NLAT * IMD_EXPECTED_NLON
    arr_flat = np.frombuffer(raw_bytes, dtype="<f4")
    if arr_flat.size != expected_floats:
        raise ValueError(
            f"IMD GRD size mismatch for year {year}: expected {expected_floats} float32 values "
            f"({expected_days} days × {IMD_EXPECTED_NLAT} × {IMD_EXPECTED_NLON}), got {arr_flat.size}"
        )
    arr = arr_flat.reshape((expected_days, IMD_EXPECTED_NLAT, IMD_EXPECTED_NLON)).copy()
    lats = np.linspace(IMD_LAT_MIN, IMD_LAT_MAX, IMD_EXPECTED_NLAT, dtype=np.float64)
    lons = np.linspace(IMD_LON_MIN, IMD_LON_MAX, IMD_EXPECTED_NLON, dtype=np.float64)
    return _validate_imd_grid_and_qc(
        arr=arr,
        lats=lats,
        lons=lons,
        year=year,
        units="mm",
        raw_bytes=raw_bytes,
        source_format="binary_grd",
        attrs={"citation": "Pai et al. (2014), Mausam 65(1), 1-18"},
    )


def _validate_imd_grid_and_qc(
    *,
    arr: np.ndarray,
    lats: np.ndarray,
    lons: np.ndarray,
    year: int,
    units: str,
    raw_bytes: bytes,
    source_format: str,
    attrs: dict[str, str],
) -> dict[str, Any]:
    if arr.ndim != 3:
        raise ValueError(f"Expected 3D (time, lat, lon) array, got shape {arr.shape}")
    nt, nlat, nlon = arr.shape
    if nlat != IMD_EXPECTED_NLAT or nlon != IMD_EXPECTED_NLON:
        raise ValueError(f"Expected grid (129, 135), got ({nlat}, {nlon})")

    expected_days = 366 if calendar.isleap(year) else 365
    if nt != expected_days:
        raise ValueError(f"Leap-year day count mismatch for {year}: expected {expected_days}, got {nt}")

    if abs(float(lats[0]) - IMD_LAT_MIN) > 0.05 or abs(float(lats[-1]) - IMD_LAT_MAX) > 0.05:
        raise ValueError(f"Unexpected latitude bounds: {lats[0]}..{lats[-1]}")
    if abs(float(lons[0]) - IMD_LON_MIN) > 0.05 or abs(float(lons[-1]) - IMD_LON_MAX) > 0.05:
        raise ValueError(f"Unexpected longitude bounds: {lons[0]}..{lons[-1]}")
    if units.lower() not in ("mm", "mm/day", "millimeters", "kg m-2"):
        raise ValueError(f"Unexpected rainfall unit: {units}")

    # Quality control without ever replacing missing values with 0.0
    missing_mask = np.isnan(arr) | (arr <= IMD_MISSING_THRESHOLD) | (arr > 1e10)
    negative_mask = (~missing_mask) & (arr < 0.0)
    extreme_mask = (~missing_mask) & (arr > IMD_EXTREME_MM_DAY)

    qc_arr = arr.astype(np.float32, copy=True)
    qc_arr[missing_mask | negative_mask] = np.nan

    valid_vals = qc_arr[~np.isnan(qc_arr)]
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    dates = [(date(year, 1, 1) + timedelta(days=i)).isoformat() for i in range(nt)]

    return {
        "dataset_id": "imd-gridded-rainfall-0p25",
        "provider_id": "imd",
        "year": year,
        "source_format": source_format,
        "temporal_class": TemporalClass.OBSERVATION.value,
        "time_convention": "IST_0830_24H",
        "units": "mm",
        "sha256": sha256,
        "grid_lat_count": nlat,
        "grid_lon_count": nlon,
        "lat_min": float(lats[0]),
        "lat_max": float(lats[-1]),
        "lon_min": float(lons[0]),
        "lon_max": float(lons[-1]),
        "time_steps": nt,
        "missing_count": int(missing_mask.sum()),
        "negative_count": int(negative_mask.sum()),
        "extreme_count": int(extreme_mask.sum()),
        "mean_valid_mm": round(float(np.mean(valid_vals)), 3) if valid_vals.size else None,
        "max_valid_mm": round(float(np.max(valid_vals)), 3) if valid_vals.size else None,
        "qc_passed": int(negative_mask.sum()) == 0,
        "attrs": attrs,
        "dates": dates,
        "lats": lats,
        "lons": lons,
        "qc_data": qc_arr,
    }


def persist_imd_gridded_artifact(parsed: dict[str, Any], raw_bytes: bytes) -> dict[str, Any]:
    """Persist raw IMD gridded artifact to ObjectStore and summary metadata to Neon."""
    year = int(parsed["year"])
    store = get_runtime_object_store()
    ext = "grd" if parsed["source_format"] == "binary_grd" else "nc"
    obj_ref = store.put_bytes(
        f"observations/imd/rainfall_0p25/{year}.{ext}",
        raw_bytes,
        content_type="application/octet-stream",
    )
    obj_uri = getattr(obj_ref, "uri", str(obj_ref))
    artifact_id = f"imd-rf-0p25-{year}-{parsed['sha256'][:8]}"

    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        INSERT INTO observation_gridded_artifacts (
                            artifact_id, dataset_id, provider_id, year_label, object_uri,
                            sha256, grid_lon_count, grid_lat_count, lon_min, lon_max,
                            lat_min, lat_max, time_steps, missing_count, negative_count,
                            extreme_count, qc_passed, processing_version, metadata
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (artifact_id) DO UPDATE SET
                            qc_passed = EXCLUDED.qc_passed,
                            missing_count = EXCLUDED.missing_count
                        """,
                        (
                            artifact_id,
                            parsed["dataset_id"],
                            parsed["provider_id"],
                            str(year),
                            obj_uri,
                            parsed["sha256"],
                            parsed["grid_lon_count"],
                            parsed["grid_lat_count"],
                            parsed["lon_min"],
                            parsed["lon_max"],
                            parsed["lat_min"],
                            parsed["lat_max"],
                            parsed["time_steps"],
                            parsed["missing_count"],
                            parsed["negative_count"],
                            parsed["extreme_count"],
                            parsed["qc_passed"],
                            "phase7-imd-0p25-1.0",
                            json.dumps(
                                {
                                    "mean_valid_mm": parsed["mean_valid_mm"],
                                    "max_valid_mm": parsed["max_valid_mm"],
                                    "time_convention": parsed["time_convention"],
                                    "attrs": parsed["attrs"],
                                }
                            ),
                        ),
                    )
                raw.commit()
        except Exception:
            pass

    return {
        "artifact_id": artifact_id,
        "object_uri": obj_uri,
        "sha256": parsed["sha256"],
        "year": year,
        "time_steps": parsed["time_steps"],
        "missing_count": parsed["missing_count"],
        "negative_count": parsed["negative_count"],
        "extreme_count": parsed["extreme_count"],
        "qc_passed": parsed["qc_passed"],
    }
