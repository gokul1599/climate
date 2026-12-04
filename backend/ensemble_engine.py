"""Stage 2.1B Genuine Ensemble & Probabilistic Forecasting Engine.

Scientific rules enforced:
- Probabilistic outputs are computed ONLY from genuine ensemble members (e.g. ECMWF IFS `stream=enfo`, `type=ef`).
- Deterministic models (NOAA GFS, ECMWF IFS deterministic) and inter-model disagreements are NEVER converted
  into ensemble probabilities or treated as ensemble members.
- Sample standard deviation uses Bessel correction (ddof=1) when n >= 2.
- Quantiles (P10, P25, P50, P75, P90) use documented linear interpolation (Hyndman & Fan Type 7).
- Missing members are tracked honestly; incomplete ensembles are never labeled complete.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import random
import tempfile
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend import db
from backend.weather_locations_catalog import CORE_INDIA_LOCATIONS
from backend.weather_store import get_runtime_object_store

ECMWF_IFS_ENS_EXPECTED_MEMBERS = 50  # Post-Cycle 50r1 perturbed members (numbers 1..50; control is separate)

# Documented India-relevant event thresholds
EVENT_THRESHOLDS: dict[str, dict[str, Any]] = {
    "heavy_rain_imd": {
        "variable": "tp",
        "threshold": 64.5,
        "unit": "mm",
        "definition": "IMD Heavy Rainfall (>= 64.5 mm over accumulation window)",
    },
    "moderate_rain": {
        "variable": "tp",
        "threshold": 15.6,
        "unit": "mm",
        "definition": "IMD Moderate Rainfall (>= 15.6 mm over accumulation window)",
    },
    "heat_stress_35c": {
        "variable": "t2m",
        "threshold": 35.0,
        "unit": "degC",
        "definition": "Elevated Surface Air Temperature (>= 35.0 degC)",
    },
    "severe_heat_40c": {
        "variable": "t2m",
        "threshold": 40.0,
        "unit": "degC",
        "definition": "Severe Heat Threshold (>= 40.0 degC)",
    },
    "strong_wind_10ms": {
        "variable": "wind_speed",
        "threshold": 10.0,
        "unit": "m/s",
        "definition": "Strong Surface Wind (>= 10.0 m/s, ~19.4 kt)",
    },
}


def _linear_quantile(sorted_vals: list[float], q: float) -> float:
    """Hyndman & Fan Type 7 linear interpolation quantile on pre-sorted values."""
    n = len(sorted_vals)
    if n == 0:
        raise ValueError("Cannot compute quantile of empty sequence")
    if n == 1:
        return sorted_vals[0]
    pos = q * (n - 1)
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return sorted_vals[lo]
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def compute_ensemble_statistics(
    member_values: dict[int, float],
    *,
    expected_members: int = ECMWF_IFS_ENS_EXPECTED_MEMBERS,
    variable: str,
    unit: str,
) -> dict[str, Any]:
    """Compute genuine ensemble summary statistics from {member_number: value}."""
    valid = [float(v) for v in member_values.values() if v is not None and not math.isnan(float(v))]
    valid_count = len(valid)
    missing_count = max(0, expected_members - valid_count)
    completeness_pct = round((valid_count / expected_members) * 100.0, 2) if expected_members > 0 else 0.0

    if valid_count == 0:
        return {
            "status": "INSUFFICIENT_ENSEMBLE_DATA",
            "variable": variable,
            "unit": unit,
            "member_count_expected": expected_members,
            "member_count_valid": 0,
            "missing_member_count": expected_members,
            "data_completeness_pct": 0.0,
            "mean": None,
            "median": None,
            "spread": None,
            "std_dev": None,
            "p10": None,
            "p25": None,
            "p50": None,
            "p75": None,
            "p90": None,
            "quantile_method": "linear_hyndman_fan_type7",
            "std_method": "sample_ddof_1",
        }

    s = sorted(valid)
    mean_v = sum(s) / valid_count
    std_v = math.sqrt(sum((x - mean_v) ** 2 for x in s) / (valid_count - 1)) if valid_count >= 2 else 0.0
    p10 = _linear_quantile(s, 0.10)
    p25 = _linear_quantile(s, 0.25)
    p50 = _linear_quantile(s, 0.50)
    p75 = _linear_quantile(s, 0.75)
    p90 = _linear_quantile(s, 0.90)

    return {
        "status": "COMPLETE" if valid_count >= expected_members else "PARTIAL_ENSEMBLE",
        "variable": variable,
        "unit": unit,
        "member_count_expected": expected_members,
        "member_count_valid": valid_count,
        "missing_member_count": missing_count,
        "data_completeness_pct": completeness_pct,
        "mean": round(mean_v, 4),
        "median": round(p50, 4),
        "spread": round(s[-1] - s[0], 4),
        "iqr": round(p75 - p25, 4),
        "std_dev": round(std_v, 4),
        "min": round(s[0], 4),
        "max": round(s[-1], 4),
        "p10": round(p10, 4),
        "p25": round(p25, 4),
        "p50": round(p50, 4),
        "p75": round(p75, 4),
        "p90": round(p90, 4),
        "quantile_method": "linear_hyndman_fan_type7",
        "std_method": "sample_ddof_1",
    }


def compute_threshold_probability(
    member_values: dict[int, float],
    *,
    event_id: str,
    threshold: float,
    unit: str,
    event_definition: str,
    source_ensemble: str,
    init_time_utc: str,
    valid_time_utc: str,
    accumulation_hours: int | None = None,
    expected_members: int = ECMWF_IFS_ENS_EXPECTED_MEMBERS,
    calibration_version: str = "uncalibrated_raw_ensemble",
) -> dict[str, Any]:
    """Compute reproducible empirical exceedance probability P(X >= threshold) from genuine ensemble members."""
    if source_ensemble in ("noaa-gfs-0p25", "ecmwf-ifs-0p25"):
        raise ValueError(
            f"Source {source_ensemble!r} is a deterministic model and cannot be used to compute ensemble probabilities."
        )
    valid = [float(v) for v in member_values.values() if v is not None and not math.isnan(float(v))]
    n_valid = len(valid)
    if n_valid == 0:
        return {
            "event_id": event_id,
            "event_definition": event_definition,
            "threshold": threshold,
            "unit": unit,
            "probability": None,
            "status": "INSUFFICIENT_ENSEMBLE_DATA",
            "member_count_expected": expected_members,
            "member_count_valid": 0,
            "init_time_utc": init_time_utc,
            "valid_time_utc": valid_time_utc,
            "accumulation_hours": accumulation_hours,
            "calculation_method": "empirical_ensemble_frequency",
            "source_ensemble": source_ensemble,
            "calibration_version": calibration_version,
        }

    exceed = sum(1 for v in valid if v >= threshold)
    prob = round(exceed / n_valid, 4)
    return {
        "event_id": event_id,
        "event_definition": event_definition,
        "threshold": threshold,
        "unit": unit,
        "probability": prob,
        "exceeding_members": exceed,
        "status": "COMPLETE" if n_valid >= expected_members else "PARTIAL_ENSEMBLE",
        "member_count_expected": expected_members,
        "member_count_valid": n_valid,
        "init_time_utc": init_time_utc,
        "valid_time_utc": valid_time_utc,
        "accumulation_hours": accumulation_hours,
        "calculation_method": "empirical_ensemble_frequency",
        "source_ensemble": source_ensemble,
        "calibration_version": calibration_version,
    }


def compute_brier_score(probs: list[float], outcomes: list[int]) -> float | None:
    """Compute Brier score BS = (1/N) * sum((p_i - o_i)^2) for binary outcomes in {0, 1}."""
    if not probs or len(probs) != len(outcomes):
        return None
    n = len(probs)
    return round(sum((float(p) - int(o)) ** 2 for p, o in zip(probs, outcomes)) / n, 5)


def compute_ensemble_crps(members: list[float], obs: float) -> float | None:
    """Compute empirical ensemble CRPS: E|X - y| - 0.5 * E|X - X'|."""
    m = len(members)
    if m == 0 or obs is None or math.isnan(obs):
        return None
    term1 = sum(abs(x - obs) for x in members) / m
    term2 = 0.0
    if m > 1:
        pair_sum = 0.0
        for i in range(m):
            for j in range(m):
                pair_sum += abs(members[i] - members[j])
        term2 = 0.5 * (pair_sum / (m * m))
    return round(term1 - term2, 5)


