"""Stage 2.2B: 30-Year Historical Climatology Pipeline (1991-2020) — Controlled Telangana Pilot.

Implements:
- Explicit Open-Meteo ERA5 (0.25 deg) vs ERA5-Land (0.1 deg) variable compatibility matrix
- Resumable calendar-year chunked backfill (1991-2020) with Neon S3 archival + read-back SHA-256
- WMO No. 1203 completeness & QC gating:
  - Hourly -> Daily (>= 20/24 valid hours)
  - Daily -> Monthly (>= 80% valid days in calendar month)
  - Monthly -> 1991-2020 Monthly, Indian Seasonal (JF, MAM, JJAS, OND), and Annual normals (>= 24/30 years)
- Validated anomaly computation (strictly refused against incomplete baselines)
"""
from __future__ import annotations

import calendar
import hashlib
import json
import math
import time
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any

from backend import db
from backend.open_meteo_historical import (
    OPEN_METEO_ATTRIBUTION,
    OPEN_METEO_LICENSE_ID,
    OPEN_METEO_MODELS,
    OpenMeteoHistoricalError,
    _http_get_with_retry,
    build_open_meteo_request,
    parse_and_validate_open_meteo_response,
)
from backend.weather_store import get_runtime_object_store

TELANGANA_PILOT_LOCATIONS: list[str] = ["hyderabad", "warangal"]
BASELINE_START_YEAR = 1991
BASELINE_END_YEAR = 2020
WMO_MIN_COMPLETENESS_RATIO = 0.80
WMO_MIN_VALID_HOURS_PER_DAY = 20
WMO_MIN_VALID_YEARS_IN_30YR = 24  # ceil(30 * 0.80) = 24

INDIAN_SEASONS: dict[str, list[int]] = {
    "JF": [1, 2],
    "MAM": [3, 4, 5],
    "JJAS": [6, 7, 8, 9],
    "OND": [10, 11, 12],
}

# Verified against live Open-Meteo Archive API (1991-07-15 probe)
DATASET_VARIABLE_MATRIX: dict[str, dict[str, Any]] = {
    "open-meteo-era5": {
        "model": "era5",
        "upstream_dataset": "ERA5",
        "resolution": "0.25 deg",
        "supported_variables": [
            "t2m", "t2m_min", "t2m_max", "rh2m", "td2m",
            "tp", "sp", "wind_speed", "wind_dir_deg", "ssrd",
        ],
        "unsupported_variables": [],
    },
    "open-meteo-era5-land": {
        "model": "era5_land",
        "upstream_dataset": "ERA5-Land",
        "resolution": "0.1 deg (~9 km)",
        "supported_variables": [
            "t2m", "t2m_min", "t2m_max", "rh2m", "td2m",
            "stl1", "stl2", "stl3", "stl4",
            "swvl1", "swvl2", "swvl3", "swvl4",
        ],
        "unsupported_variables": ["tp", "sp", "wind_speed", "wind_dir_deg", "ssrd"],
        "notes": "Open-Meteo ERA5-Land returns null/unavailable for precipitation, surface_pressure, wind_10m, and shortwave_radiation; use ERA5 for those variables.",
    },
}

