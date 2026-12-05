"""Stage 2.3 / S2-06 CMIP6 SSP Scenarios, ESGF Discovery & Multi-Model Climate Projection Engine.

Scientific rules enforced:
- CMIP6 future climate projections represent multi-decadal forced climate responses + internal
  variability, NEVER deterministic day-by-day weather forecasts.
- Never extrapolate from a single GCM; always report multi-model spread (P10, Median, Mean, P90)
  and separate scenario uncertainty from inter-model uncertainty.
- Preserve full CMIP6 provenance: institution_id, source_id, member_id, experiment_id,
  variable_id, table_id, grid_label, calendar, version, and source_url.
- Require an explicit resource/storage estimate before downloading large NetCDF archives.
"""
from __future__ import annotations

import hashlib
import inspect
import ipaddress
import math
import os
import re
import socket
import tempfile
from collections import defaultdict
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

import requests

ESGF_ENDPOINTS: tuple[str, ...] = (
    "https://esgf-node.llnl.gov/esg-search/search",
    "https://esgf-data.dkrz.de/esg-search/search",
)

CMIP6_SSP_CATALOG: dict[str, dict[str, Any]] = {
    "historical": {"label": "Historical (1850-2014)", "forcing": "Observed historical forcings"},
    "ssp126": {"label": "SSP1-2.6 (Low Emissions)", "forcing": "2.6 W/m^2 radiative forcing by 2100"},
    "ssp245": {"label": "SSP2-4.5 (Intermediate)", "forcing": "4.5 W/m^2 radiative forcing by 2100"},
    "ssp370": {"label": "SSP3-7.0 (High-Medium)", "forcing": "7.0 W/m^2 radiative forcing by 2100"},
    "ssp585": {"label": "SSP5-8.5 (High Emissions)", "forcing": "8.5 W/m^2 radiative forcing by 2100"},
}