def _decode_enfo_grib2_members(grib_bytes: bytes, *, stations: list[dict[str, Any]]) -> dict[str, Any]:
    """Decode ECMWF IFS `enfo` GRIB2 bytes via ecCodes, strictly validating dataType='pf' & perturbationNumber."""
    try:
        import eccodes  # type: ignore[import-not-found]
    except Exception as exc:
        return {"eccodes_available": False, "error": str(exc), "station_members": {}, "member_rows": []}

    with tempfile.NamedTemporaryFile(suffix=".grib2", delete=False) as tf:
        tf.write(grib_bytes)
        tmp_path = tf.name

    records: dict[str, dict[int, dict[str, float]]] = {}  # station_id -> member_num -> {var: val}
    member_rows: list[dict[str, Any]] = []
    member_ids: set[int] = set()
    params_seen: set[str] = set()
    step_types: dict[str, str] = {}

    try:
        with open(tmp_path, "rb") as f:
            while True:
                gid = eccodes.codes_grib_new_from_file(f)
                if gid is None:
                    break
                try:
                    data_type = str(eccodes.codes_get(gid, "dataType"))
                    pert_num = int(eccodes.codes_get(gid, "perturbationNumber"))
                    # Never count deterministic control ('cf') as a perturbed ensemble member
                    if data_type != "pf" or pert_num <= 0:
                        continue

                    short_name = str(eccodes.codes_get(gid, "shortName"))
                    native_unit = str(eccodes.codes_get(gid, "units"))
                    step_type = str(eccodes.codes_get(gid, "stepType"))
                    start_step = int(eccodes.codes_get(gid, "startStep"))
                    end_step = int(eccodes.codes_get(gid, "endStep"))
                    member_ids.add(pert_num)
                    params_seen.add(short_name)
                    step_types[short_name] = step_type

                    for st in stations:
                        nearest = eccodes.codes_grib_find_nearest(gid, st["lat"], st["lon"])[0]
                        native_val = float(nearest.value)
                        if math.isnan(native_val):
                            continue
                        grid_lat = round(float(nearest.lat), 4)
                        grid_lon = round(float(nearest.lon), 4)
                        dist_km = round(float(nearest.distance), 3)

                        if short_name == "2t":
                            var_name, val, unit, acc_hrs = "t2m", round(native_val - 273.15, 3), "degC", 0
                        elif short_name == "tp":
                            acc_hrs = max(0, end_step - start_step)
                            var_name, val, unit = "tp", round(max(0.0, native_val * 1000.0), 4), "mm"
                        elif short_name in ("10u", "u10"):
                            var_name, val, unit, acc_hrs = "u10", round(native_val, 3), "m/s", 0
                        elif short_name in ("10v", "v10"):
                            var_name, val, unit, acc_hrs = "v10", round(native_val, 3), "m/s", 0
                        else:
                            continue

                        records.setdefault(st["station_id"], {}).setdefault(pert_num, {})[var_name] = val
                        member_rows.append(
                            {
                                "member_number": pert_num,
                                "member_type": "perturbed",
                                "forecast_type": data_type,
                                "station_id": st["station_id"],
                                "location_key": st["location_key"],
                                "lat": st["lat"],
                                "lon": st["lon"],
                                "grid_lat": grid_lat,
                                "grid_lon": grid_lon,
                                "grid_distance_km": dist_km,
                                "variable": var_name,
                                "source_param": short_name,
                                "value": val,
                                "native_value": round(native_val, 6),
                                "native_unit": native_unit,
                                "unit": unit,
                                "step_type": step_type,
                                "accumulation_start_step": start_step,
                                "accumulation_end_step": end_step,
                                "accumulation_hours": acc_hrs,
                            }
                        )
                finally:
                    eccodes.codes_release(gid)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass

    for st_id, mem_map in records.items():
        for m_id, vars_map in mem_map.items():
            if "u10" in vars_map and "v10" in vars_map:
                vars_map["wind_speed"] = round(math.hypot(vars_map["u10"], vars_map["v10"]), 3)

    return {
        "eccodes_available": True,
        "member_ids": sorted(member_ids),
        "member_count": len(member_ids),
        "params_seen": sorted(params_seen),
        "step_types": step_types,
        "station_members": records,
        "member_rows": member_rows,
    }