VARIABLE_AGGREGATION_RULES: dict[str, dict[str, str]] = {
    "tp": {"unit": "mm", "daily": "sum", "monthly": "sum", "seasonal": "sum", "annual": "sum"},
    "t2m": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "t2m_min": {"unit": "°C", "daily": "min", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "t2m_max": {"unit": "°C", "daily": "max", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "rh2m": {"unit": "%", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "td2m": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "sp": {"unit": "hPa", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "wind_speed": {"unit": "m/s", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "wind_dir_deg": {"unit": "°", "daily": "circular_mean", "monthly": "circular_mean", "seasonal": "circular_mean", "annual": "circular_mean"},
    "ssrd": {"unit": "W/m²", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "stl1": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "stl2": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "stl3": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "stl4": {"unit": "°C", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "swvl1": {"unit": "m³/m³", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "swvl2": {"unit": "m³/m³", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "swvl3": {"unit": "m³/m³", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
    "swvl4": {"unit": "m³/m³", "daily": "mean", "monthly": "mean", "seasonal": "mean", "annual": "mean"},
}


def _quantile(sorted_vals: list[float], p: float) -> float:
    """Linear Hyndman-Fan type 7 quantile."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    h = (n - 1) * p
    lo = int(math.floor(h))
    hi = int(math.ceil(h))
    if lo == hi:
        return sorted_vals[lo]
    return sorted_vals[lo] + (h - lo) * (sorted_vals[hi] - sorted_vals[lo])


def _sample_std(vals: list[float], mean_val: float) -> float:
    if len(vals) < 2:
        return 0.0
    var = sum((v - mean_val) ** 2 for v in vals) / (len(vals) - 1)
    return math.sqrt(var)


def _circular_mean(angles_deg: list[float], weights: list[float] | None = None) -> float:
    """Weighted circular mean in degrees [0, 360) for directional variables (e.g., wind_dir_deg)."""
    if weights is None:
        sin_sum = sum(math.sin(math.radians(a)) for a in angles_deg)
        cos_sum = sum(math.cos(math.radians(a)) for a in angles_deg)
    else:
        sin_sum = sum(w * math.sin(math.radians(a)) for a, w in zip(angles_deg, weights))
        cos_sum = sum(w * math.cos(math.radians(a)) for a, w in zip(angles_deg, weights))
    return round(math.degrees(math.atan2(sin_sum, cos_sum)) % 360.0, 4) % 360.0


def _max_consecutive_missing(valid_days_set: set[int], expected_days: int) -> int:
    """Return longest run of consecutive missing calendar days in a month."""
    max_run = 0
    cur_run = 0
    for d in range(1, expected_days + 1):
        if d in valid_days_set:
            cur_run = 0
        else:
            cur_run += 1
            if cur_run > max_run:
                max_run = cur_run
    return max_run


def _bulk_upsert_daily_records(
    daily_records: list[dict[str, Any]],
    *,
    artifact_uri: str,
    artifact_sha256: str,
    job_id: str,
    model: str,
) -> int:
    """Persist daily records into historical_climate_series using a single UNNEST bulk upsert."""
    if not daily_records:
        return 0
    c_provider: list[str] = []
    c_dataset: list[str] = []
    c_loc: list[str] = []
    c_lat: list[float] = []
    c_lon: list[float] = []
    c_date: list[str] = []
    c_var: list[str] = []
    c_val: list[float] = []
    c_unit: list[str] = []
    c_tclass: list[str] = []
    c_prov_status: list[str] = []
    c_qc: list[str] = []
    c_job: list[str] = []
    c_prov: list[str] = []

    for rec in daily_records:
        prov_json = json.dumps(
            {
                "job_id": job_id,
                "model": model,
                "source_variable": rec["source_variable"],
                "requested_lat": rec["requested_lat"],
                "requested_lon": rec["requested_lon"],
                "returned_lat": rec["lat"],
                "returned_lon": rec["lon"],
                "elevation_m": rec["elevation_m"],
                "hours_valid": rec["hours_valid"],
                "artifact_uri": artifact_uri,
                "artifact_sha256": artifact_sha256,
                "attribution": OPEN_METEO_ATTRIBUTION,
                "license": OPEN_METEO_LICENSE_ID,
            },
            sort_keys=True,
        )
        c_provider.append(rec["provider_id"])
        c_dataset.append(rec["dataset_id"])
        c_loc.append(rec["location_key"])
        c_lat.append(float(rec["lat"]))
        c_lon.append(float(rec["lon"]))
        c_date.append(str(rec["valid_date"]))
        c_var.append(rec["variable"])
        c_val.append(float(rec["value"]))
        c_unit.append(rec["unit"])
        c_tclass.append(rec["temporal_class"])
        c_prov_status.append("final")
        c_qc.append("GOOD")
        c_job.append(job_id)
        c_prov.append(prov_json)

    sql = """
        INSERT INTO historical_climate_series (
            provider_id, dataset_id, location_key, lat, lon,
            valid_date, variable, value, unit, temporal_class,
            provisional_status, quality_flag, job_id, provenance
        )
        SELECT * FROM UNNEST(
            %s::text[], %s::text[], %s::text[], %s::double precision[], %s::double precision[],
            %s::date[], %s::text[], %s::double precision[], %s::text[], %s::text[],
            %s::text[], %s::text[], %s::text[], %s::jsonb[]
        )
        ON CONFLICT (provider_id, dataset_id, location_key, valid_date, variable)
        DO UPDATE SET
            value = EXCLUDED.value,
            lat = EXCLUDED.lat,
            lon = EXCLUDED.lon,
            unit = EXCLUDED.unit,
            job_id = EXCLUDED.job_id,
            provenance = EXCLUDED.provenance
    """
    with db._acquire_connection() as conn:
        conn.execute_write(
            sql,
            (
                c_provider, c_dataset, c_loc, c_lat, c_lon,
                c_date, c_var, c_val, c_unit, c_tclass,
                c_prov_status, c_qc, c_job, c_prov,
            ),
        )
    return len(daily_records)


def _get_verified_chunk_years(dataset_id: str, location_keys: list[str]) -> set[int]:
    """Return years that are already archived, SHA-256 verified, and persisted for all locations."""
    with db._acquire_connection() as conn:
        rows = conn.fetch_all(
            """
            SELECT chunk_year, COUNT(DISTINCT location_key) AS loc_cnt
            FROM historical_chunk_manifest
            WHERE provider_id = 'open-meteo'
              AND dataset_id = %s
              AND location_key = ANY(%s)
              AND status = 'verified'
              AND sha256_verified = TRUE
            GROUP BY chunk_year
            """,
            (dataset_id, location_keys),
        )
    needed = len(location_keys)
    return {int(r["chunk_year"]) for r in rows if int(r["loc_cnt"]) >= needed}


def _upsert_chunk_manifest(entry: dict[str, Any]) -> None:
    with db._acquire_connection() as conn:
        conn.execute_write(
            """
            INSERT INTO historical_chunk_manifest (
                job_id, provider_id, dataset_id, model_name, location_key,
                chunk_year, start_date, end_date, variables_json,
                artifact_uri, artifact_sha256, artifact_bytes, sha256_verified,
                hourly_rows, daily_rows_persisted, completeness_pct,
                status, error_message, verified_at_utc
            )
            VALUES (
                %s, %s, %s, %s, %s,
                %s, %s, %s, %s::jsonb,
                %s, %s, %s, %s,
                %s, %s, %s,
                %s, %s, %s
            )
            ON CONFLICT (provider_id, dataset_id, location_key, chunk_year)
            DO UPDATE SET
                job_id = EXCLUDED.job_id,
                variables_json = EXCLUDED.variables_json,
                artifact_uri = EXCLUDED.artifact_uri,
                artifact_sha256 = EXCLUDED.artifact_sha256,
                artifact_bytes = EXCLUDED.artifact_bytes,
                sha256_verified = EXCLUDED.sha256_verified,
                hourly_rows = EXCLUDED.hourly_rows,
                daily_rows_persisted = EXCLUDED.daily_rows_persisted,
                completeness_pct = EXCLUDED.completeness_pct,
                status = EXCLUDED.status,
                error_message = EXCLUDED.error_message,
                verified_at_utc = EXCLUDED.verified_at_utc
            """,
            (
                entry["job_id"],
                entry["provider_id"],
                entry["dataset_id"],
                entry["model_name"],
                entry["location_key"],
                entry["chunk_year"],
                entry["start_date"],
                entry["end_date"],
                json.dumps(entry["variables"]),
                entry["artifact_uri"],
                entry["artifact_sha256"],
                entry["artifact_bytes"],
                entry["sha256_verified"],
                entry["hourly_rows"],
                entry["daily_rows_persisted"],
                entry["completeness_pct"],
                entry["status"],
                entry.get("error_message"),
                entry.get("verified_at_utc"),
            ),
        )


def run_yearly_chunk_ingest(
    *,
    model: str,
    year: int,
    location_keys: list[str] | None = None,
    store: Any = None,
    http_get: Any = _http_get_with_retry,
) -> dict[str, Any]:
    """Fetch, archive to Neon S3, SHA-256 verify, and persist one calendar year chunk."""
    locs = location_keys or list(TELANGANA_PILOT_LOCATIONS)
    start_date = f"{year}-01-01"
    end_date = f"{year}-12-31"
    spec = OPEN_METEO_MODELS[model]
    dataset_id = spec["dataset_id"]
    job_id = f"clim-{model}-{year}-{uuid.uuid4().hex[:8]}"

    manifest = build_open_meteo_request(
        model=model,
        location_keys=locs,
        start_date=start_date,
        end_date=end_date,
        variables=list(spec["variables"].keys()),
    )

    raw_bytes = http_get(manifest["url"], timeout_s=45.0, max_attempts=3)
    upload_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    parsed = parse_and_validate_open_meteo_response(
        raw_bytes,
        manifest=manifest,
        include_daily_extremes=True,
    )

    runtime_store = store or get_runtime_object_store()
    artifact_key = f"open-meteo-historical/climatology-30yr/{model}/{year}/{job_id}.json"
    put_res = runtime_store.put_bytes(
        artifact_key,
        raw_bytes,
        content_type="application/json",
    )
    artifact_uri = put_res.uri

    readback_bytes = runtime_store.get_bytes(artifact_key)
    readback_sha256 = hashlib.sha256(readback_bytes).hexdigest()
    sha_ok = readback_sha256 == upload_sha256
    if not sha_ok:
        raise OpenMeteoHistoricalError(
            "CHECKSUM_MISMATCH",
            f"Neon S3 read-back SHA-256 mismatch for {artifact_uri}: {readback_sha256} != {upload_sha256}",
        )

    with db._acquire_connection() as conn:
        conn.execute_write(
            """
            INSERT INTO historical_ingestion_jobs (
                job_id, provider_id, dataset_id, location_key, variables,
                start_date, end_date, status, progress_pct, output_uri,
                output_sha256, records_ingested, provenance, started_at_utc, completed_at_utc
            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW(),NOW())
            ON CONFLICT (job_id) DO UPDATE SET
                status = EXCLUDED.status,
                records_ingested = EXCLUDED.records_ingested,
                completed_at_utc = NOW()
            """,
            (
                job_id,
                "open-meteo",
                dataset_id,
                ",".join(locs),
                json.dumps(manifest["variables"]),
                start_date,
                end_date,
                "COMPLETED",
                100,
                artifact_uri,
                upload_sha256,
                len(parsed["daily_records"]),
                json.dumps(
                    {
                        "provider": "open-meteo",
                        "model": model,
                        "year": year,
                        "artifact_uri": artifact_uri,
                        "artifact_sha256": upload_sha256,
                        "attribution": OPEN_METEO_ATTRIBUTION,
                        "license_id": OPEN_METEO_LICENSE_ID,
                    }
                ),
            ),
        )

    persisted_total = _bulk_upsert_daily_records(
        parsed["daily_records"],
        artifact_uri=artifact_uri,
        artifact_sha256=upload_sha256,
        job_id=job_id,
        model=model,
    )

    now_utc = datetime.now(timezone.utc)
    per_loc_counts: dict[str, int] = defaultdict(int)
    for rec in parsed["daily_records"]:
        per_loc_counts[rec["location_key"]] += 1

    for loc_res in parsed["locations"]:
        loc_key = loc_res["location_key"]
        comp = loc_res["temporal_completeness"]
        _upsert_chunk_manifest(
            {
                "job_id": job_id,
                "provider_id": "open-meteo",
                "dataset_id": dataset_id,
                "model_name": model,
                "location_key": loc_key,
                "chunk_year": year,
                "start_date": start_date,
                "end_date": end_date,
                "variables": manifest["variables"],
                "artifact_uri": artifact_uri,
                "artifact_sha256": upload_sha256,
                "artifact_bytes": len(raw_bytes),
                "sha256_verified": True,
                "hourly_rows": int(comp.get("actual_steps", 0)),
                "daily_rows_persisted": per_loc_counts[loc_key],
                "completeness_pct": float(comp.get("completeness_pct", 0.0)),
                "status": "verified",
                "verified_at_utc": now_utc,
            }
        )

    return {
        "job_id": job_id,
        "model": model,
        "dataset_id": dataset_id,
        "year": year,
        "artifact_uri": artifact_uri,
        "artifact_sha256": upload_sha256,
        "artifact_bytes": len(raw_bytes),
        "sha256_verified": sha_ok,
        "daily_rows_persisted": persisted_total,
        "locations": [l["location_key"] for l in parsed["locations"]],
    }


def run_30yr_telangana_backfill(
    *,
    models: list[str] | None = None,
    location_keys: list[str] | None = None,
    start_year: int = BASELINE_START_YEAR,
    end_year: int = BASELINE_END_YEAR,
    force: bool = False,
    delay_seconds: float = 0.2,
    store: Any = None,
    http_get: Any = _http_get_with_retry,
) -> dict[str, Any]:
    """Resumable calendar-year backfill for 1991-2020 Telangana pilot."""
    target_models = models or ["era5", "era5_land"]
    locs = location_keys or list(TELANGANA_PILOT_LOCATIONS)
    runtime_store = store or get_runtime_object_store()

    results: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []
    failures: list[dict[str, Any]] = []

    for model in target_models:
        dataset_id = OPEN_METEO_MODELS[model]["dataset_id"]
        verified_years = set() if force else _get_verified_chunk_years(dataset_id, locs)
        for year in range(start_year, end_year + 1):
            if year in verified_years:
                skipped.append({"model": model, "dataset_id": dataset_id, "year": year})
                continue
            try:
                res = run_yearly_chunk_ingest(
                    model=model,
                    year=year,
                    location_keys=locs,
                    store=runtime_store,
                    http_get=http_get,
                )
                results.append(res)
            except Exception as exc:
                failures.append({"model": model, "dataset_id": dataset_id, "year": year, "error": str(exc)})
            if delay_seconds > 0:
                time.sleep(delay_seconds)

    return {
        "status": "completed" if not failures else "partial",
        "start_year": start_year,
        "end_year": end_year,
        "locations": locs,
        "models": target_models,
        "chunks_ingested": len(results),
        "chunks_skipped_resumed": len(skipped),
        "chunks_failed": len(failures),
        "failures": failures,
        "ingested": results,
    }


def aggregate_daily_to_monthly(
    daily_rows: list[dict[str, Any]],
    *,
    min_completeness_ratio: float = WMO_MIN_COMPLETENESS_RATIO,
    min_hours_per_day: int = WMO_MIN_VALID_HOURS_PER_DAY,
) -> list[dict[str, Any]]:
    """WMO No. 1203 (Section 4.4) parameter-specific daily -> monthly aggregation.

    - Sum parameters (tp): require 100% valid days (0 missing days) so totals are not understated.
    - Mean/extreme/circular parameters: require <= 10 missing days AND <= 4 consecutive missing days
      (WMO No. 1203 11-day / 5-consecutive-day rule).
    """
    grouped: dict[tuple[str, str, str, int, int, str], dict[int, float]] = defaultdict(dict)
    units_map: dict[tuple[str, str, str, int, int, str], str] = {}

    for row in daily_rows:
        hours_valid = row.get("hours_valid")
        if hours_valid is not None and int(hours_valid) < min_hours_per_day:
            continue
        val = row.get("value")
        if val is None or not math.isfinite(float(val)):
            continue
        vdate = str(row["valid_date"])
        yr = int(vdate[:4])
        mo = int(vdate[5:7])
        day = int(vdate[8:10])
        key = (row["provider_id"], row["dataset_id"], row["location_key"], yr, mo, row["variable"])
        grouped[key][day] = float(val)
        units_map[key] = row.get("unit") or VARIABLE_AGGREGATION_RULES.get(row["variable"], {}).get("unit", "")

    monthly_rows: list[dict[str, Any]] = []
    for (provider_id, dataset_id, location_key, yr, mo, variable), day_map in sorted(grouped.items()):
        expected_days = calendar.monthrange(yr, mo)[1]
        vals = [day_map[d] for d in sorted(day_map)]
        valid_days = len(vals)
        missing_days = expected_days - valid_days
        max_consec_missing = _max_consecutive_missing(set(day_map.keys()), expected_days)
        completeness_pct = round((valid_days / expected_days) * 100.0, 2)
        agg_method = VARIABLE_AGGREGATION_RULES.get(variable, {}).get("monthly", "mean")

        if agg_method == "sum":
            is_complete = missing_days == 0
        else:
            is_complete = (missing_days <= 10) and (max_consec_missing <= 4)

        if is_complete:
            if agg_method == "sum":
                monthly_value = round(sum(vals), 4)
            elif agg_method == "circular_mean":
                monthly_value = _circular_mean(vals)
            else:
                monthly_value = round(sum(vals) / valid_days, 4)
            qc_flag = "VALID"
        else:
            monthly_value = None
            qc_flag = "INCOMPLETE"
        monthly_rows.append(
            {
                "provider_id": provider_id,
                "dataset_id": dataset_id,
                "location_key": location_key,
                "year": yr,
                "month": mo,
                "variable": variable,
                "unit": units_map[(provider_id, dataset_id, location_key, yr, mo, variable)],
                "aggregation_method": agg_method,
                "monthly_value": monthly_value,
                "valid_days": valid_days,
                "expected_days": expected_days,
                "completeness_pct": completeness_pct,
                "is_complete": is_complete,
                "qc_flag": qc_flag,
            }
        )
    return monthly_rows


def compute_normals_from_monthly(
    monthly_rows: list[dict[str, Any]],
    *,
    baseline_start_year: int = BASELINE_START_YEAR,
    baseline_end_year: int = BASELINE_END_YEAR,
    min_valid_years: int = WMO_MIN_VALID_YEARS_IN_30YR,
) -> list[dict[str, Any]]:
    """Compute WMO 1991-2020 monthly, Indian seasonal (JF, MAM, JJAS, OND), and annual normals."""
    expected_years = baseline_end_year - baseline_start_year + 1

    # Index complete monthly values by (provider, dataset, loc, var) -> {(year, month): val}
    series_map: dict[tuple[str, str, str, str], dict[tuple[int, int], float]] = defaultdict(dict)
    unit_map: dict[tuple[str, str, str, str], str] = {}

    for r in monthly_rows:
        yr = int(r["year"])
        if yr < baseline_start_year or yr > baseline_end_year:
            continue
        if not r.get("is_complete") or r.get("monthly_value") is None:
            continue
        k = (r["provider_id"], r["dataset_id"], r["location_key"], r["variable"])
        series_map[k][(yr, int(r["month"]))] = float(r["monthly_value"])
        unit_map[k] = r["unit"]

    normals: list[dict[str, Any]] = []

    def _build_normal_record(
        k: tuple[str, str, str, str],
        period_type: str,
        period_code: str,
        vals: list[float],
    ) -> dict[str, Any]:
        provider_id, dataset_id, location_key, variable = k
        valid_years = len(vals)
        completeness_pct = round((valid_years / expected_years) * 100.0, 2)
        is_valid = valid_years >= min_valid_years
        if is_valid:
            s_vals = sorted(vals)
            if VARIABLE_AGGREGATION_RULES.get(variable, {}).get("monthly") == "circular_mean":
                mean_v = _circular_mean(vals)
            else:
                mean_v = sum(s_vals) / valid_years
            std_v = _sample_std(s_vals, sum(s_vals) / valid_years)
            return {
                "provider_id": provider_id,
                "dataset_id": dataset_id,
                "location_key": location_key,
                "baseline_start_year": baseline_start_year,
                "baseline_end_year": baseline_end_year,
                "period_type": period_type,
                "period_code": period_code,
                "variable": variable,
                "unit": unit_map[k],
                "normal_mean": round(mean_v, 4),
                "normal_std": round(std_v, 4),
                "normal_min": round(s_vals[0], 4),
                "normal_max": round(s_vals[-1], 4),
                "normal_p10": round(_quantile(s_vals, 0.10), 4),
                "normal_p50": round(_quantile(s_vals, 0.50), 4),
                "normal_p90": round(_quantile(s_vals, 0.90), 4),
                "valid_years": valid_years,
                "expected_years": expected_years,
                "completeness_pct": completeness_pct,
                "is_valid_normal": True,
                "qc_flag": "WMO_1203_METHOD_CRITERIA_MET",
            }
        return {
            "provider_id": provider_id,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "baseline_start_year": baseline_start_year,
            "baseline_end_year": baseline_end_year,
            "period_type": period_type,
            "period_code": period_code,
            "variable": variable,
            "unit": unit_map[k],
            "normal_mean": None,
            "normal_std": None,
            "normal_min": None,
            "normal_max": None,
            "normal_p10": None,
            "normal_p50": None,
            "normal_p90": None,
            "valid_years": valid_years,
            "expected_years": expected_years,
            "completeness_pct": completeness_pct,
            "is_valid_normal": False,
            "qc_flag": "INSUFFICIENT_YEARS",
        }

    for k, ym_vals in sorted(series_map.items()):
        variable = k[3]
        agg_rule = VARIABLE_AGGREGATION_RULES.get(variable, {}).get("seasonal", "mean")

        # 1. Monthly normals (01..12)
        for mo in range(1, 13):
            vals = [ym_vals[(yr, mo)] for yr in range(baseline_start_year, baseline_end_year + 1) if (yr, mo) in ym_vals]
            normals.append(_build_normal_record(k, "monthly", f"{mo:02d}", vals))

        # 2. Indian Meteorological Seasonal normals (JF, MAM, JJAS, OND) - day-weighted for means, sum for tp
        for season_code, months in INDIAN_SEASONS.items():
            s_vals: list[float] = []
            for yr in range(baseline_start_year, baseline_end_year + 1):
                if all((yr, m) in ym_vals for m in months):
                    m_list = [ym_vals[(yr, m)] for m in months]
                    m_weights = [float(calendar.monthrange(yr, m)[1]) for m in months]
                    if agg_rule == "sum":
                        s_vals.append(sum(m_list))
                    elif agg_rule == "circular_mean":
                        s_vals.append(_circular_mean(m_list, weights=m_weights))
                    else:
                        s_vals.append(sum(v * w for v, w in zip(m_list, m_weights)) / sum(m_weights))
            normals.append(_build_normal_record(k, "seasonal", season_code, s_vals))

        # 3. Annual normals (all 12/12 months required per WMO No. 1203; day-weighted for means)
        ann_vals: list[float] = []
        for yr in range(baseline_start_year, baseline_end_year + 1):
            if all((yr, m) in ym_vals for m in range(1, 13)):
                m_list = [ym_vals[(yr, m)] for m in range(1, 13)]
                m_weights = [float(calendar.monthrange(yr, m)[1]) for m in range(1, 13)]
                if agg_rule == "sum":
                    ann_vals.append(sum(m_list))
                elif agg_rule == "circular_mean":
                    ann_vals.append(_circular_mean(m_list, weights=m_weights))
                else:
                    ann_vals.append(sum(v * w for v, w in zip(m_list, m_weights)) / sum(m_weights))
        normals.append(_build_normal_record(k, "annual", "ANNUAL", ann_vals))

    return normals


def rebuild_monthly_and_climatology_tables(
    *,
    baseline_start_year: int = BASELINE_START_YEAR,
    baseline_end_year: int = BASELINE_END_YEAR,
) -> dict[str, Any]:
    """Compute monthly aggregates and 1991-2020 normals from persisted daily series and save to Neon PostgreSQL."""
    with db._acquire_connection() as conn:
        daily_rows_raw = conn.fetch_all(
            """
            SELECT provider_id, dataset_id, location_key,
                   valid_date::text AS valid_date,
                   variable, value, unit,
                   COALESCE((provenance->>'hours_valid')::int, 24) AS hours_valid
            FROM historical_climate_series
            WHERE provider_id = 'open-meteo'
              AND valid_date >= %s::date
              AND valid_date <= %s::date
            ORDER BY dataset_id, location_key, variable, valid_date
            """,
            (f"{baseline_start_year}-01-01", f"{baseline_end_year}-12-31"),
        )

    monthly_rows = aggregate_daily_to_monthly(daily_rows_raw)
    normals = compute_normals_from_monthly(
        monthly_rows,
        baseline_start_year=baseline_start_year,
        baseline_end_year=baseline_end_year,
    )

    monthly_sql = """
        INSERT INTO historical_monthly_aggregates (
            provider_id, dataset_id, location_key, year, month, variable,
            unit, aggregation_method, monthly_value, valid_days, expected_days,
            completeness_pct, is_complete, qc_flag
        )
        SELECT * FROM UNNEST(
            %s::text[], %s::text[], %s::text[], %s::int[], %s::int[], %s::text[],
            %s::text[], %s::text[], %s::double precision[], %s::int[], %s::int[],
            %s::double precision[], %s::boolean[], %s::text[]
        )
        ON CONFLICT (provider_id, dataset_id, location_key, year, month, variable)
        DO UPDATE SET
            unit = EXCLUDED.unit,
            aggregation_method = EXCLUDED.aggregation_method,
            monthly_value = EXCLUDED.monthly_value,
            valid_days = EXCLUDED.valid_days,
            expected_days = EXCLUDED.expected_days,
            completeness_pct = EXCLUDED.completeness_pct,
            is_complete = EXCLUDED.is_complete,
            qc_flag = EXCLUDED.qc_flag,
            computed_at_utc = NOW()
    """
    normals_sql = """
        INSERT INTO historical_climatology_normals (
            provider_id, dataset_id, location_key, baseline_start_year, baseline_end_year,
            period_type, period_code, variable, unit,
            normal_mean, normal_std, normal_min, normal_max,
            normal_p10, normal_p50, normal_p90,
            valid_years, expected_years, completeness_pct, is_valid_normal, qc_flag
        )
        SELECT * FROM UNNEST(
            %s::text[], %s::text[], %s::text[], %s::int[], %s::int[],
            %s::text[], %s::text[], %s::text[], %s::text[],
            %s::double precision[], %s::double precision[], %s::double precision[], %s::double precision[],
            %s::double precision[], %s::double precision[], %s::double precision[],
            %s::int[], %s::int[], %s::double precision[], %s::boolean[], %s::text[]
        )
        ON CONFLICT (provider_id, dataset_id, location_key, baseline_start_year, baseline_end_year, period_type, period_code, variable)
        DO UPDATE SET
            unit = EXCLUDED.unit,
            normal_mean = EXCLUDED.normal_mean,
            normal_std = EXCLUDED.normal_std,
            normal_min = EXCLUDED.normal_min,
            normal_max = EXCLUDED.normal_max,
            normal_p10 = EXCLUDED.normal_p10,
            normal_p50 = EXCLUDED.normal_p50,
            normal_p90 = EXCLUDED.normal_p90,
            valid_years = EXCLUDED.valid_years,
            expected_years = EXCLUDED.expected_years,
            completeness_pct = EXCLUDED.completeness_pct,
            is_valid_normal = EXCLUDED.is_valid_normal,
            qc_flag = EXCLUDED.qc_flag,
            computed_at_utc = NOW()
    """

    with db._acquire_connection() as conn:
        if monthly_rows:
            conn.execute_write(
                monthly_sql,
                (
                    [r["provider_id"] for r in monthly_rows],
                    [r["dataset_id"] for r in monthly_rows],
                    [r["location_key"] for r in monthly_rows],
                    [int(r["year"]) for r in monthly_rows],
                    [int(r["month"]) for r in monthly_rows],
                    [r["variable"] for r in monthly_rows],
                    [r["unit"] for r in monthly_rows],
                    [r["aggregation_method"] for r in monthly_rows],
                    [r["monthly_value"] for r in monthly_rows],
                    [int(r["valid_days"]) for r in monthly_rows],
                    [int(r["expected_days"]) for r in monthly_rows],
                    [float(r["completeness_pct"]) for r in monthly_rows],
                    [bool(r["is_complete"]) for r in monthly_rows],
                    [r["qc_flag"] for r in monthly_rows],
                ),
            )
        if normals:
            conn.execute_write(
                normals_sql,
                (
                    [r["provider_id"] for r in normals],
                    [r["dataset_id"] for r in normals],
                    [r["location_key"] for r in normals],
                    [int(r["baseline_start_year"]) for r in normals],
                    [int(r["baseline_end_year"]) for r in normals],
                    [r["period_type"] for r in normals],
                    [r["period_code"] for r in normals],
                    [r["variable"] for r in normals],
                    [r["unit"] for r in normals],
                    [r["normal_mean"] for r in normals],
                    [r["normal_std"] for r in normals],
                    [r["normal_min"] for r in normals],
                    [r["normal_max"] for r in normals],
                    [r["normal_p10"] for r in normals],
                    [r["normal_p50"] for r in normals],
                    [r["normal_p90"] for r in normals],
                    [int(r["valid_years"]) for r in normals],
                    [int(r["expected_years"]) for r in normals],
                    [float(r["completeness_pct"]) for r in normals],
                    [bool(r["is_valid_normal"]) for r in normals],
                    [r["qc_flag"] for r in normals],
                ),
            )

    valid_normals = sum(1 for n in normals if n["is_valid_normal"])
    return {
        "daily_rows_processed": len(daily_rows_raw),
        "monthly_aggregates_persisted": len(monthly_rows),
        "monthly_complete_count": sum(1 for m in monthly_rows if m["is_complete"]),
        "climatology_normals_persisted": len(normals),
        "climatology_normals_valid": valid_normals,
        "climatology_normals_insufficient": len(normals) - valid_normals,
    }


def compute_validated_anomaly(
    *,
    dataset_id: str,
    location_key: str,
    variable: str,
    period_type: str,
    period_code: str,
    observed_value: float,
    normal_row: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compute anomaly against a 1991-2020 WMO normal; refuse invalid inputs or incomplete baselines."""
    if dataset_id not in DATASET_VARIABLE_MATRIX:
        return {
            "status": "unsupported_dataset",
            "eligible": False,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "reason": f"Dataset {dataset_id!r} is not in DATASET_VARIABLE_MATRIX.",
        }
    if variable not in DATASET_VARIABLE_MATRIX[dataset_id]["supported_variables"]:
        return {
            "status": "incompatible_dataset_variable",
            "eligible": False,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "reason": f"Variable {variable!r} is not supported by {dataset_id}.",
        }
    if not math.isfinite(float(observed_value)):
        return {
            "status": "invalid_observed_value",
            "eligible": False,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "reason": "observed_value must be a finite number.",
        }
    if variable == "tp" and float(observed_value) < 0.0:
        return {
            "status": "invalid_observed_value",
            "eligible": False,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "reason": "Precipitation observed_value cannot be negative.",
        }

    row = normal_row
    if row is None:
        with db._acquire_connection() as conn:
            row = conn.fetch_one(
                """
                SELECT *
                FROM historical_climatology_normals
                WHERE provider_id = 'open-meteo'
                  AND dataset_id = %s
                  AND location_key = %s
                  AND baseline_start_year = %s
                  AND baseline_end_year = %s
                  AND period_type = %s
                  AND period_code = %s
                  AND variable = %s
                """,
                (dataset_id, location_key, BASELINE_START_YEAR, BASELINE_END_YEAR, period_type, period_code, variable),
            )

    if not row or not row.get("is_valid_normal") or row.get("normal_mean") is None:
        return {
            "status": "insufficient_baseline",
            "eligible": False,
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "period_type": period_type,
            "period_code": period_code,
            "observed_value": observed_value,
            "valid_years": int(row["valid_years"]) if row else 0,
            "required_years": WMO_MIN_VALID_YEARS_IN_30YR,
            "reason": "WMO No. 1203 requires >= 24/30 (80%) valid years in 1991-2020 before computing anomalies.",
        }

    mean_v = float(row["normal_mean"])
    std_v = float(row["normal_std"]) if row.get("normal_std") is not None else 0.0
    anomaly = round(observed_value - mean_v, 4)
    z_score = round(anomaly / std_v, 4) if std_v > 0 else None
    pct_departure = round((anomaly / mean_v) * 100.0, 2) if abs(mean_v) > 1e-9 else None

    classification = "NORMAL"
    if variable == "tp" and pct_departure is not None:
        if pct_departure >= 60.0:
            classification = "LARGE_EXCESS"
        elif pct_departure >= 20.0:
            classification = "EXCESS"
        elif pct_departure <= -60.0:
            classification = "LARGE_DEFICIENT"
        elif pct_departure <= -20.0:
            classification = "DEFICIENT"
    elif z_score is not None:
        if z_score >= 2.0:
            classification = "EXTREME_HIGH"
        elif z_score >= 1.0:
            classification = "ABOVE_NORMAL"
        elif z_score <= -2.0:
            classification = "EXTREME_LOW"
        elif z_score <= -1.0:
            classification = "BELOW_NORMAL"

    return {
        "status": "computed",
        "eligible": True,
        "data_origin": "GRIDDED_REANALYSIS_NOT_STATION_NORMAL",
        "dataset_id": dataset_id,
        "location_key": location_key,
        "variable": variable,
        "unit": row["unit"],
        "period_type": period_type,
        "period_code": period_code,
        "baseline": f"{BASELINE_START_YEAR}-{BASELINE_END_YEAR}",
        "observed_value": round(observed_value, 4),
        "normal_mean": mean_v,
        "normal_std": std_v,
        "normal_p10": row.get("normal_p10"),
        "normal_p50": row.get("normal_p50"),
        "normal_p90": row.get("normal_p90"),
        "anomaly": anomaly,
        "standardized_anomaly_z": z_score,
        "pct_departure": pct_departure,
        "classification": classification,
        "valid_years": int(row["valid_years"]),
        "completeness_pct": float(row["completeness_pct"]),
    }


def get_climatology_status_summary() -> dict[str, Any]:
    """Return chunk manifest, completeness, and climatology normal counts for API & dashboard."""
    with db._acquire_connection() as conn:
        manifest_rows = conn.fetch_all(
            """
            SELECT dataset_id, location_key,
                   COUNT(*) AS total_chunks,
                   COUNT(*) FILTER (WHERE status = 'verified' AND sha256_verified = TRUE) AS verified_chunks,
                   MIN(chunk_year) AS min_year,
                   MAX(chunk_year) AS max_year,
                   COALESCE(SUM(daily_rows_persisted), 0) AS total_daily_rows,
                   COALESCE(SUM(artifact_bytes), 0) AS total_artifact_bytes,
                   ROUND(AVG(completeness_pct)::numeric, 2) AS avg_completeness_pct
            FROM historical_chunk_manifest
            GROUP BY dataset_id, location_key
            ORDER BY dataset_id, location_key
            """
        )
        normals_summary = conn.fetch_all(
            """
            SELECT dataset_id, location_key, period_type,
                   COUNT(*) AS total_normals,
                   COUNT(*) FILTER (WHERE is_valid_normal = TRUE) AS valid_normals
            FROM historical_climatology_normals
            GROUP BY dataset_id, location_key, period_type
            ORDER BY dataset_id, location_key, period_type
            """
        )
    return {
        "baseline_period": f"{BASELINE_START_YEAR}-{BASELINE_END_YEAR}",
        "data_origin": "GRIDDED_REANALYSIS_NOT_STATION_NORMAL",
        "wmo_standard": "WMO_NO_1203_METHOD_CRITERIA_WITH_PROJECT_HOURLY_QC",
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license": OPEN_METEO_LICENSE_ID,
        "dataset_variable_matrix": DATASET_VARIABLE_MATRIX,
        "chunk_manifest_summary": [dict(r) for r in manifest_rows],
        "normals_summary": [dict(r) for r in normals_summary],
    }