CMIP6_VARIABLES: dict[str, dict[str, str]] = {
    "tas": {"long_name": "Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "tasmax": {"long_name": "Daily Maximum Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "tasmin": {"long_name": "Daily Minimum Near-Surface Air Temperature", "native_unit": "K", "canonical_unit": "degC"},
    "pr": {"long_name": "Precipitation Flux", "native_unit": "kg m-2 s-1", "canonical_unit": "mm/day"},
}

CALENDAR_DAYS_PER_YEAR: dict[str, float] = {
    "standard": 365.2425,
    "gregorian": 365.2425,
    "proleptic_gregorian": 365.2425,
    "noleap": 365.0,
    "365_day": 365.0,
    "360_day": 360.0,
}


def normalize_cmip6_value(value: float, unit: str, variable_id: str) -> tuple[float, str]:
    """Convert CMIP6 native SI units (K, kg m-2 s-1) to canonical MonsoonVerse units (degC, mm/day)."""
    u = unit.strip().lower()
    if variable_id in ("tas", "tasmax", "tasmin"):
        if u in ("k", "kelvin"):
            return round(float(value) - 273.15, 4), "degC"
        return round(float(value), 4), "degC"
    if variable_id == "pr":
        if u in ("kg m-2 s-1", "kg m**-2 s**-1", "kg/m2/s"):
            return round(float(value) * 86400.0, 4), "mm/day"
        return round(float(value), 4), "mm/day"
    return round(float(value), 4), unit


def normalize_cmip6_calendar_info(calendar: str) -> dict[str, Any]:
    """Return calendar normalization metadata for 360_day, noleap/365_day, and Gregorian calendars."""
    cal = (calendar or "proleptic_gregorian").strip().lower()
    days = CALENDAR_DAYS_PER_YEAR.get(cal, 365.2425)
    return {
        "source_calendar": cal,
        "days_per_year": days,
        "requires_annual_or_monthly_rebinning": cal in ("360_day", "noleap", "365_day"),
        "note": "Monthly/seasonal/annual aggregations align 360_day and noleap calendars without synthetic leap-day fabrication.",
    }


def discover_esgf_cmip6_datasets(
    *,
    experiments: list[str] | None = None,
    variables: list[str] | None = None,
    source_ids: list[str] | None = None,
    table_id: str = "Amon",
    limit: int = 12,
    timeout_s: float = 10.0,
) -> dict[str, Any]:
    """Query official ESGF Search API for real CMIP6 dataset metadata (zero credentials required)."""
    exps = experiments or ["historical", "ssp126", "ssp245", "ssp370", "ssp585"]
    vars_ = variables or ["tas", "pr"]
    params: dict[str, Any] = {
        "project": "CMIP6",
        "experiment_id": ",".join(exps),
        "variable_id": ",".join(vars_),
        "table_id": table_id,
        "latest": "true",
        "format": "application/solr+json",
        "limit": limit,
    }
    if source_ids:
        params["source_id"] = ",".join(source_ids)

    last_err: str | None = None
    for endpoint in ESGF_ENDPOINTS:
        try:
            resp = requests.get(endpoint, params=params, timeout=timeout_s)
            resp.raise_for_status()
            payload = resp.json()
            docs = payload.get("response", {}).get("docs", [])
            datasets: list[dict[str, Any]] = []
            for d in docs:
                datasets.append(
                    {
                        "id": d.get("id"),
                        "institution_id": (d.get("institution_id") or [None])[0] if isinstance(d.get("institution_id"), list) else d.get("institution_id"),
                        "source_id": (d.get("source_id") or [None])[0] if isinstance(d.get("source_id"), list) else d.get("source_id"),
                        "member_id": (d.get("member_id") or [None])[0] if isinstance(d.get("member_id"), list) else d.get("member_id"),
                        "experiment_id": (d.get("experiment_id") or [None])[0] if isinstance(d.get("experiment_id"), list) else d.get("experiment_id"),
                        "variable_id": (d.get("variable_id") or [None])[0] if isinstance(d.get("variable_id"), list) else d.get("variable_id"),
                        "table_id": (d.get("table_id") or [None])[0] if isinstance(d.get("table_id"), list) else d.get("table_id"),
                        "grid_label": (d.get("grid_label") or [None])[0] if isinstance(d.get("grid_label"), list) else d.get("grid_label"),
                        "version": d.get("version"),
                        "size_bytes": d.get("size"),
                        "esgf_node": d.get("data_node"),
                        "source_url": endpoint,
                    }
                )
            return {
                "status": "DISCOVERED" if datasets else "NO_MATCHES",
                "esgf_endpoint": endpoint,
                "num_found": payload.get("response", {}).get("numFound", len(datasets)),
                "datasets": datasets,
            }
        except Exception as exc:
            last_err = f"{endpoint}: {exc}"
            continue

    return {
        "status": "ESGF_UNREACHABLE",
        "error": last_err,
        "datasets": [],
        "note": "ESGF nodes were unreachable; use offline/local NetCDF subsets or retry when network access is available.",
    }


def plan_cmip6_acquisition(
    *,
    models: list[str] | None = None,
    experiments: list[str] | None = None,
    variables: list[str] | None = None,
    lat_bounds: tuple[float, float] = (6.0, 38.0),
    lon_bounds: tuple[float, float] = (68.0, 98.0),
    start_year: int = 1991,
    end_year: int = 2100,
    frequency: str = "Amon",
) -> dict[str, Any]:
    """Estimate storage and transfer budget for a regional India CMIP6 subset prior to download."""
    sel_models = models or ["MPI-ESM1-2-HR", "EC-Earth3", "GFDL-ESM4", "MRI-ESM2-0", "NorESM2-MM"]
    sel_exps = experiments or ["historical", "ssp126", "ssp245", "ssp370", "ssp585"]
    sel_vars = variables or ["tas", "tasmax", "pr"]
    years = max(1, end_year - start_year + 1)
    steps_per_year = 12 if frequency == "Amon" else 365
    # India regional subset (~32x30 deg at ~1 deg = ~960 grid points * 4 bytes float32)
    bytes_per_step_regional = 960 * 4
    est_regional_bytes_per_series = years * steps_per_year * bytes_per_step_regional
    n_series = len(sel_models) * len(sel_exps) * len(sel_vars)
    total_regional_mb = round((n_series * est_regional_bytes_per_series) / (1024 * 1024), 2)
    total_global_gb = round(total_regional_mb * 60.0 / 1024.0, 2)  # ~60x larger for global grids

    return {
        "status": "PLAN_READY",
        "models": sel_models,
        "experiments": sel_exps,
        "variables": sel_vars,
        "frequency": frequency,
        "india_bbox": {"lat": list(lat_bounds), "lon": list(lon_bounds)},
        "years": years,
        "series_count": n_series,
        "estimated_regional_subset_mb": total_regional_mb,
        "estimated_unsubsetted_global_gb": total_global_gb,
        "recommendation": "Use OPeNDAP/subsetted regional NetCDF extraction rather than downloading global archives.",
    }


def compute_cmip6_multimodel_projections(
    series_records: list[dict[str, Any]],
    *,
    variable_id: str = "tas",
    baseline_start: int = 1995,
    baseline_end: int = 2014,
    horizon_start: int = 2041,
    horizon_end: int = 2060,
    apply_delta_bias_adjustment: bool = False,
    observed_baseline_mean: float | None = None,
) -> dict[str, Any]:
    """Compute multi-model CMIP6 SSP anomalies, P10/Median/Mean/P90 spread, and optional delta adjustment.

    Each record in series_records requires: source_id, experiment_id, year, value, unit, optional calendar.
    """
    if not series_records:
        return {
            "status": "NO_INGESTED_CMIP6_NETCDF_DATA",
            "variable_id": variable_id,
            "baseline_period": f"{baseline_start}-{baseline_end}",
            "horizon_period": f"{horizon_start}-{horizon_end}",
            "scenarios": {},
            "note": "No CMIP6 NetCDF time series have been ingested yet.",
        }

    # Group by (source_id, experiment_id, year)
    grouped: dict[tuple[str, str], dict[int, list[float]]] = defaultdict(lambda: defaultdict(list))
    calendars: dict[str, str] = {}
    target_unit = CMIP6_VARIABLES.get(variable_id, {}).get("canonical_unit", "unknown")
    for r in series_records:
        if r.get("value") is None:
            continue
        sid = str(r["source_id"])
        exp = str(r["experiment_id"])
        yr = int(r["year"])
        val, u = normalize_cmip6_value(float(r["value"]), str(r.get("unit") or target_unit), variable_id)
        target_unit = u
        grouped[(sid, exp)][yr].append(val)
        if r.get("calendar"):
            calendars[sid] = str(r["calendar"])

    # Compute per-model historical baseline mean
    model_baselines: dict[str, float] = {}
    for (sid, exp), yr_map in grouped.items():
        if exp == "historical":
            bvals = [sum(vs) / len(vs) for yr, vs in yr_map.items() if baseline_start <= yr <= baseline_end and vs]
            if bvals:
                model_baselines[sid] = sum(bvals) / len(bvals)

    scenarios_out: dict[str, Any] = {}
    for exp in sorted({exp for _, exp in grouped.keys() if exp != "historical"}):
        model_anoms: dict[str, float] = {}
        model_abs: dict[str, float] = {}
        for (sid, e), yr_map in grouped.items():
            if e != exp or sid not in model_baselines:
                continue
            hvals = [sum(vs) / len(vs) for yr, vs in yr_map.items() if horizon_start <= yr <= horizon_end and vs]
            if hvals:
                h_mean = sum(hvals) / len(hvals)
                anom = h_mean - model_baselines[sid]
                model_anoms[sid] = round(anom, 4)
                if apply_delta_bias_adjustment and observed_baseline_mean is not None:
                    model_abs[sid] = round(observed_baseline_mean + anom, 4)
                else:
                    model_abs[sid] = round(h_mean, 4)

        vals = sorted(model_anoms.values())
        if not vals:
            continue
        m = len(vals)
        mean_a = sum(vals) / m
        med_a = vals[m // 2] if m % 2 == 1 else 0.5 * (vals[m // 2 - 1] + vals[m // 2])
        p10_a = vals[max(0, int(0.1 * (m - 1)))]
        p90_a = vals[min(m - 1, int(0.9 * (m - 1)))]
        scenarios_out[exp] = {
            "model_count": m,
            "models": sorted(model_anoms.keys()),
            "anomaly_mean": round(mean_a, 4),
            "anomaly_median": round(med_a, 4),
            "anomaly_p10": round(p10_a, 4),
            "anomaly_p90": round(p90_a, 4),
            "intermodel_spread_p90_minus_p10": round(p90_a - p10_a, 4),
            "per_model_anomaly": model_anoms,
            "per_model_projected_value": model_abs,
            "single_model_warning": m < 2,
        }

    return {
        "status": "COMPUTED" if scenarios_out else "INSUFFICIENT_HISTORICAL_OR_FUTURE_OVERLAP",
        "variable_id": variable_id,
        "unit": target_unit,
        "baseline_period": f"{baseline_start}-{baseline_end}",
        "horizon_period": f"{horizon_start}-{horizon_end}",
        "bias_adjustment_applied": apply_delta_bias_adjustment and observed_baseline_mean is not None,
        "bias_adjustment_caveat": "Delta-change adjustment preserves model-projected climate change signals relative to an observed baseline, but does not correct changes in daily variability or extreme tail shape.",
        "calendars": {sid: normalize_cmip6_calendar_info(cal) for sid, cal in calendars.items()},
        "scenarios": scenarios_out,
        "scientific_rule": "CMIP6 projections characterize multi-model forced climate responses and spread, never day-specific weather forecasts.",
    }


def _extract_time_calendar_and_years(time_coord: Any) -> tuple[list[int], str, bool, int]:
    """Extract integer years, calendar name, monotonicity, and duplicate count from an xarray time coordinate."""
    cal = str(time_coord.encoding.get("calendar") or time_coord.attrs.get("calendar") or "").strip().lower()
    vals = list(time_coord.values)
    seen: set[str] = set()
    dup_count = 0
    years: list[int] = []
    monotonic = True
    prev_key: str | None = None
    for v in vals:
        key = str(v)
        if key in seen:
            dup_count += 1
        seen.add(key)
        if prev_key is not None and key < prev_key:
            monotonic = False
        prev_key = key
        if hasattr(v, "year"):
            years.append(int(v.year))
            if not cal and hasattr(v, "calendar"):
                cal = str(getattr(v, "calendar") or "").strip().lower()
        else:
            # numpy.datetime64 or ISO string
            s = str(v)
            try:
                years.append(int(s[:4]))
            except ValueError:
                pass
    if not cal:
        cal = "proleptic_gregorian"
    return years, cal, monotonic, dup_count


def validate_cmip6_netcdf(
    source: str | Path | bytes,
    *,
    expected_variable: str,
    expected_calendar: str | None = None,
) -> dict[str, Any]:
    """Validate a CMIP6 NetCDF archive for readability, variable presence, coordinates, time axis, calendar, and units."""
    import numpy as np
    import xarray as xr

    tmp_path: str | None = None
    try:
        if isinstance(source, (bytes, bytearray)):
            raw_bytes = bytes(source)
            if not raw_bytes:
                return {"valid": False, "status": "INVALID_NETCDF", "error": "Empty NetCDF payload"}
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            with tempfile.NamedTemporaryFile(suffix=".nc", delete=False) as tf:
                tf.write(raw_bytes)
                tmp_path = tf.name
            nc_path = tmp_path
        else:
            p = Path(source)
            if not p.is_file():
                return {"valid": False, "status": "FILE_NOT_FOUND", "error": f"NetCDF file not found: {p}"}
            raw_bytes = p.read_bytes()
            if not raw_bytes:
                return {"valid": False, "status": "INVALID_NETCDF", "error": f"Empty NetCDF file: {p}"}
            sha256 = hashlib.sha256(raw_bytes).hexdigest()
            nc_path = str(p)

        try:
            ds = xr.open_dataset(nc_path, decode_times=True)
        except Exception as exc:
            try:
                with xr.open_dataset(nc_path, decode_times=False) as raw_ds:
                    if "time" in raw_ds.coords or "time" in raw_ds.dims:
                        raw_cal = str(raw_ds["time"].attrs.get("calendar") or "").strip().lower()
                        if raw_cal and raw_cal not in CALENDAR_DAYS_PER_YEAR:
                            return {
                                "valid": False,
                                "status": "UNSUPPORTED_CALENDAR",
                                "sha256": sha256,
                                "calendar": raw_cal,
                                "error": f"Unsupported CMIP6 calendar: {raw_cal!r}",
                            }
            except Exception:
                pass
            return {
                "valid": False,
                "status": "INVALID_NETCDF",
                "sha256": sha256,
                "error": f"Failed to open NetCDF dataset: {exc}",
            }

        with ds:
            if expected_variable not in ds.data_vars:
                return {
                    "valid": False,
                    "status": "MISSING_VARIABLE",
                    "sha256": sha256,
                    "expected_variable": expected_variable,
                    "available_variables": list(ds.data_vars),
                    "error": f"Variable {expected_variable!r} not found in NetCDF dataset.",
                }
            if "time" not in ds.coords and "time" not in ds.dims:
                return {
                    "valid": False,
                    "status": "INVALID_TIME_AXIS",
                    "sha256": sha256,
                    "error": "Missing 'time' coordinate/dimension in CMIP6 NetCDF.",
                }
            lat_name = next((c for c in ("lat", "latitude") if c in ds.coords or c in ds.dims), None)
            lon_name = next((c for c in ("lon", "longitude") if c in ds.coords or c in ds.dims), None)
            if not lat_name or not lon_name:
                return {
                    "valid": False,
                    "status": "MISSING_SPATIAL_COORDS",
                    "sha256": sha256,
                    "error": "Missing lat/lon spatial coordinates in CMIP6 NetCDF.",
                }

            years, cal, monotonic, dup_count = _extract_time_calendar_and_years(ds["time"])
            if not years:
                return {
                    "valid": False,
                    "status": "INVALID_TIME_AXIS",
                    "sha256": sha256,
                    "error": "Time coordinate contains no parseable timestamps.",
                }
            if dup_count > 0:
                return {
                    "valid": False,
                    "status": "DUPLICATE_TIMESTAMPS",
                    "sha256": sha256,
                    "duplicate_timestamps": dup_count,
                    "error": f"Detected {dup_count} duplicate timestamps in time coordinate.",
                }
            if not monotonic:
                return {
                    "valid": False,
                    "status": "NON_MONOTONIC_TIME",
                    "sha256": sha256,
                    "error": "Time coordinate is not monotonically increasing.",
                }
            if cal not in CALENDAR_DAYS_PER_YEAR:
                return {
                    "valid": False,
                    "status": "UNSUPPORTED_CALENDAR",
                    "sha256": sha256,
                    "calendar": cal,
                    "error": f"Unsupported CMIP6 calendar: {cal!r}",
                }
            if expected_calendar and cal != expected_calendar.strip().lower():
                return {
                    "valid": False,
                    "status": "CALENDAR_MISMATCH",
                    "sha256": sha256,
                    "expected_calendar": expected_calendar,
                    "calendar": cal,
                    "error": f"Expected calendar {expected_calendar!r}, got {cal!r}.",
                }

            da = ds[expected_variable]
            native_unit = str(da.attrs.get("units") or CMIP6_VARIABLES.get(expected_variable, {}).get("native_unit", "")).strip()
            arr = np.asarray(da.values, dtype=float)
            total_pts = int(arr.size)
            valid_pts = int(np.isfinite(arr).sum()) if total_pts > 0 else 0
            completeness_pct = round((valid_pts / total_pts) * 100.0, 2) if total_pts > 0 else 0.0
            if valid_pts == 0:
                return {
                    "valid": False,
                    "status": "ALL_VALUES_MISSING",
                    "sha256": sha256,
                    "error": f"All values for {expected_variable!r} are NaN/missing.",
                }

            # Compute spatial-mean per-timestep series for annual aggregation
            spatial_dims = [d for d in da.dims if d != "time"]
            ts_mean = da.mean(dim=spatial_dims, skipna=True) if spatial_dims else da
            annual_buckets: dict[int, list[float]] = defaultdict(list)
            canonical_unit = CMIP6_VARIABLES.get(expected_variable, {}).get("canonical_unit", native_unit)
            for yr, raw_val in zip(years, np.asarray(ts_mean.values, dtype=float).tolist()):
                if math.isnan(raw_val):
                    continue
                norm_val, canonical_unit = normalize_cmip6_value(raw_val, native_unit or canonical_unit, expected_variable)
                annual_buckets[yr].append(norm_val)

            annual_series = [
                {"year": yr, "value": round(sum(vs) / len(vs), 4), "unit": canonical_unit, "calendar": cal}
                for yr, vs in sorted(annual_buckets.items())
                if vs
            ]
            return {
                "valid": True,
                "status": "VALID_NETCDF",
                "sha256": sha256,
                "byte_size": len(raw_bytes),
                "variable_id": expected_variable,
                "native_unit": native_unit,
                "canonical_unit": canonical_unit,
                "calendar": cal,
                "calendar_info": normalize_cmip6_calendar_info(cal),
                "time_steps": len(years),
                "year_range": [min(years), max(years)],
                "completeness_pct": completeness_pct,
                "annual_series": annual_series,
            }
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass


_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9._-]+$")
MAX_CMIP6_ARCHIVE_BYTES = 512 * 1024 * 1024  # 512 MiB bounded pilot cap
_BLOCKED_HOSTNAMES = {"localhost", "localhost.localdomain", "metadata.google.internal"}
_BLOCKED_HOST_SUFFIXES = (".localhost", ".local", ".internal")


def _is_public_ip(ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return not (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _validate_public_download_url(url: str) -> tuple[bool, str | None]:
    """Validate that url uses http/https and does not target localhost, private, link-local, or metadata hosts."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in ("https", "http") or not parsed.netloc or not parsed.hostname:
        return False, f"Unsupported or malformed download URL: {url!r}"
    host = parsed.hostname.strip().lower().rstrip(".")
    if host in _BLOCKED_HOSTNAMES or any(host.endswith(sfx) for sfx in _BLOCKED_HOST_SUFFIXES):
        return False, f"Prohibited internal/metadata download host: {host!r}"
    try:
        ip_obj = ipaddress.ip_address(host)
        if not _is_public_ip(ip_obj):
            return False, f"Prohibited non-public IP destination: {host!r}"
        return True, None
    except ValueError:
        pass
    try:
        infos = socket.getaddrinfo(host, None)
        for info in infos:
            addr = info[4][0].split("%")[0]
            ip_obj = ipaddress.ip_address(addr)
            if not _is_public_ip(ip_obj):
                return False, f"Hostname {host!r} resolved to prohibited non-public IP {addr!r}"
    except socket.gaierror:
        # Allow DNS resolution to be handled by requests/mocked transport when offline
        pass
    return True, None


def _validate_safe_identifier(value: str, field_name: str) -> str:
    clean = (value or "").strip()
    if not clean or ".." in clean or not _SAFE_ID_RE.match(clean):
        raise ValueError(f"Unsafe or invalid CMIP6 {field_name}: {value!r}")
    return clean


def _requests_get_supports_allow_redirects() -> bool:
    try:
        sig = inspect.signature(requests.get)
    except (TypeError, ValueError):
        return False
    return "allow_redirects" in sig.parameters or any(
        p.kind == inspect.Parameter.VAR_KEYWORD for p in sig.parameters.values()
    )


def download_with_resume(
    url: str,
    dest_path: Path,
    *,
    timeout_s: float = 30.0,
    chunk_size: int = 65536,
    max_bytes: int = MAX_CMIP6_ARCHIVE_BYTES,
    max_redirects: int = 5,
) -> dict[str, Any]:
    """Download a file to dest_path using a .part staging file with safe HTTP Range resumption and SSRF/redirect checks."""
    ok, err = _validate_public_download_url(url)
    if not ok:
        status = "PROHIBITED_DESTINATION" if err and ("prohibited" in err.lower()) else "INVALID_URL"
        return {"status": status, "error": err}

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    part_path = Path(f"{dest_path}.part")
    existing_bytes = part_path.stat().st_size if part_path.is_file() else 0
    if existing_bytes > max_bytes:
        part_path.unlink(missing_ok=True)
        existing_bytes = 0

    current_url = url
    supports_no_redirect = _requests_get_supports_allow_redirects()
    try:
        for _ in range(max_redirects + 1):
            headers: dict[str, str] = {}
            if existing_bytes > 0:
                headers["Range"] = f"bytes={existing_bytes}-"
            kwargs: dict[str, Any] = {"headers": headers, "stream": True, "timeout": timeout_s}
            if supports_no_redirect:
                kwargs["allow_redirects"] = False
            resp = requests.get(current_url, **kwargs)
            try:
                # Revalidate any redirects recorded by transport
                for hop in getattr(resp, "history", []) or []:
                    hop_url = getattr(hop, "url", None)
                    if hop_url:
                        hop_ok, hop_err = _validate_public_download_url(hop_url)
                        if not hop_ok:
                            return {"status": "PROHIBITED_REDIRECT_DESTINATION", "error": hop_err}
                final_url = getattr(resp, "url", None)
                if isinstance(final_url, str) and final_url:
                    fin_ok, fin_err = _validate_public_download_url(final_url)
                    if not fin_ok:
                        return {"status": "PROHIBITED_REDIRECT_DESTINATION", "error": fin_err}

                if resp.status_code in (301, 302, 303, 307, 308):
                    loc = (getattr(resp, "headers", {}) or {}).get("Location")
                    if not loc:
                        return {"status": "DOWNLOAD_FAILED", "error": f"Redirect {resp.status_code} missing Location"}
                    next_url = urljoin(current_url, loc)
                    red_ok, red_err = _validate_public_download_url(next_url)
                    if not red_ok:
                        return {"status": "PROHIBITED_REDIRECT_DESTINATION", "error": red_err}
                    current_url = next_url
                    continue

                if resp.status_code == 416 and existing_bytes > 0:
                    part_path.unlink(missing_ok=True)
                    existing_bytes = 0
                    retry_kwargs: dict[str, Any] = {"stream": True, "timeout": timeout_s}
                    if supports_no_redirect:
                        retry_kwargs["allow_redirects"] = False
                    retry_resp = requests.get(current_url, **retry_kwargs)
                    try:
                        return _stream_to_dest(retry_resp, part_path, dest_path, existing_bytes=0, chunk_size=chunk_size, max_bytes=max_bytes)
                    finally:
                        if hasattr(retry_resp, "close"):
                            retry_resp.close()
                return _stream_to_dest(resp, part_path, dest_path, existing_bytes=existing_bytes, chunk_size=chunk_size, max_bytes=max_bytes)
            finally:
                if hasattr(resp, "close"):
                    resp.close()
        return {"status": "TOO_MANY_REDIRECTS", "error": f"Exceeded max_redirects={max_redirects}"}
    except requests.Timeout as exc:
        return {"status": "EXTERNAL_TIMEOUT", "error": str(exc), "partial_bytes": part_path.stat().st_size if part_path.is_file() else 0}
    except Exception as exc:
        return {"status": "DOWNLOAD_FAILED", "error": str(exc), "partial_bytes": part_path.stat().st_size if part_path.is_file() else 0}


def _stream_to_dest(
    resp: Any,
    part_path: Path,
    dest_path: Path,
    *,
    existing_bytes: int,
    chunk_size: int,
    max_bytes: int,
) -> dict[str, Any]:
    resp.raise_for_status()
    mode = "ab" if (existing_bytes > 0 and resp.status_code == 206) else "wb"
    resumed = mode == "ab"
    expected_len_hdr = getattr(resp, "headers", {}).get("Content-Length") if hasattr(resp, "headers") else None
    expected_delta = int(expected_len_hdr) if (expected_len_hdr is not None and str(expected_len_hdr).isdigit()) else None
    written_this_req = 0
    base_bytes = existing_bytes if resumed else 0
    if expected_delta is not None and (base_bytes + expected_delta) > max_bytes:
        return {"status": "DOWNLOAD_TOO_LARGE", "error": f"Content-Length exceeds max_bytes={max_bytes}"}

    with open(part_path, mode) as fh:
        for chunk in resp.iter_content(chunk_size=chunk_size):
            if chunk:
                written_this_req += len(chunk)
                if (base_bytes + written_this_req) > max_bytes:
                    raise ValueError(f"Download exceeded max_bytes={max_bytes}")
                fh.write(chunk)
    if expected_delta is not None and written_this_req != expected_delta:
        return {
            "status": "PARTIAL_DOWNLOAD_INCOMPLETE",
            "error": f"Received {written_this_req} bytes, expected {expected_delta} bytes.",
            "partial_bytes": part_path.stat().st_size if part_path.is_file() else 0,
        }
    os.replace(part_path, dest_path)
    return {
        "status": "DOWNLOADED",
        "resumed_from_bytes": existing_bytes if resumed else 0,
        "byte_size": dest_path.stat().st_size,
        "path": str(dest_path),
    }


def ingest_cmip6_netcdf_archive(
    *,
    source_id: str,
    experiment_id: str,
    variable_id: str,
    member_id: str = "r1i1p1f1",
    version: str = "v1",
    local_nc_path: str | Path | None = None,
    download_url: str | None = None,
    expected_calendar: str | None = None,
    object_store: Any | None = None,
    work_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Validate, archive (idempotently), and extract annual series from a real CMIP6 NetCDF archive."""
    from backend.weather_store import get_runtime_object_store

    if local_nc_path is None and not download_url:
        return {"status": "MISSING_SOURCE", "error": "Provide either local_nc_path or download_url."}

    try:
        s_id = _validate_safe_identifier(source_id, "source_id")
        e_id = _validate_safe_identifier(experiment_id, "experiment_id")
        v_id = _validate_safe_identifier(variable_id, "variable_id")
        m_id = _validate_safe_identifier(member_id, "member_id")
        ver = _validate_safe_identifier(version, "version")
    except ValueError as exc:
        return {"status": "INVALID_IDENTIFIER", "error": str(exc)}

    if local_nc_path is not None:
        nc_path = Path(local_nc_path)
    else:
        assert download_url is not None
        staging_dir = Path(work_dir) if work_dir else Path(tempfile.gettempdir()) / "monsoonverse_cmip6_staging"
        nc_path = staging_dir / f"{s_id}_{e_id}_{v_id}_{m_id}_{ver}.nc"
        if not nc_path.is_file():
            dl = download_with_resume(download_url, nc_path)
            if dl["status"] != "DOWNLOADED":
                return dl

    validation = validate_cmip6_netcdf(
        nc_path,
        expected_variable=v_id,
        expected_calendar=expected_calendar,
    )
    if not validation.get("valid"):
        return validation

    sha256 = validation["sha256"]
    obj_key = f"cmip6/{s_id}/{e_id}/{v_id}/{m_id}_{ver}_{sha256[:12]}.nc"
    store = object_store or get_runtime_object_store()

    try:
        if store.exists(obj_key):
            head_ref = store.head(obj_key)
            if head_ref.byte_size != validation["byte_size"] or (head_ref.sha256 and head_ref.sha256 != sha256):
                return {
                    "status": "CORRUPT_ARCHIVE",
                    "object_key": obj_key,
                    "expected_sha256": sha256,
                    "actual_sha256": head_ref.sha256,
                    "error": "Existing archived object failed size or SHA-256 checksum verification.",
                }
            reused = True
        else:
            reused = False
            ref = store.put_bytes(obj_key, nc_path.read_bytes(), content_type="application/x-netcdf")
            head_ref = store.head(ref.key)
            if head_ref.byte_size != validation["byte_size"] or (head_ref.sha256 and head_ref.sha256 != sha256):
                return {
                    "status": "CORRUPT_ARCHIVE",
                    "object_key": obj_key,
                    "expected_sha256": sha256,
                    "actual_sha256": head_ref.sha256,
                    "error": "Uploaded object failed size or SHA-256 checksum verification.",
                }
    except Exception as exc:
        msg = str(exc)
        if "SlowDown" in msg or "throttl" in msg.lower() or "blocked" in msg.lower():
            return {
                "status": "STORAGE_RATE_LIMITED",
                "validation": validation,
                "object_key": obj_key,
                "error": msg,
            }
        return {
            "status": "STORAGE_UNAVAILABLE",
            "validation": validation,
            "object_key": obj_key,
            "error": msg,
        }

    series_records = [
        {
            "source_id": s_id,
            "experiment_id": e_id,
            "member_id": m_id,
            "variable_id": v_id,
            "version": ver,
            "year": pt["year"],
            "value": pt["value"],
            "unit": pt["unit"],
            "calendar": pt["calendar"],
        }
        for pt in validation["annual_series"]
    ]
    return {
        "status": "INGESTED_VALIDATED",
        "source_id": s_id,
        "experiment_id": e_id,
        "variable_id": v_id,
        "member_id": m_id,
        "version": ver,
        "artifact_uri": head_ref.uri,
        "artifact_sha256": sha256,
        "byte_size": validation["byte_size"],
        "reused_archive": reused,
        "calendar": validation["calendar"],
        "year_range": validation["year_range"],
        "completeness_pct": validation["completeness_pct"],
        "series_records": series_records,
    }