def persist_ensemble_cycle_results(
    *,
    job_id: str,
    provider_id: str,
    model_id: str,
    model_version: str,
    init_time_utc: datetime,
    lead_hours: int,
    valid_time_utc: datetime,
    artifact_uri: str,
    artifact_sha256: str,
    member_rows: list[dict[str, Any]],
    station_summaries: dict[str, Any],
) -> dict[str, int]:
    """Idempotently persist decoded ensemble members, summaries, and threshold probabilities to Neon Postgres."""
    if not db.is_db_configured():
        return {"members_persisted": 0, "summaries_persisted": 0, "probabilities_persisted": 0}

    members_count = 0
    summaries_count = 0
    probs_count = 0

    with db._acquire_connection(apply_rls=False) as conn:
        raw = getattr(conn, "_conn", conn)
        with raw.cursor() as cur:
            for r in member_rows:
                cur.execute(
                    """
                    INSERT INTO ensemble_member_forecasts (
                        job_id, provider_id, model_id, model_version, stream, forecast_type,
                        init_time_utc, lead_hours, valid_time_utc, member_number, member_type,
                        station_id, location_key, lat, lon, grid_lat, grid_lon, grid_distance_km,
                        variable, source_param, value, native_value, native_unit, unit,
                        step_type, accumulation_start_step, accumulation_end_step, accumulation_hours,
                        artifact_uri, artifact_sha256
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, station_id, variable, member_number, member_type)
                    DO UPDATE SET
                        job_id = EXCLUDED.job_id,
                        value = EXCLUDED.value,
                        native_value = EXCLUDED.native_value,
                        artifact_uri = EXCLUDED.artifact_uri,
                        artifact_sha256 = EXCLUDED.artifact_sha256,
                        persisted_at_utc = NOW()
                    """,
                    (
                        job_id,
                        provider_id,
                        model_id,
                        model_version,
                        "enfo",
                        r["forecast_type"],
                        init_time_utc,
                        lead_hours,
                        valid_time_utc,
                        r["member_number"],
                        r["member_type"],
                        r["station_id"],
                        r["location_key"],
                        r["lat"],
                        r["lon"],
                        r["grid_lat"],
                        r["grid_lon"],
                        r["grid_distance_km"],
                        r["variable"],
                        r["source_param"],
                        r["value"],
                        r["native_value"],
                        r["native_unit"],
                        r["unit"],
                        r["step_type"],
                        r["accumulation_start_step"],
                        r["accumulation_end_step"],
                        r["accumulation_hours"],
                        artifact_uri,
                        artifact_sha256,
                    ),
                )
                members_count += 1

            for loc_key, st_data in station_summaries.items():
                sid = st_data["station_id"]
                for var_key, acc_hrs in (("t2m", 0), ("tp", lead_hours)):
                    st_stats = st_data.get(var_key)
                    if not st_stats:
                        continue
                    cur.execute(
                        """
                        INSERT INTO ensemble_forecast_summaries (
                            job_id, provider_id, model_id, stream, init_time_utc, lead_hours, valid_time_utc,
                            location_key, station_id, variable, unit, accumulation_hours,
                            member_count_expected, member_count_valid, missing_member_count, data_completeness_pct,
                            status, mean_value, median_value, std_dev, spread, iqr, min_value, max_value,
                            p10, p25, p50, p75, p90, quantile_method, std_method, artifact_uri, artifact_sha256
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, location_key, variable)
                        DO UPDATE SET
                            job_id = EXCLUDED.job_id,
                            member_count_valid = EXCLUDED.member_count_valid,
                            missing_member_count = EXCLUDED.missing_member_count,
                            data_completeness_pct = EXCLUDED.data_completeness_pct,
                            status = EXCLUDED.status,
                            mean_value = EXCLUDED.mean_value,
                            median_value = EXCLUDED.median_value,
                            std_dev = EXCLUDED.std_dev,
                            spread = EXCLUDED.spread,
                            iqr = EXCLUDED.iqr,
                            p10 = EXCLUDED.p10, p25 = EXCLUDED.p25, p50 = EXCLUDED.p50,
                            p75 = EXCLUDED.p75, p90 = EXCLUDED.p90,
                            artifact_uri = EXCLUDED.artifact_uri,
                            artifact_sha256 = EXCLUDED.artifact_sha256,
                            persisted_at_utc = NOW()
                        """,
                        (
                            job_id,
                            provider_id,
                            model_id,
                            "enfo",
                            init_time_utc,
                            lead_hours,
                            valid_time_utc,
                            loc_key,
                            sid,
                            var_key,
                            st_stats["unit"],
                            acc_hrs,
                            st_stats["member_count_expected"],
                            st_stats["member_count_valid"],
                            st_stats["missing_member_count"],
                            st_stats["data_completeness_pct"],
                            st_stats["status"],
                            st_stats["mean"],
                            st_stats["median"],
                            st_stats["std_dev"],
                            st_stats["spread"],
                            st_stats.get("iqr"),
                            st_stats.get("min"),
                            st_stats.get("max"),
                            st_stats["p10"],
                            st_stats["p25"],
                            st_stats["p50"],
                            st_stats["p75"],
                            st_stats["p90"],
                            st_stats["quantile_method"],
                            st_stats["std_method"],
                            artifact_uri,
                            artifact_sha256,
                        ),
                    )
                    summaries_count += 1

                for p_rec in st_data.get("probabilities", []):
                    p_var = "tp" if p_rec["unit"] == "mm" else "t2m"
                    cur.execute(
                        """
                        INSERT INTO ensemble_threshold_probabilities (
                            job_id, provider_id, model_id, init_time_utc, lead_hours, valid_time_utc,
                            location_key, station_id, variable, event_id, event_definition, threshold, unit,
                            accumulation_hours, probability, exceeding_members, member_count_expected,
                            member_count_valid, status, calculation_method, calibration_version,
                            artifact_uri, artifact_sha256
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, location_key, event_id, threshold)
                        DO UPDATE SET
                            job_id = EXCLUDED.job_id,
                            probability = EXCLUDED.probability,
                            exceeding_members = EXCLUDED.exceeding_members,
                            member_count_valid = EXCLUDED.member_count_valid,
                            status = EXCLUDED.status,
                            artifact_uri = EXCLUDED.artifact_uri,
                            artifact_sha256 = EXCLUDED.artifact_sha256,
                            persisted_at_utc = NOW()
                        """,
                        (
                            job_id,
                            provider_id,
                            model_id,
                            init_time_utc,
                            lead_hours,
                            valid_time_utc,
                            loc_key,
                            sid,
                            p_var,
                            p_rec["event_id"],
                            p_rec["event_definition"],
                            p_rec["threshold"],
                            p_rec["unit"],
                            p_rec["accumulation_hours"],
                            p_rec["probability"],
                            p_rec.get("exceeding_members", 0),
                            p_rec["member_count_expected"],
                            p_rec["member_count_valid"],
                            p_rec["status"],
                            p_rec["calculation_method"],
                            p_rec["calibration_version"],
                            artifact_uri,
                            artifact_sha256,
                        ),
                    )
                    probs_count += 1

            cur.execute(
                """
                INSERT INTO forecast_ingestion_jobs (
                    job_id, provider_id, model_id, init_time_utc, cycle_label, status,
                    steps_requested, steps_completed, points_persisted, artifact_uri, artifact_sha256,
                    completed_at_utc
                ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
                ON CONFLICT (job_id) DO UPDATE SET
                    status = EXCLUDED.status,
                    points_persisted = EXCLUDED.points_persisted,
                    completed_at_utc = NOW()
                """,
                (
                    job_id,
                    provider_id,
                    model_id,
                    init_time_utc,
                    init_time_utc.strftime("%Hz"),
                    "COMPLETED",
                    1,
                    1,
                    members_count,
                    artifact_uri,
                    artifact_sha256,
                ),
            )
        raw.commit()

    return {
        "members_persisted": members_count,
        "summaries_persisted": summaries_count,
        "probabilities_persisted": probs_count,
    }


