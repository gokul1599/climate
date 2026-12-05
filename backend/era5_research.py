"""Stage 2.2A ERA5 & ERA5-Land Historical Climate Research Foundation.

Enforces:
- Strict TemporalClass.REANALYSIS classification (never labeled direct station observation or forecast).
- Distinct ERA5 (0.25 deg, hourly incremental tp) vs ERA5-Land (0.1 deg, cumulative-from-00UTC tp) semantics.
- WMO 1991-2020 standard normal vs 1961-1990 climate-change reference period separation.
- Honest ACCESS_REQUIRES_CREDENTIALS gating when ~/.cdsapirc / CDSAPI_KEY or cdsapi is absent.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend import db
from backend.contracts import TemporalClass
from backend.weather_store import get_runtime_object_store

TELANGANA_PILOT_BBOX: list[float] = [19.5, 77.0, 15.8, 81.0]  # [North, West, South, East]

ERA5_DATASETS: dict[str, dict[str, Any]] = {
    "reanalysis-era5-single-levels": {
        "provider_id": "copernicus-cds-era5",
        "dataset_id": "reanalysis-era5-single-levels",
        "title": "ERA5 hourly data on single levels from 1940 to present",
        "doi": "10.24381/cds.adbb2d47",
        "license_id": "CC-BY-4.0",
        "resolution": "0.25 deg",
        "temporal_resolution": "1h",
        "coverage_start": "1940-01-01",
        "latency_note": "~5 days behind real time; recent months may be ERA5T provisional before finalization.",
        "official_url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-single-levels",
        "variables": {
            "t2m": {"cds_name": "2m_temperature", "native_unit": "K", "unit": "degC", "stat_type": "instantaneous"},
            "td2m": {"cds_name": "2m_dewpoint_temperature", "native_unit": "K", "unit": "degC", "stat_type": "instantaneous"},
            "tp": {"cds_name": "total_precipitation", "native_unit": "m", "unit": "mm", "stat_type": "accumulated_1h"},
            "msl": {"cds_name": "mean_sea_level_pressure", "native_unit": "Pa", "unit": "hPa", "stat_type": "instantaneous"},
            "u10": {"cds_name": "10m_u_component_of_wind", "native_unit": "m/s", "unit": "m/s", "stat_type": "instantaneous"},
            "v10": {"cds_name": "10m_v_component_of_wind", "native_unit": "m/s", "unit": "m/s", "stat_type": "instantaneous"},
        },
    },
    "reanalysis-era5-land": {
        "provider_id": "copernicus-cds-era5-land",
        "dataset_id": "reanalysis-era5-land",
        "title": "ERA5-Land hourly data from 1950 to present",
        "doi": "10.24381/cds.e2161bac",
        "license_id": "CC-BY-4.0",
        "resolution": "0.1 deg (~9 km)",
        "temporal_resolution": "1h",
        "coverage_start": "1950-01-01",
        "latency_note": "~5 days ERA5T lag; land-surface replay forced by ERA5 atmospheric fields.",
        "official_url": "https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land",
        "arco_zarr_note": (
            "ARCO Zarr subset evaluated for long point time-series; bounded CDS NetCDF/GRIB2 chosen for "
            "Stage 2.2A full provenance, variable parity, and immutable Neon S3 archival."
        ),
        "variables": {
            "t2m": {"cds_name": "2m_temperature", "native_unit": "K", "unit": "degC", "stat_type": "instantaneous"},
            "tp": {"cds_name": "total_precipitation", "native_unit": "m", "unit": "mm", "stat_type": "cumulative_from_00utc"},
            "swvl1": {"cds_name": "volumetric_soil_water_layer_1", "native_unit": "m3/m3", "unit": "m3/m3", "stat_type": "instantaneous_0_7cm"},
            "swvl2": {"cds_name": "volumetric_soil_water_layer_2", "native_unit": "m3/m3", "unit": "m3/m3", "stat_type": "instantaneous_7_28cm"},
        },
    },
}


def inspect_cds_access() -> dict[str, Any]:
    """Inspect CDS credential & cdsapi client availability without ever reading/printing secret tokens."""
    cdsapirc = Path.home() / ".cdsapirc"
    has_rc = cdsapirc.is_file()
    has_env_key = bool((os.environ.get("CDSAPI_KEY") or "").strip())
    has_env_url = bool((os.environ.get("CDSAPI_URL") or "").strip())
    try:
        import cdsapi  # type: ignore[import-not-found]

        cdsapi_installed = True
        cdsapi_version = getattr(cdsapi, "__version__", "installed")
    except Exception:
        cdsapi_installed = False
        cdsapi_version = None

    authenticated = (has_rc or has_env_key) and cdsapi_installed
    missing: list[str] = []
    if not (has_rc or has_env_key):
        missing.append("Create ~/.cdsapirc (chmod 600) with url: https://cds.climate.copernicus.eu/api and key: <PERSONAL_ACCESS_TOKEN>")
    if not cdsapi_installed:
        missing.append("Install cdsapi>=0.7.7 in the runtime environment")
    missing.append("Accept dataset licence/terms on Copernicus CDS pages for reanalysis-era5-single-levels and reanalysis-era5-land")

    return {
        "status": "AUTHENTICATED_READY" if authenticated else "CREDENTIALS_MISSING",
        "cdsapirc_present": has_rc,
        "env_cdsapi_key_present": has_env_key,
        "env_cdsapi_url_present": has_env_url,
        "cdsapi_installed": cdsapi_installed,
        "cdsapi_version": cdsapi_version,
        "owner_actions_required": [] if authenticated else missing,
        "docs_url": "https://cds.climate.copernicus.eu/en/how-to-api",
    }


def build_cds_request_manifest(
    *,
    dataset_id: str,
    variables: list[str],
    year: str,
    month: str,
    days: list[str],
    times: list[str] | None = None,
    area_bbox: list[float] | None = None,
    data_format: str = "netcdf",
) -> dict[str, Any]:
    """Validate and build a reproducible CDS API request manifest for ERA5 or ERA5-Land."""
    if dataset_id not in ERA5_DATASETS:
        raise ValueError(f"Unsupported CDS dataset: {dataset_id!r}")
    ds = ERA5_DATASETS[dataset_id]
    cds_vars: list[str] = []
    for v in variables:
        if v not in ds["variables"]:
            raise ValueError(f"Variable {v!r} not in {dataset_id} catalog: {list(ds['variables'])}")
        cds_vars.append(ds["variables"][v]["cds_name"])

    bbox = area_bbox or TELANGANA_PILOT_BBOX
    if len(bbox) != 4 or bbox[0] < bbox[2] or bbox[3] < bbox[1]:
        raise ValueError(f"Invalid [N, W, S, E] bounding box: {bbox!r}")

    req_body: dict[str, Any] = {
        "variable": cds_vars,
        "year": [year],
        "month": [month],
        "day": days,
        "time": times or [f"{h:02d}:00" for h in range(24)],
        "area": bbox,
        "data_format": data_format,
        "download_format": "unarchived",
    }
    if dataset_id == "reanalysis-era5-single-levels":
        req_body["product_type"] = ["reanalysis"]

    manifest_hash = hashlib.sha256(json.dumps({"dataset": dataset_id, "request": req_body}, sort_keys=True).encode()).hexdigest()[:12]
    return {
        "dataset_id": dataset_id,
        "provider_id": ds["provider_id"],
        "doi": ds["doi"],
        "license_id": ds["license_id"],
        "resolution": ds["resolution"],
        "temporal_class": TemporalClass.REANALYSIS.value,
        "request": req_body,
        "manifest_hash": manifest_hash,
    }


def deaccumulate_era5_land_tp(hourly_cumulative_mm: list[float | None]) -> list[float | None]:
    """Convert ERA5-Land cumulative-from-00UTC precipitation into independent hourly increments.

    In ERA5-Land, step 01:00 UTC is accumulation [00:00, 01:00], step 02:00 UTC is [00:00, 02:00], etc.
    """
    out: list[float | None] = []
    prev: float | None = None
    for idx, val in enumerate(hourly_cumulative_mm):
        if val is None:
            out.append(None)
            prev = None
            continue
        cur = float(val)
        hour_of_day = idx % 24
        if hour_of_day == 0 or prev is None:
            inc = cur
        else:
            inc = cur - prev
        # Clamp tiny numerical noise around zero
        if -1e-4 <= inc < 0.0:
            inc = 0.0
        out.append(round(max(0.0, inc), 5))
        prev = cur
    return out


def validate_hourly_series_completeness(timestamps_utc: list[str], *, expected_hours: int) -> dict[str, Any]:
    """Validate hourly UTC completeness, detect duplicates, and track leap-year coverage."""
    seen: set[str] = set()
    duplicates = 0
    for ts in timestamps_utc:
        if ts in seen:
            duplicates += 1
        seen.add(ts)
    unique_count = len(seen)
    missing = max(0, expected_hours - unique_count)
    pct = round((unique_count / expected_hours) * 100.0, 2) if expected_hours > 0 else 0.0
    return {
        "expected_hours": expected_hours,
        "unique_hours": unique_count,
        "duplicate_timestamps": duplicates,
        "missing_hours": missing,
        "completeness_pct": pct,
        "complete": missing == 0 and duplicates == 0,
    }


def compute_climatological_normal(
    values: list[float],
    *,
    period_label: str = "1991-2020",
    variable: str = "t2m",
    unit: str = "degC",
    expected_samples: int = 30,
    min_completeness_pct: float = 80.0,
) -> dict[str, Any]:
    """Compute WMO climatological normal or reference-period statistics with completeness gating."""
    if period_label not in ("1991-2020", "1961-1990"):
        raise ValueError(f"Unsupported WMO reference period: {period_label!r}")
    n = len(values)
    completeness = round((n / expected_samples) * 100.0, 2) if expected_samples > 0 else 0.0
    if n == 0 or completeness < min_completeness_pct:
        return {
            "status": "INSUFFICIENT_DATA",
            "period_label": period_label,
            "period_role": "wmo_standard_normal" if period_label == "1991-2020" else "wmo_climate_change_reference",
            "variable": variable,
            "unit": unit,
            "sample_count": n,
            "expected_samples": expected_samples,
            "completeness_pct": completeness,
            "min_completeness_pct": min_completeness_pct,
            "mean": None,
            "std_dev": None,
            "p10": None,
            "p50": None,
            "p90": None,
        }

    s = sorted(float(v) for v in values)
    mean_v = sum(s) / n
    std_v = math.sqrt(sum((x - mean_v) ** 2 for x in s) / (n - 1)) if n >= 2 else 0.0

    def _q(q: float) -> float:
        pos = q * (n - 1)
        lo, hi = int(math.floor(pos)), int(math.ceil(pos))
        return s[lo] if lo == hi else s[lo] * (1.0 - (pos - lo)) + s[hi] * (pos - lo)

    return {
        "status": "VALID",
        "period_label": period_label,
        "period_role": "wmo_standard_normal" if period_label == "1991-2020" else "wmo_climate_change_reference",
        "variable": variable,
        "unit": unit,
        "sample_count": n,
        "expected_samples": expected_samples,
        "completeness_pct": completeness,
        "min_completeness_pct": min_completeness_pct,
        "mean": round(mean_v, 4),
        "std_dev": round(std_v, 4),
        "p10": round(_q(0.10), 4),
        "p50": round(_q(0.50), 4),
        "p90": round(_q(0.90), 4),
        "algorithm_version": "wmo-normal-v1",
    }


def compute_climate_anomaly(
    *,
    value: float | None,
    baseline_mean: float | None,
    variable: str,
    unit: str,
    period_label: str = "1991-2020",
) -> dict[str, Any]:
    """Compute absolute and (where valid) percentage anomaly without zero-division fabrication."""
    if value is None or baseline_mean is None:
        return {
            "status": "INSUFFICIENT_DATA",
            "variable": variable,
            "unit": unit,
            "period_label": period_label,
            "value": value,
            "baseline_mean": baseline_mean,
            "anomaly_abs": None,
            "anomaly_pct": None,
        }
    abs_anom = round(float(value) - float(baseline_mean), 4)
    pct_anom = None
    if variable == "tp" and abs(float(baseline_mean)) >= 1e-3:
        pct_anom = round((abs_anom / float(baseline_mean)) * 100.0, 2)
    return {
        "status": "VALID",
        "variable": variable,
        "unit": unit,
        "period_label": period_label,
        "value": round(float(value), 4),
        "baseline_mean": round(float(baseline_mean), 4),
        "anomaly_abs": abs_anom,
        "anomaly_pct": pct_anom,
    }


def validate_era5_netcdf(
    raw_bytes: bytes,
    *,
    dataset_id: str,
    expected_variables: list[str],
) -> dict[str, Any]:
    """Validate downloaded ERA5 / ERA5-Land NetCDF bytes for readability, variables, and time axis."""
    import xarray as xr

    if not raw_bytes:
        return {"valid": False, "status": "INVALID_NETCDF", "error": "Empty NetCDF payload"}
    ds_meta = ERA5_DATASETS.get(dataset_id, {})
    var_catalog = ds_meta.get("variables", {})
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as tf:
            tf.write(raw_bytes)
            tmp_path = tf.name
        try:
            ds = xr.open_dataset(tmp_path, decode_times=True)
        except Exception as exc:
            return {"valid": False, "status": "INVALID_NETCDF", "error": f"Unreadable NetCDF: {exc}"}

        with ds:
            data_vars = set(ds.data_vars)
            missing_vars: list[str] = []
            for v in expected_variables:
                cds_name = var_catalog.get(v, {}).get("cds_name")
                if v not in data_vars and (not cds_name or cds_name not in data_vars):
                    missing_vars.append(v)
            if missing_vars:
                return {
                    "valid": False,
                    "status": "MISSING_VARIABLE",
                    "missing_variables": missing_vars,
                    "available_variables": sorted(data_vars),
                    "error": f"Missing expected ERA5 variables: {missing_vars}",
                }
            time_name = next((t for t in ("valid_time", "time") if t in ds.coords or t in ds.dims), None)
            if not time_name:
                return {"valid": False, "status": "INVALID_TIME_AXIS", "error": "Missing time/valid_time coordinate"}
            time_vals = [str(t) for t in ds[time_name].values]
            if not time_vals:
                return {"valid": False, "status": "INVALID_TIME_AXIS", "error": "Empty time coordinate"}
            dups = len(time_vals) - len(set(time_vals))
            if dups > 0:
                return {"valid": False, "status": "DUPLICATE_TIMESTAMPS", "duplicate_timestamps": dups}
            if any(time_vals[i] < time_vals[i - 1] for i in range(1, len(time_vals))):
                return {"valid": False, "status": "NON_MONOTONIC_TIME", "error": "ERA5 time coordinate is not monotonically increasing."}
            lat_name = next((c for c in ("latitude", "lat") if c in ds.coords or c in ds.dims), None)
            lon_name = next((c for c in ("longitude", "lon") if c in ds.coords or c in ds.dims), None)
            if not lat_name or not lon_name:
                return {"valid": False, "status": "MISSING_SPATIAL_COORDS", "error": "Missing latitude/longitude coordinates"}
            return {
                "valid": True,
                "status": "VALID_NETCDF",
                "time_steps": len(time_vals),
                "variables_present": sorted(data_vars),
            }
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


def run_era5_pilot_ingest(
    *,
    dataset_id: str = "reanalysis-era5-single-levels",
    location_key: str = "hyderabad",
    variables: list[str] | None = None,
    year: str = "2020",
    month: str = "07",
    days: list[str] | None = None,
) -> dict[str, Any]:
    """Execute a bounded Telangana ERA5 / ERA5-Land pilot, gating honestly on CDS credentials."""
    req_vars = variables or (["t2m", "tp"] if dataset_id == "reanalysis-era5-single-levels" else ["t2m", "tp", "swvl1"])
    req_days = days or ["15", "16"]
    manifest = build_cds_request_manifest(
        dataset_id=dataset_id,
        variables=req_vars,
        year=year,
        month=month,
        days=req_days,
        area_bbox=TELANGANA_PILOT_BBOX,
    )
    access = inspect_cds_access()
    job_id = f"era5-pilot-{manifest['manifest_hash']}-{uuid.uuid4().hex[:6]}"

    if access["status"] != "AUTHENTICATED_READY":
        return {
            "job_id": job_id,
            "status": "ACCESS_REQUIRES_CREDENTIALS",
            "dataset_id": dataset_id,
            "location_key": location_key,
            "manifest": manifest,
            "cds_access": access,
        }

    import cdsapi  # type: ignore[import-not-found]

    store = get_runtime_object_store()
    ds_short = "era5" if dataset_id == "reanalysis-era5-single-levels" else "era5-land"
    obj_key = f"reanalysis/{ds_short}/{location_key}/{year}-{month}_{manifest['manifest_hash']}.nc"

    try:
        exists = store.exists(obj_key)
    except Exception as exc:
        msg = str(exc)
        if "SlowDown" in msg or "throttl" in msg.lower() or "blocked" in msg.lower():
            return {"job_id": job_id, "status": "STORAGE_RATE_LIMITED", "dataset_id": dataset_id, "error": msg}
        return {"job_id": job_id, "status": "STORAGE_UNAVAILABLE", "dataset_id": dataset_id, "error": msg}

    if exists:
        head_ref = store.head(obj_key)
        raw_bytes = store.get_bytes(obj_key)
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        if head_ref.byte_size != len(raw_bytes) or (head_ref.sha256 and head_ref.sha256 != sha256):
            return {"job_id": job_id, "status": "CORRUPT_ARCHIVE", "dataset_id": dataset_id, "error": "Byte size or SHA-256 mismatch on reuse"}
        validation = validate_era5_netcdf(raw_bytes, dataset_id=dataset_id, expected_variables=req_vars)
        if not validation.get("valid"):
            return {"job_id": job_id, "status": validation["status"], "dataset_id": dataset_id, "validation": validation}
        reused = True
    else:
        reused = False
        with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as tf:
            tmp_nc = tf.name
        try:
            client = cdsapi.Client(timeout=60, retry_max=3)
            client.retrieve(dataset_id, manifest["request"], tmp_nc)
            raw_bytes = Path(tmp_nc).read_bytes()
        except Exception as exc:
            if isinstance(exc, TimeoutError) or "timeout" in type(exc).__name__.lower() or "timed out" in str(exc).lower():
                return {"job_id": job_id, "status": "EXTERNAL_TIMEOUT", "dataset_id": dataset_id, "error": str(exc)}
            raise
        finally:
            try:
                os.unlink(tmp_nc)
            except OSError:
                pass
        validation = validate_era5_netcdf(raw_bytes, dataset_id=dataset_id, expected_variables=req_vars)
        if not validation.get("valid"):
            return {"job_id": job_id, "status": validation["status"], "dataset_id": dataset_id, "validation": validation}
        sha256 = hashlib.sha256(raw_bytes).hexdigest()
        try:
            ref = store.put_bytes(obj_key, raw_bytes, content_type="application/x-netcdf")
            head_ref = store.head(ref.key)
        except Exception as exc:
            msg = str(exc)
            if "SlowDown" in msg or "throttl" in msg.lower() or "blocked" in msg.lower():
                return {"job_id": job_id, "status": "STORAGE_RATE_LIMITED", "dataset_id": dataset_id, "error": msg}
            return {"job_id": job_id, "status": "STORAGE_UNAVAILABLE", "dataset_id": dataset_id, "error": msg}
        if head_ref.byte_size != len(raw_bytes):
            raise RuntimeError(f"Neon S3 head size mismatch for {ref.key}")

    return {
        "job_id": job_id,
        "status": "ARCHIVED_RAW_VERIFIED",
        "dataset_id": dataset_id,
        "location_key": location_key,
        "artifact_uri": head_ref.uri,
        "artifact_sha256": sha256,
        "byte_size": len(raw_bytes),
        "reused_archive": reused,
        "validation": validation,
        "manifest": manifest,
    }