def fetch_ecmwf_ifs_ensemble_slice(
    *,
    step_hours: int = 24,
    params: tuple[str, ...] = ("2t", "tp"),
    archive_to_store: bool = True,
    persist_to_db: bool = True,
    cycle_dt: datetime | None = None,
) -> dict[str, Any]:
    """Retrieve a bounded, byte-range-scoped ECMWF IFS `enfo` (`type=pf/ef`) ensemble slice for India stations.

    Reuses an existing immutable Neon S3 artifact if already archived; otherwise fetches via `.index`
    byte-ranges, archives & head-verifies in Neon S3, decodes via ecCodes, and persists members/summaries/probs.
    """
    now = datetime.now(timezone.utc)
    if cycle_dt is not None:
        candidates = [cycle_dt.astimezone(timezone.utc)]
    else:
        candidates = []
        for day_offset in (0, 1, 2):
            d = now - timedelta(days=day_offset)
            for hr in (12, 0):
                dt = d.replace(hour=hr, minute=0, second=0, microsecond=0)
                if dt <= now - timedelta(hours=6):
                    candidates.append(dt)

    store = get_runtime_object_store() if archive_to_store else None
    selected_cycle: datetime | None = None
    grib_bytes: bytes = b""
    reused_archive = False
    artifact_uri: str | None = None
    messages_fetched = 0
    expected_bytes = 0

    for cyc in candidates:
        ymd = cyc.strftime("%Y%m%d")
        hh = cyc.strftime("%H")
        candidate_key = f"forecasts/ecmwf-ifs-ens/{ymd}/{hh}z/f{step_hours:03d}_{'_'.join(params)}.grib2"
        if store is not None and store.exists(candidate_key):
            head_ref = store.head(candidate_key)
            grib_bytes = store.get_bytes(candidate_key)
            if len(grib_bytes) == head_ref.byte_size and len(grib_bytes) > 0:
                selected_cycle = cyc
                artifact_uri = head_ref.uri
                reused_archive = True
                expected_bytes = len(grib_bytes)
                break

        stem = f"https://data.ecmwf.int/forecasts/{ymd}/{hh}z/ifs/0p25/enfo/{ymd}{hh}0000-{step_hours}h-enfo-ef"
        index_lines: list[dict[str, Any]] = []
        try:
            with urlopen(Request(f"{stem}.index", headers={"User-Agent": "MonsoonVerse/2.1"}), timeout=30.0) as resp:
                body = resp.read().decode("utf-8", errors="replace")
            if body.strip():
                for line in body.splitlines():
                    if line.strip():
                        index_lines.append(json.loads(line))
        except HTTPError:
            continue

        matching = [
            item
            for item in index_lines
            if item.get("param") in params
            and item.get("levtype") == "sfc"
            and item.get("stream") == "enfo"
            and item.get("type") in ("pf", "ef")
        ]
        if not matching:
            continue

        selected_cycle = cyc
        expected_bytes = sum(int(m["_length"]) for m in matching)
        messages_fetched = len(matching)
        base_url = f"{stem}.grib2"
        chunks: list[bytes] = []
        for item in sorted(matching, key=lambda x: int(x["_offset"])):
            start = int(item["_offset"])
            end = start + int(item["_length"]) - 1
            req = Request(base_url, headers={"Range": f"bytes={start}-{end}", "User-Agent": "MonsoonVerse/2.1"})
            with urlopen(req, timeout=30.0) as resp:
                chunks.append(resp.read())
        grib_bytes = b"".join(chunks)
        break

    if not selected_cycle or not grib_bytes:
        return {
            "status": "UNAVAILABLE",
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-ens-0p25",
            "reason": "No recent ECMWF IFS `enfo` (`type=pf/ef`) cycle available.",
        }

    sha256 = hashlib.sha256(grib_bytes).hexdigest()
    ymd = selected_cycle.strftime("%Y%m%d")
    hh = selected_cycle.strftime("%H")
    valid_dt = selected_cycle + timedelta(hours=step_hours)
    artifact_key = f"forecasts/ecmwf-ifs-ens/{ymd}/{hh}z/f{step_hours:03d}_{'_'.join(params)}.grib2"

    if store is not None and not reused_archive:
        ref = store.put_bytes(artifact_key, grib_bytes, content_type="application/octet-stream")
        head_ref = store.head(ref.key)
        if head_ref.byte_size != len(grib_bytes) or (head_ref.sha256 and head_ref.sha256 != sha256):
            raise RuntimeError(f"Ensemble archive head verification mismatch for {ref.key}")
        artifact_uri = ref.uri

    stations = [
        {"station_id": loc.location_key, "location_key": loc.location_key, "lat": loc.lat, "lon": loc.lon}
        for loc in CORE_INDIA_LOCATIONS[:8]
    ]
    decoded = _decode_enfo_grib2_members(grib_bytes, stations=stations)
    if not decoded.get("eccodes_available"):
        return {
            "status": "ARCHIVED_ECCODES_UNAVAILABLE",
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-ens-0p25",
            "stream": "enfo",
            "forecast_type": "pf",
            "init_time_utc": selected_cycle.isoformat(),
            "valid_time_utc": valid_dt.isoformat(),
            "step_hours": step_hours,
            "reused_archive": reused_archive,
            "byte_size": len(grib_bytes),
            "artifact_uri": artifact_uri,
            "artifact_sha256": sha256,
            "eccodes_available": False,
        }

    station_summaries: dict[str, Any] = {}
    for st in stations:
        sid = st["station_id"]
        mem_map = decoded["station_members"].get(sid, {})
        t2m_vals = {m: v["t2m"] for m, v in mem_map.items() if "t2m" in v}
        tp_vals = {m: v["tp"] for m, v in mem_map.items() if "tp" in v}
        t2m_stats = compute_ensemble_statistics(t2m_vals, variable="t2m", unit="degC")
        tp_stats = compute_ensemble_statistics(tp_vals, variable="tp", unit="mm")
        station_summaries[st["location_key"]] = {
            "station_id": sid,
            "lat": st["lat"],
            "lon": st["lon"],
            "t2m": t2m_stats,
            "tp": tp_stats,
            "probabilities": [
                compute_threshold_probability(
                    tp_vals,
                    event_id="moderate_rain",
                    threshold=15.6,
                    unit="mm",
                    event_definition=EVENT_THRESHOLDS["moderate_rain"]["definition"],
                    source_ensemble="ecmwf-ifs-ens-0p25",
                    init_time_utc=selected_cycle.isoformat(),
                    valid_time_utc=valid_dt.isoformat(),
                    accumulation_hours=step_hours,
                ),
                compute_threshold_probability(
                    t2m_vals,
                    event_id="heat_stress_35c",
                    threshold=35.0,
                    unit="degC",
                    event_definition=EVENT_THRESHOLDS["heat_stress_35c"]["definition"],
                    source_ensemble="ecmwf-ifs-ens-0p25",
                    init_time_utc=selected_cycle.isoformat(),
                    valid_time_utc=valid_dt.isoformat(),
                    accumulation_hours=0,
                ),
            ],
        }

    job_id = f"fcst-job-ecmwf-ifs-ens-{ymd}-{hh}z-{uuid.uuid4().hex[:6]}"
    persisted_counts = {"members_persisted": 0, "summaries_persisted": 0, "probabilities_persisted": 0}
    if persist_to_db and artifact_uri:
        persisted_counts = persist_ensemble_cycle_results(
            job_id=job_id,
            provider_id="ecmwf-open-data",
            model_id="ecmwf-ifs-ens-0p25",
            model_version=f"{ymd}_{hh}z",
            init_time_utc=selected_cycle,
            lead_hours=step_hours,
            valid_time_utc=valid_dt,
            artifact_uri=artifact_uri,
            artifact_sha256=sha256,
            member_rows=decoded["member_rows"],
            station_summaries=station_summaries,
        )

    return {
        "status": "COMPLETED",
        "job_id": job_id,
        "provider_id": "ecmwf-open-data",
        "model_id": "ecmwf-ifs-ens-0p25",
        "stream": "enfo",
        "forecast_type": "pf",
        "init_time_utc": selected_cycle.isoformat(),
        "valid_time_utc": valid_dt.isoformat(),
        "step_hours": step_hours,
        "params_requested": list(params),
        "messages_fetched": messages_fetched or len(decoded["member_rows"]) // max(1, len(stations)),
        "expected_bytes": expected_bytes,
        "byte_size": len(grib_bytes),
        "reused_archive": reused_archive,
        "artifact_uri": artifact_uri,
        "artifact_sha256": sha256,
        "eccodes_available": True,
        "member_count": decoded["member_count"],
        "member_ids_sample": decoded["member_ids"][:10],
        "params_seen": decoded["params_seen"],
        "step_types": decoded.get("step_types", {}),
        "persistence": persisted_counts,
        "stations": station_summaries,
    }


def list_persisted_ensemble_cycles(*, model_id: str = "ecmwf-ifs-ens-0p25", limit: int = 30) -> list[dict[str, Any]]:
    """Return distinct persisted ensemble initialization cycles with completeness & artifact metadata."""
    if not db.is_db_configured():
        return []
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            return conn.fetch_all(
                """
                SELECT model_id,
                       init_time_utc::text AS init_time_utc,
                       min(valid_time_utc)::text AS valid_time_utc,
                       count(DISTINCT location_key) AS stations_covered,
                       count(DISTINCT variable) AS variables_covered,
                       min(member_count_valid) AS min_valid_members,
                       max(member_count_valid) AS max_valid_members,
                       round(avg(data_completeness_pct)::numeric, 2) AS avg_completeness_pct,
                       max(artifact_uri) AS artifact_uri,
                       max(artifact_sha256) AS artifact_sha256,
                       max(persisted_at_utc)::text AS last_persisted_utc
                FROM ensemble_forecast_summaries
                WHERE model_id = %s
                GROUP BY model_id, init_time_utc
                ORDER BY init_time_utc DESC
                LIMIT %s
                """,
                (model_id, limit),
            )
    except Exception:
        return []


def get_persisted_ensemble_members(
    *,
    model_id: str = "ecmwf-ifs-ens-0p25",
    location_key: str = "bengaluru",
    variable: str = "t2m",
    init_time_utc: str | None = None,
    limit: int = 100,
) -> dict[str, Any]:
    """Retrieve persisted individual ensemble members from Neon Postgres."""
    if not db.is_db_configured():
        return {"model_id": model_id, "location_key": location_key, "variable": variable, "members": [], "count": 0}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            where = ["model_id = %s", "location_key = %s", "variable = %s"]
            params: list[Any] = [model_id, location_key, variable]
            if init_time_utc:
                where.append("init_time_utc = %s")
                params.append(init_time_utc)
            params.append(limit)
            rows = conn.fetch_all(
                f"""
                SELECT provider_id, model_id, model_version, stream, forecast_type,
                       init_time_utc::text AS init_time_utc, lead_hours, valid_time_utc::text AS valid_time_utc,
                       member_number, member_type, station_id, location_key, lat, lon,
                       grid_lat, grid_lon, grid_distance_km, variable, source_param,
                       value, native_value, native_unit, unit, step_type,
                       accumulation_start_step, accumulation_end_step, accumulation_hours,
                       artifact_uri, artifact_sha256, decoder_version, persisted_at_utc::text AS persisted_at_utc
                FROM ensemble_member_forecasts
                WHERE {' AND '.join(where)}
                ORDER BY init_time_utc DESC, member_number ASC
                LIMIT %s
                """,
                tuple(params),
            )
            return {"model_id": model_id, "location_key": location_key, "variable": variable, "members": rows, "count": len(rows)}
    except Exception:
        return {"model_id": model_id, "location_key": location_key, "variable": variable, "members": [], "count": 0}


def get_persisted_ensemble_summaries(
    *,
    model_id: str = "ecmwf-ifs-ens-0p25",
    location_key: str = "all",
    variable: str = "t2m",
    limit: int = 100,
) -> dict[str, Any]:
    """Retrieve persisted ensemble summaries and threshold probabilities."""
    if not db.is_db_configured():
        return {"summaries": [], "probabilities": [], "cycles": []}
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            s_where = ["model_id = %s", "variable = %s"]
            s_params: list[Any] = [model_id, variable]
            p_where = ["model_id = %s", "variable = %s"]
            p_params: list[Any] = [model_id, variable]
            if location_key != "all":
                s_where.append("location_key = %s")
                s_params.append(location_key)
                p_where.append("location_key = %s")
                p_params.append(location_key)
            s_params.append(limit)
            p_params.append(limit)

            summaries = conn.fetch_all(
                f"""
                SELECT provider_id, model_id, stream, init_time_utc::text AS init_time_utc,
                       lead_hours, valid_time_utc::text AS valid_time_utc, location_key, station_id,
                       variable, unit, accumulation_hours, member_count_expected, member_count_valid,
                       missing_member_count, data_completeness_pct, status, mean_value, median_value,
                       std_dev, spread, iqr, min_value, max_value, p10, p25, p50, p75, p90,
                       quantile_method, std_method, artifact_uri, artifact_sha256,
                       persisted_at_utc::text AS persisted_at_utc
                FROM ensemble_forecast_summaries
                WHERE {' AND '.join(s_where)}
                ORDER BY init_time_utc DESC, location_key ASC
                LIMIT %s
                """,
                tuple(s_params),
            )
            probs = conn.fetch_all(
                f"""
                SELECT provider_id, model_id, init_time_utc::text AS init_time_utc,
                       lead_hours, valid_time_utc::text AS valid_time_utc, location_key, station_id,
                       variable, event_id, event_definition, threshold, unit, accumulation_hours,
                       probability, exceeding_members, member_count_expected, member_count_valid,
                       status, calculation_method, calibration_version, artifact_uri, artifact_sha256
                FROM ensemble_threshold_probabilities
                WHERE {' AND '.join(p_where)}
                ORDER BY init_time_utc DESC, location_key ASC
                LIMIT %s
                """,
                tuple(p_params),
            )
            return {
                "summaries": summaries,
                "probabilities": probs,
                "cycles": list_persisted_ensemble_cycles(model_id=model_id, limit=30),
            }
    except Exception:
        return {"summaries": [], "probabilities": [], "cycles": []}


def verify_persisted_ensemble_cycles(*, model_id: str = "ecmwf-ifs-ens-0p25") -> dict[str, Any]:
    """Run valid-time-gated probabilistic verification against quality-accepted observations.

    Never scores forecasts before valid_time_utc has passed and compatible observations exist.
    """
    if not db.is_db_configured():
        return {"status": "DB_UNCONFIGURED", "records_updated": 0}

    now = datetime.now(timezone.utc)
    updated = 0
    with db._acquire_connection(apply_rls=False) as conn:
        probs = conn.fetch_all(
            """
            SELECT p.*, s.mean_value, s.spread
            FROM ensemble_threshold_probabilities p
            JOIN ensemble_forecast_summaries s
              ON s.provider_id = p.provider_id
             AND s.model_id = p.model_id
             AND s.init_time_utc = p.init_time_utc
             AND s.lead_hours = p.lead_hours
             AND s.location_key = p.location_key
             AND s.variable = p.variable
            WHERE p.model_id = %s
            ORDER BY p.init_time_utc DESC
            """,
            (model_id,),
        )
        raw = getattr(conn, "_conn", conn)
        with raw.cursor() as cur:
            for p in probs:
                vtime = p["valid_time_utc"]
                if isinstance(vtime, str):
                    vtime = datetime.fromisoformat(vtime.replace("Z", "+00:00"))
                if vtime.tzinfo is None:
                    vtime = vtime.replace(tzinfo=timezone.utc)

                lifecycle = "AWAITING_VALID_TIME"
                obs_val = None
                obs_event = None
                obs_source = None
                obs_time = None
                brier = None
                crps = None
                excl_reason = None

                if vtime > now:
                    lifecycle = "AWAITING_VALID_TIME"
                    excl_reason = f"Forecast valid_time_utc ({vtime.isoformat()}) is in the future."
                elif p["variable"] == "t2m":
                    loc_aliases = ["delhi", "new_delhi"] if p["location_key"] in ("delhi", "new_delhi") else [p["location_key"]]
                    obs_row = conn.fetch_one(
                        """
                        SELECT provider_id, value, observed_at_utc
                        FROM weather_observations
                        WHERE location_key = ANY(%s)
                          AND variable = 't2m'
                          AND quality_flag = 'valid'
                          AND reporting_interval = 'UTC_INSTANT_SYNOP'
                          AND observed_at_utc BETWEEN %s AND %s
                        ORDER BY abs(EXTRACT(EPOCH FROM (observed_at_utc - %s))) ASC
                        LIMIT 1
                        """,
                        (loc_aliases, vtime - timedelta(minutes=60), vtime + timedelta(minutes=60), vtime),
                    )
                    if not obs_row or obs_row.get("value") is None:
                        lifecycle = "AWAITING_OBSERVATION"
                        excl_reason = "No quality-accepted UTC_INSTANT_SYNOP observation within +/- 60 min."
                    else:
                        obs_val = float(obs_row["value"])
                        obs_event = 1 if obs_val >= float(p["threshold"]) else 0
                        obs_source = str(obs_row["provider_id"])
                        obs_time = obs_row["observed_at_utc"]
                        brier = compute_brier_score([float(p["probability"])], [obs_event])
                        mem_rows = conn.fetch_all(
                            """
                            SELECT value FROM ensemble_member_forecasts
                            WHERE model_id = %s AND init_time_utc = %s AND lead_hours = %s
                              AND location_key = %s AND variable = %s AND value IS NOT NULL
                            """,
                            (p["model_id"], p["init_time_utc"], p["lead_hours"], p["location_key"], p["variable"]),
                        )
                        m_vals = [float(mr["value"]) for mr in mem_rows]
                        crps = compute_ensemble_crps(m_vals, obs_val)
                        lifecycle = "VERIFIED"
                else:
                    lifecycle = "AWAITING_OBSERVATION"
                    excl_reason = "No compatible 24h accumulated precipitation observation available for valid window."

                cur.execute(
                    """
                    INSERT INTO ensemble_verification_records (
                        provider_id, model_id, init_time_utc, lead_hours, valid_time_utc,
                        location_key, station_id, variable, event_id, threshold, unit,
                        lifecycle_state, forecast_probability, ensemble_mean, ensemble_spread,
                        member_count_valid, observed_value, observed_event, observation_source,
                        observation_time_utc, brier_score, crps, exclusion_reason, verified_at_utc
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
                    ON CONFLICT (provider_id, model_id, init_time_utc, lead_hours, location_key, variable, event_id)
                    DO UPDATE SET
                        lifecycle_state = EXCLUDED.lifecycle_state,
                        forecast_probability = EXCLUDED.forecast_probability,
                        ensemble_mean = EXCLUDED.ensemble_mean,
                        ensemble_spread = EXCLUDED.ensemble_spread,
                        member_count_valid = EXCLUDED.member_count_valid,
                        observed_value = EXCLUDED.observed_value,
                        observed_event = EXCLUDED.observed_event,
                        observation_source = EXCLUDED.observation_source,
                        observation_time_utc = EXCLUDED.observation_time_utc,
                        brier_score = EXCLUDED.brier_score,
                        crps = EXCLUDED.crps,
                        exclusion_reason = EXCLUDED.exclusion_reason,
                        verified_at_utc = NOW()
                    """,
                    (
                        p["provider_id"],
                        p["model_id"],
                        p["init_time_utc"],
                        p["lead_hours"],
                        p["valid_time_utc"],
                        p["location_key"],
                        p["station_id"],
                        p["variable"],
                        p["event_id"],
                        p["threshold"],
                        p["unit"],
                        lifecycle,
                        p["probability"],
                        p["mean_value"],
                        p["spread"],
                        p["member_count_valid"],
                        obs_val,
                        obs_event,
                        obs_source,
                        obs_time,
                        brier,
                        crps,
                        excl_reason,
                    ),
                )
                updated += 1
        raw.commit()
    return {"status": "COMPLETED", "records_updated": updated}


def get_probabilistic_verification_report(
    *,
    model_id: str = "ecmwf-ifs-ens-0p25",
    variable: str = "t2m",
    location_key: str = "all",
) -> dict[str, Any]:
    """Return probabilistic verification metrics (Brier, CRPS, lifecycle counts, sufficiency) from Postgres."""
    rows: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                where = ["model_id = %s", "variable = %s"]
                params: list[Any] = [model_id, variable]
                if location_key != "all":
                    where.append("location_key = %s")
                    params.append(location_key)
                rows = conn.fetch_all(
                    f"""
                    SELECT * FROM ensemble_verification_records
                    WHERE {' AND '.join(where)}
                    ORDER BY valid_time_utc DESC, location_key ASC
                    """,
                    tuple(params),
                )
        except Exception:
            rows = []

    lifecycle_counts: dict[str, int] = defaultdict(int)
    verified = []
    for r in rows:
        lifecycle_counts[str(r["lifecycle_state"])] += 1
        if r["lifecycle_state"] == "VERIFIED":
            verified.append(r)

    unique_cycles = len({str(r["init_time_utc"]) for r in verified})
    unique_stations = len({str(r["location_key"]) for r in verified})
    event_count = sum(1 for r in verified if int(r.get("observed_event") or 0) == 1)
    non_event_count = sum(1 for r in verified if int(r.get("observed_event") or 0) == 0)

    sufficient = len(verified) >= 120 and unique_cycles >= 30
    brier_mean = (
        round(sum(float(r["brier_score"]) for r in verified if r.get("brier_score") is not None) / len(verified), 5)
        if sufficient
        else None
    )
    crps_vals = [float(r["crps"]) for r in verified if r.get("crps") is not None]
    crps_mean = round(sum(crps_vals) / len(crps_vals), 5) if (sufficient and crps_vals) else None

    return {
        "model_id": model_id,
        "variable": variable,
        "location_key": location_key,
        "sufficiency_state": "VERIFIED" if sufficient else "INSUFFICIENT_SAMPLES",
        "calibration_status": "ELIGIBLE" if sufficient else "DEFERRED",
        "reason": (
            None
            if sufficient
            else f"Verified pairs={len(verified)} (need >=120), unique_init_cycles={unique_cycles} (need >=30); Brier/CRPS/calibration suppressed until sample sufficiency is met."
        ),
        "total_records": len(rows),
        "lifecycle_counts": dict(lifecycle_counts),
        "lifecycle_gates": {
            "forecasts_ingested": len(rows) > 0,
            "forecasts_persisted": len(rows) > 0,
            "reached_valid_time": (len(rows) - lifecycle_counts.get("AWAITING_VALID_TIME", 0)) > 0,
            "observations_available": len(verified) > 0,
            "matches_verified": len(verified),
            "min_sample_met": sufficient,
            "metric_eligible": sufficient,
            "calibration_status": "ELIGIBLE" if sufficient else "DEFERRED",
        },
        "verified_pairs": len(verified),
        "unique_init_cycles": unique_cycles,
        "unique_stations": unique_stations,
        "event_count": event_count,
        "non_event_count": non_event_count,
        "brier_score": brier_mean,
        "crps": crps_mean,
        "crps_method": "standard_empirical_finite_ensemble",
        "records": rows[:50],
    }


def reconstruct_ens_24h_tp_members(
    member_rows: list[dict[str, Any]],
    observation_rows: list[dict[str, Any]],
    *,
    expected_members: int = ECMWF_IFS_ENS_EXPECTED_MEMBERS,
) -> dict[str, Any]:
    """Reconstruct exact [init+3h, init+27h] (03Z->03Z) 24h precipitation per perturbed ENS member.

    Strictly separates perturbed ('pf') from control ('cf'), never counts members as independent
    cycles, rejects duplicate/incomplete member pairs or negative derived accumulation, and matches
    only against SYNOPTIC_24H_PERIOD_VERIFIED 03:00 UTC observations (excluding TRACE).
    """
    rejected: dict[str, int] = {}

    def _rej(reason: str) -> None:
        rejected[reason] = rejected.get(reason, 0) + 1

    obs_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for ob in observation_rows:
        if ob.get("variable") != "tp":
            continue
        prov = ob.get("provenance") if isinstance(ob.get("provenance"), dict) else {}
        if prov.get("precip_classification") == "TRACE_PRECIPITATION":
            _rej("TRACE_PRECIPITATION_EXCLUDED")
            continue
        if str(ob.get("reporting_interval") or "") != "SYNOPTIC_24H_PERIOD_VERIFIED":
            _rej("SOURCE_INTERVAL_UNVERIFIED")
            continue
        if str(ob.get("quality_flag") or "").lower() != "valid" or ob.get("value") is None:
            _rej("QUALITY_REJECTED")
            continue
        obs_end = str(ob.get("observed_at_utc") or "").replace(" ", "T")
        if not obs_end.endswith("03:00:00+00:00") and not obs_end.endswith("03:00:00+00"):
            _rej("TEMPORAL_MISMATCH")
            continue
        loc = str(ob.get("location_key") or "")
        if loc:
            obs_by_key[(loc, obs_end[:19])] = ob

    # Group by (init_dt, location_key) -> member_number -> {end_step: row}
    grouped: dict[tuple[datetime, str], dict[int, dict[int, dict[str, Any]]]] = defaultdict(lambda: defaultdict(dict))
    for r in member_rows:
        if r.get("variable") != "tp":
            continue
        if str(r.get("forecast_type") or "") != "pf" or str(r.get("member_type") or "") != "perturbed":
            _rej("NON_PERTURBED_EXCLUDED")
            continue
        m_num = int(r.get("member_number") or 0)
        if m_num <= 0:
            _rej("NON_PERTURBED_EXCLUDED")
            continue
        init_raw = r.get("init_time_utc")
        if isinstance(init_raw, datetime):
            init_dt = init_raw.astimezone(timezone.utc) if init_raw.tzinfo else init_raw.replace(tzinfo=timezone.utc)
        else:
            init_dt = datetime.fromisoformat(str(init_raw).replace("Z", "+00:00").replace(" ", "T"))
            if init_dt.tzinfo is None:
                init_dt = init_dt.replace(tzinfo=timezone.utc)
        if init_dt.hour != 0:
            _rej("NON_00Z_CYCLE_EXCLUDED")
            continue
        loc = str(r.get("location_key") or "")
        if not loc:
            continue
        s_step = int(r.get("accumulation_start_step") if r.get("accumulation_start_step") is not None else -1)
        e_step = int(r.get("accumulation_end_step") if r.get("accumulation_end_step") is not None else -1)
        if s_step != 0 or e_step not in (3, 27):
            continue
        if e_step in grouped[(init_dt, loc)][m_num]:
            _rej("DUPLICATE_MEMBER_STEP")
            continue
        grouped[(init_dt, loc)][m_num][e_step] = r

    matched_pairs: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)

    for (init_dt, loc), mem_steps in sorted(grouped.items()):
        reconstructed_members: dict[int, float] = {}
        for m_num, steps in mem_steps.items():
            if 3 not in steps or 27 not in steps:
                _rej("MISSING_MEMBER_STEP")
                continue
            v3 = steps[3].get("value")
            v27 = steps[27].get("value")
            if v3 is None or v27 is None:
                _rej("MISSING_MEMBER_VALUE")
                continue
            diff = float(v27) - float(v3)
            if -1e-4 <= diff < 0.0:
                diff = 0.0
            elif diff < -1e-4:
                _rej("NEGATIVE_DERIVED_PRECIPITATION")
                continue
            reconstructed_members[m_num] = round(diff, 4)

        if not reconstructed_members:
            _rej("ACCUMULATION_WINDOW_INCOMPLETE")
            continue

        obs_end_dt = init_dt + timedelta(hours=27)
        obs_end_prefix = obs_end_dt.strftime("%Y-%m-%dT%H:%M:%S")
        ob = obs_by_key.get((loc, obs_end_prefix))
        if not ob:
            _rej("AWAITING_VALID_TIME" if obs_end_dt > now_utc else "AWAITING_OBSERVATION")
            continue

        stats = compute_ensemble_statistics(
            reconstructed_members,
            expected_members=expected_members,
            variable="tp",
            unit="mm",
        )
        fc_mean = float(stats["mean"])
        obs_val = float(ob["value"])
        matched_pairs.append(
            {
                "model_id": "ecmwf-ifs-ens-0p25",
                "location_key": loc,
                "station_id": ob["station_id"],
                "init_time_utc": init_dt.isoformat(),
                "interval_start_utc": (init_dt + timedelta(hours=3)).isoformat(),
                "interval_end_utc": obs_end_dt.isoformat(),
                "ensemble_mean_mm": round(fc_mean, 3),
                "ensemble_spread_mm": stats["spread"],
                "member_count_valid": stats["member_count_valid"],
                "member_count_expected": expected_members,
                "observed_value_mm": round(obs_val, 3),
                "error_mm": round(fc_mean - obs_val, 3),
            }
        )

    n = len(matched_pairs)
    unique_cycles = len({p["init_time_utc"] for p in matched_pairs})
    sufficient = n >= 120 and unique_cycles >= 30
    errs = [p["error_mm"] for p in matched_pairs]
    mae = round(sum(abs(e) for e in errs) / n, 3) if n > 0 else None
    rmse = round(math.sqrt(sum(e * e for e in errs) / n), 3) if n > 0 else None
    bias = round(sum(errs) / n, 3) if n > 0 else None

    return {
        "model_id": "ecmwf-ifs-ens-0p25",
        "variable": "tp",
        "interval_semantics": "24h_0300UTC_to_0300UTC",
        "verified_pairs": n,
        "unique_init_cycles": unique_cycles,
        "sufficiency_state": "VERIFIED" if sufficient else "INSUFFICIENT_SAMPLES",
        "calibration_status": "ELIGIBLE" if sufficient else "DEFERRED",
        "ensemble_mean_mae": mae,
        "ensemble_mean_rmse": rmse,
        "ensemble_mean_bias": bias,
        "rejected_breakdown": rejected,
        "matched_pairs": matched_pairs,
    }


def verify_ens_24h_precipitation_cycles() -> dict[str, Any]:
    """Query persisted ECMWF IFS ENS f003/f027 tp members and WMO SYNOP 03Z observations."""
    if not db.is_db_configured():
        return reconstruct_ens_24h_tp_members([], [])
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            mem_rows = conn.fetch_all(
                """
                SELECT model_id, forecast_type, member_type, member_number,
                       init_time_utc::text AS init_time_utc, lead_hours,
                       location_key, station_id, variable, value, unit,
                       accumulation_start_step, accumulation_end_step
                FROM ensemble_member_forecasts
                WHERE model_id = 'ecmwf-ifs-ens-0p25' AND variable = 'tp'
                  AND lead_hours IN (3, 27)
                ORDER BY init_time_utc DESC, member_number ASC
                """
            )
            obs_rows = conn.fetch_all(
                """
                SELECT provider_id, station_id, location_key,
                       observed_at_utc::text AS observed_at_utc,
                       variable, value, unit, quality_flag, reporting_interval, provenance
                FROM weather_observations
                WHERE variable = 'tp' AND provider_id = 'wmo-synop-ogimet'
                ORDER BY observed_at_utc DESC
                """
            )
        return reconstruct_ens_24h_tp_members(mem_rows, obs_rows)
    except Exception:
        return reconstruct_ens_24h_tp_members([], [])
