"""Phase 8.7 & 8.8 Automated Forecast-Observation Matching & Archive Coverage Engine.

Connects archived forecast_point_series with harmonized weather_observations:
- Enforces single-cycle independence (no duplicate cycle inflation)
- Rejects UNKNOWN_REPORTING_INTERVAL, MULTI_DAY_ACCUMULATION, variable/unit mismatches,
  and incompatible rainfall accumulation periods
- Computes Phase 8 trust states (COLLECTING_FORECASTS, WAITING_FOR_OBSERVATIONS,
  INSUFFICIENT_DATA, PROVISIONAL_VERIFICATION, VERIFIED, INVALID_MATCHES)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.phase8_contracts import ObservationReportingInterval, Phase8TrustState
from backend.verification_pathways import verify_point_to_point

ELIGIBLE_DAILY_INTERVALS = {
    ObservationReportingInterval.UTC_CALENDAR_DAY.value,
    ObservationReportingInterval.LOCAL_STANDARD_DAY.value,
    ObservationReportingInterval.LOCAL_CLIMATOLOGICAL_DAY.value,
    ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value,
    ObservationReportingInterval.SSOD_V2_INTERVAL_VERIFIED.value,
}

ELIGIBLE_INSTANT_INTERVALS = {
    ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
}


def _normalize_utc_hour(ts: Any) -> str | None:
    """Normalize a datetime or timestamp string to exact UTC top-of-hour ISO string."""
    if ts is None:
        return None
    if isinstance(ts, datetime):
        dt = ts if ts.tzinfo is not None else ts.replace(tzinfo=timezone.utc)
    else:
        s = str(ts).strip().replace("Z", "+00:00").replace(" ", "T")
        if s.endswith("+00"):
            s += ":00"
        try:
            dt = datetime.fromisoformat(s)
        except ValueError:
            return None
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    dt_utc = dt.astimezone(timezone.utc)
    if dt_utc.minute != 0:
        return None
    return dt_utc.strftime("%Y-%m-%dT%H:00:00+00:00")


def match_instant_synop_records(
    forecast_rows: list[dict[str, Any]],
    observation_rows: list[dict[str, Any]],
    *,
    model_id: str,
    variable: str = "t2m",
    lead_hours: int | None = None,
    primary_cycle_only: bool = True,
    primary_cycle: str = "00z",
) -> dict[str, Any]:
    """Match instantaneous forecast points (e.g. GFS/ECMWF t2m) with UTC_INSTANT_SYNOP METARs."""
    obs_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    duplicate_observations_detected = 0
    for ob in observation_rows:
        if ob.get("variable") != variable:
            continue
        hour_iso = _normalize_utc_hour(ob.get("observed_at_utc") or ob.get("valid_time_utc"))
        if not hour_iso:
            continue
        loc_or_st = str(ob.get("location_key") or ob.get("station_id") or "")
        if not loc_or_st:
            continue
        obs_key = (loc_or_st, hour_iso)
        if obs_key in obs_by_key:
            duplicate_observations_detected += 1
            prev = obs_by_key[obs_key]
            # Prefer valid & higher maturity (FINALIZED > PROVISIONAL) deterministically
            prev_rank = (1 if str(prev.get("quality_flag", "")).lower() == "valid" else 0, 1 if str(prev.get("maturity_status", "")).upper() == "FINALIZED" else 0)
            cur_rank = (1 if str(ob.get("quality_flag", "")).lower() == "valid" else 0, 1 if str(ob.get("maturity_status", "")).upper() == "FINALIZED" else 0)
            if cur_rank <= prev_rank:
                continue
        obs_by_key[obs_key] = ob

    seen_independent: set[tuple[str, str]] = set()
    candidate_pairs: list[dict[str, Any]] = []
    rejected_reasons: dict[str, int] = {}

    def _reject(reason: str) -> None:
        rejected_reasons[reason] = rejected_reasons.get(reason, 0) + 1

    for fc in forecast_rows:
        if fc.get("model_id") != model_id or fc.get("variable") != variable:
            continue
        if lead_hours is not None and int(fc.get("lead_hours", -1)) != lead_hours:
            continue
        if primary_cycle_only and fc.get("cycle_label") != primary_cycle:
            _reject("NON_PRIMARY_CYCLE_EXCLUDED")
            continue

        hour_iso = _normalize_utc_hour(fc.get("valid_time_utc"))
        if not hour_iso:
            _reject("TEMPORAL_MISMATCH")
            continue
        loc_or_st = str(fc.get("location_key") or fc.get("station_id") or "")
        indep_key = (loc_or_st, hour_iso)
        if indep_key in seen_independent:
            _reject("DUPLICATE_CYCLE_SAMPLE_EXCLUDED")
            continue

        ob = obs_by_key.get(indep_key)
        if not ob:
            v_dt = datetime.fromisoformat(hour_iso)
            _reject("AWAITING_VALID_TIME" if v_dt > datetime.now(timezone.utc) else "AWAITING_OBSERVATION")
            continue

        rep_int = ob.get("reporting_interval") or ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL.value
        if rep_int not in ELIGIBLE_INSTANT_INTERVALS:
            _reject("INCOMPATIBLE_INSTANT_REPORTING_INTERVAL")
            continue

        if str(ob.get("unit") or "").lower() != str(fc.get("unit") or "").lower():
            _reject("UNIT_MISMATCH")
            continue

        if float(fc.get("grid_distance_km", 0.0)) > 35.0:
            _reject("SPATIAL_MISMATCH")
            continue

        if str(ob.get("quality_flag", "")).lower() != "valid":
            _reject("QUALITY_REJECTED")
            continue

        seen_independent.add(indep_key)
        candidate_pairs.append(
            {
                "station_id": ob.get("station_id", fc["station_id"]),
                "location_key": loc_or_st,
                "run_id": str(fc.get("run_id") or fc.get("init_time_utc") or ""),
                "init_time_utc": str(fc.get("init_time_utc") or fc.get("run_id") or ""),
                "lead_hours": int(fc.get("lead_hours", 0)),
                "valid_date": hour_iso[:10],
                "valid_time_utc": hour_iso,
                "observation_temporal_class": ob.get("temporal_class", TemporalClass.OBSERVATION.value),
                "obs_variable": ob["variable"],
                "fcst_variable": fc["variable"],
                "obs_unit": ob["unit"],
                "fcst_unit": fc["unit"],
                "quality_flag": ob.get("quality_flag", QualityFlag.VALID.value),
                "forecast_value": fc["value"],
                "observed_value": ob["value"],
                "distance_km": float(fc.get("grid_distance_km", 0.0)),
                "elevation_diff_m": 0.0,
                "maturity_status": ob.get("maturity_status", "PROVISIONAL"),
            }
        )

    ver_res = verify_point_to_point(
        candidate_pairs,
        model_id=model_id,
        forecast_source=next((r["provider_id"] for r in forecast_rows if r.get("model_id") == model_id), "noaa-gfs"),
        observation_source="noaa-awc-metar",
        variable=variable,
        lead_hours=lead_hours if lead_hours is not None else -1,
    )

    if not forecast_rows:
        trust_state = Phase8TrustState.COLLECTING_FORECASTS.value
    elif not observation_rows:
        trust_state = Phase8TrustState.WAITING_FOR_OBSERVATIONS.value
    elif ver_res["matched_samples"] < 20:
        trust_state = Phase8TrustState.INSUFFICIENT_DATA.value
    else:
        any_prov = any(p.get("maturity_status") == "PROVISIONAL" for p in candidate_pairs)
        trust_state = (
            Phase8TrustState.PROVISIONAL_VERIFICATION.value
            if any_prov
            else Phase8TrustState.VERIFIED.value
        )

    # Filter accepted pairs for per-lead, per-station, and independence breakdowns
    accepted_pairs = [
        p for p in candidate_pairs
        if float(p.get("distance_km", 0.0)) <= 35.0 and str(p.get("quality_flag", "")).lower() == "valid"
    ]
    per_lead: dict[str, dict[str, Any]] = {}
    lead_groups: dict[int, list[dict[str, Any]]] = {}
    station_groups: dict[str, list[dict[str, Any]]] = {}
    for p in accepted_pairs:
        lead_groups.setdefault(int(p["lead_hours"]), []).append(p)
        station_groups.setdefault(str(p["station_id"]), []).append(p)

    import math as _math

    def _group_stats(items: list[dict[str, Any]]) -> dict[str, Any]:
        diffs = [float(x["forecast_value"]) - float(x["observed_value"]) for x in items]
        n = len(diffs)
        return {
            "matched_samples": n,
            "mae": round(sum(abs(d) for d in diffs) / n, 4),
            "rmse": round(_math.sqrt(sum(d * d for d in diffs) / n), 4),
            "bias": round(sum(diffs) / n, 4),
        }

    for lh, items in sorted(lead_groups.items()):
        per_lead[f"{lh}h"] = {"lead_hours": lh, **_group_stats(items)}

    per_station: dict[str, dict[str, Any]] = {}
    for st_id, items in sorted(station_groups.items()):
        per_station[st_id] = {
            "station_id": st_id,
            "location_key": items[0]["location_key"],
            **_group_stats(items),
        }

    distinct_ts = len({p["valid_time_utc"] for p in accepted_pairs})
    distinct_runs = len({p["run_id"] for p in accepted_pairs if p.get("run_id")})
    distinct_st = len({p["station_id"] for p in accepted_pairs})

    ver_res["trust_state"] = trust_state
    ver_res["query_semantics"] = "all_leads_pooled" if lead_hours is None else f"single_lead_{lead_hours}h"
    if lead_hours is None:
        ver_res["lead_mixing_warning"] = "Pooled across multiple forecast leads; inspect per_lead for lead-specific skill."
    ver_res["ci_target"] = "mae"
    if isinstance(ver_res.get("confidence_intervals"), dict) and (distinct_ts < 10 or distinct_runs < 5):
        ver_res["confidence_intervals"] = {
            **ver_res["confidence_intervals"],
            "reliability": "EXPLORATORY_CLUSTER_LIMITED",
            "effective_clusters": {
                "valid_timestamps": distinct_ts,
                "runs": distinct_runs,
                "stations": distinct_st,
            },
            "warning": (
                f"Small cluster count ({distinct_ts} valid timestamps, {distinct_runs} runs across {distinct_st} stations); "
                "moving-block bootstrap CI understates spatiotemporal and multi-lead dependence and is exploratory only."
            ),
        }
    ver_res["per_lead"] = per_lead
    ver_res["per_station"] = per_station
    ver_res["independence_audit"] = {
        "distinct_stations": distinct_st,
        "distinct_valid_timestamps": distinct_ts,
        "distinct_runs": distinct_runs,
        "distinct_valid_days": len({p["valid_date"] for p in accepted_pairs}),
        "matches_per_station": {k: len(v) for k, v in sorted(station_groups.items())},
        "matches_per_lead": {f"{k}h": len(v) for k, v in sorted(lead_groups.items())},
    }
    ver_res["rejected_breakdown"] = rejected_reasons
    ver_res["excluded_counts"] = rejected_reasons
    ver_res["forecast_points_available"] = len(forecast_rows)
    ver_res["observation_points_available"] = len(observation_rows)
    ver_res["duplicate_observations_detected"] = duplicate_observations_detected
    ver_res["primary_cycle_used"] = primary_cycle
    ver_res["matched_pairs"] = accepted_pairs
    ver_res["matched_pairs_sample"] = candidate_pairs[:25]
    return ver_res


def match_forecast_and_observation_records(
    forecast_rows: list[dict[str, Any]],
    observation_rows: list[dict[str, Any]],
    *,
    model_id: str,
    variable: str,
    lead_hours: int,
    primary_cycle_only: bool = True,
    primary_cycle: str = "00z",
) -> dict[str, Any]:
    """Match archived forecast_point_series with harmonized weather_observations."""
    obs_by_key: dict[tuple[str, str], dict[str, Any]] = {}
    for ob in observation_rows:
        if ob.get("variable") != variable:
            continue
        vdate = str(ob.get("valid_date") or str(ob.get("observed_at_utc", ""))[:10])
        obs_by_key[(ob["station_id"], vdate)] = ob

    seen_independent: set[tuple[str, str]] = set()
    candidate_pairs: list[dict[str, Any]] = []
    rejected_reasons: dict[str, int] = {}

    def _reject(reason: str) -> None:
        rejected_reasons[reason] = rejected_reasons.get(reason, 0) + 1

    for fc in forecast_rows:
        if fc.get("model_id") != model_id or fc.get("variable") != variable or int(fc.get("lead_hours", -1)) != lead_hours:
            continue
        if primary_cycle_only and fc.get("cycle_label") != primary_cycle:
            _reject("NON_PRIMARY_CYCLE_EXCLUDED")
            continue

        vdate = str(fc.get("valid_time_utc", ""))[:10]
        indep_key = (fc["station_id"], vdate)
        if indep_key in seen_independent:
            _reject("DUPLICATE_CYCLE_SAMPLE_EXCLUDED")
            continue

        ob = obs_by_key.get(indep_key)
        if not ob:
            continue

        rep_int = ob.get("reporting_interval") or ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL.value
        if rep_int == ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value:
            _reject("SOURCE_INTERVAL_UNVERIFIED")
            continue
        if rep_int == ObservationReportingInterval.PARTIAL_DAY_ACCUMULATION.value:
            _reject("PARTIAL_DAY_ACCUMULATION_REJECTED")
            continue
        if rep_int == ObservationReportingInterval.MULTI_DAY_ACCUMULATION.value:
            _reject("MULTI_DAY_ACCUMULATION_REJECTED")
            continue
        if rep_int == ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL.value or rep_int not in ELIGIBLE_DAILY_INTERVALS:
            _reject("UNKNOWN_REPORTING_INTERVAL")
            continue

        if variable == "tp":
            acc_h = fc.get("accumulation_hours")
            if acc_h is not None and int(acc_h) != 24:
                _reject("INCOMPATIBLE_RAINFALL_ACCUMULATION")
                continue

        seen_independent.add(indep_key)
        candidate_pairs.append(
            {
                "station_id": fc["station_id"],
                "valid_date": vdate,
                "observation_temporal_class": ob.get("temporal_class", TemporalClass.OBSERVATION.value),
                "obs_variable": ob["variable"],
                "fcst_variable": fc["variable"],
                "obs_unit": ob["unit"],
                "fcst_unit": fc["unit"],
                "quality_flag": ob.get("quality_flag", QualityFlag.VALID.value),
                "forecast_value": fc["value"],
                "observed_value": ob["value"],
                "distance_km": float(fc.get("grid_distance_km", 0.0)),
                "elevation_diff_m": 0.0,
                "maturity_status": ob.get("maturity_status", "PROVISIONAL"),
            }
        )

    ver_res = verify_point_to_point(
        candidate_pairs,
        model_id=model_id,
        forecast_source=forecast_rows[0]["provider_id"] if forecast_rows else "noaa-gfs",
        observation_source="noaa-ghcn-daily",
        variable=variable,
        lead_hours=lead_hours,
    )

    # Map to Phase 8 Trust States
    if not forecast_rows:
        trust_state = Phase8TrustState.COLLECTING_FORECASTS.value
    elif not observation_rows:
        trust_state = Phase8TrustState.WAITING_FOR_OBSERVATIONS.value
    elif ver_res["matched_samples"] < 20:
        if rejected_reasons.get("SOURCE_INTERVAL_UNVERIFIED", 0) > 0 and ver_res["matched_samples"] == 0:
            trust_state = Phase8TrustState.SOURCE_INTERVAL_UNVERIFIED.value
        elif rejected_reasons and ver_res["matched_samples"] == 0 and len(candidate_pairs) == 0:
            trust_state = Phase8TrustState.INVALID_MATCHES.value
        else:
            trust_state = Phase8TrustState.INSUFFICIENT_DATA.value
    else:
        any_prov = any(p.get("maturity_status") == "PROVISIONAL" for p in candidate_pairs)
        trust_state = (
            Phase8TrustState.PROVISIONAL_VERIFICATION.value
            if any_prov
            else Phase8TrustState.VERIFIED.value
        )

    ver_res["trust_state"] = trust_state
    ver_res["rejected_breakdown"] = rejected_reasons
    ver_res["forecast_points_available"] = len(forecast_rows)
    ver_res["observation_points_available"] = len(observation_rows)
    return ver_res


def get_forecast_archive_overview() -> dict[str, Any]:
    """Return live archive runs, ingestion jobs, and point-series coverage from Neon."""
    runs: list[dict[str, Any]] = []
    jobs: list[dict[str, Any]] = []
    coverage: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT provider_id, model_id, cycle_label, init_time_utc,
                               spatial_resolution, status, artifact_uri, metadata
                        FROM forecast_runs
                        ORDER BY init_time_utc DESC
                        LIMIT 20
                        """
                    )
                    runs = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        """
                        SELECT job_id, provider_id, model_id, init_time_utc, cycle_label,
                               status, steps_requested, steps_completed, points_persisted,
                               error_category, started_at_utc, completed_at_utc
                        FROM forecast_ingestion_jobs
                        ORDER BY started_at_utc DESC
                        LIMIT 20
                        """
                    )
                    jobs = [dict(r) for r in cur.fetchall()]
                    cur.execute(
                        """
                        SELECT provider_id, model_id, variable, count(*) AS point_count,
                               min(valid_time_utc) AS min_valid_utc,
                               max(valid_time_utc) AS max_valid_utc
                        FROM forecast_point_series
                        GROUP BY 1, 2, 3
                        ORDER BY 1, 3
                        """
                    )
                    coverage = [dict(r) for r in cur.fetchall()]
        except Exception:
            pass
    return {"runs": runs, "jobs": jobs, "coverage": coverage}


def _parse_utc_dt(value: Any) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            return dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        except ValueError:
            return None
    return None


def reconstruct_24h_tp_interval(
    rows: list[dict[str, Any]],
    init_dt: datetime,
    target_start_dt: datetime,
    target_end_dt: datetime,
) -> dict[str, Any]:
    """Reconstruct exact [target_start_dt, target_end_dt] accumulation using GRIB2 interval metadata.

    Rejects missing interval metadata, overlaps, gaps, and negative derived precipitation.
    """
    valid_segments: list[tuple[datetime, datetime, float, int]] = []
    for r in rows:
        if r.get("value") is None:
            continue
        if str(r.get("unit") or "").lower() != "mm":
            return {"ok": False, "reason": "UNIT_MISMATCH"}
        agg = str(r.get("temporal_aggregation") or "").lower()
        if agg and agg != "accumulation":
            return {"ok": False, "reason": "ACCUMULATION_METADATA_MISSING"}
        iv_s = _parse_utc_dt(r.get("valid_interval_start_utc"))
        iv_e = _parse_utc_dt(r.get("valid_interval_end_utc"))
        if iv_s is None or iv_e is None or iv_e <= iv_s:
            continue
        valid_segments.append((iv_s, iv_e, float(r["value"]), int(r.get("lead_hours", -1))))

    if not valid_segments:
        return {"ok": False, "reason": "ACCUMULATION_METADATA_MISSING"}

    # Deduplicate by (iv_s, iv_e), keeping latest lead/entry
    seg_map: dict[tuple[datetime, datetime], tuple[float, int]] = {}
    for iv_s, iv_e, val, lh in valid_segments:
        seg_map[(iv_s, iv_e)] = (val, lh)

    def _finalize(raw_val: float, method: str, used: list[str]) -> dict[str, Any]:
        if -1e-4 <= raw_val < 0.0:
            raw_val = 0.0
        elif raw_val < -1e-4:
            return {"ok": False, "reason": "NEGATIVE_DERIVED_PRECIPITATION"}
        return {
            "ok": True,
            "status": "EXACT_24H_WINDOW_RECONSTRUCTED",
            "value_mm": round(raw_val, 3),
            "method": method,
            "segments_used": used,
        }

    # 1. Direct exact 24h interval [target_start_dt, target_end_dt]
    if (target_start_dt, target_end_dt) in seg_map:
        val, lh = seg_map[(target_start_dt, target_end_dt)]
        return _finalize(val, "direct_24h_interval", [f"f{lh:03d}[{target_start_dt.strftime('%HZ')}->{target_end_dt.strftime('%HZ')}]"])

    # 2. Cumulative subtraction [init_dt, target_end_dt] - [init_dt, target_start_dt]
    if (init_dt, target_end_dt) in seg_map and (init_dt, target_start_dt) in seg_map:
        end_val, end_lh = seg_map[(init_dt, target_end_dt)]
        start_val, start_lh = seg_map[(init_dt, target_start_dt)]
        return _finalize(
            end_val - start_val,
            "cumulative_difference",
            [f"f{end_lh:03d}[0-{end_lh}h]", f"-f{start_lh:03d}[0-{start_lh}h]"],
        )

    # 3. Contiguous non-overlapping stitching from target_start_dt to target_end_dt
    # Also allow an initial partial cumulative difference [init_dt, mid] - [init_dt, target_start_dt]
    # followed by contiguous non-overlapping buckets [mid, ...] -> target_end_dt.
    def _stitch_from(cur: datetime, acc: float, used: list[str], method: str) -> dict[str, Any] | None:
        if cur == target_end_dt:
            return _finalize(acc, method, used)
        candidates = sorted(
            [(iv_e, val, lh) for (iv_s, iv_e), (val, lh) in seg_map.items() if iv_s == cur and iv_e <= target_end_dt],
            key=lambda x: x[0],
            reverse=True,
        )
        for iv_e, val, lh in candidates:
            res = _stitch_from(iv_e, acc + val, used + [f"f{lh:03d}[{cur.strftime('%HZ')}->{iv_e.strftime('%HZ')}]"], method)
            if res is not None:
                return res
        return None

    direct_stitch = _stitch_from(target_start_dt, 0.0, [], "contiguous_segment_stitch")
    if direct_stitch is not None:
        return direct_stitch

    if (init_dt, target_start_dt) in seg_map:
        start_val, start_lh = seg_map[(init_dt, target_start_dt)]
        for (iv_s, iv_e), (mid_val, mid_lh) in sorted(seg_map.items(), key=lambda x: x[0][1]):
            if iv_s == init_dt and target_start_dt < iv_e <= target_end_dt:
                diff = mid_val - start_val
                if diff < -1e-4:
                    return {"ok": False, "reason": "NEGATIVE_DERIVED_PRECIPITATION"}
                res = _stitch_from(
                    iv_e,
                    max(0.0, diff),
                    [f"(f{mid_lh:03d}-f{start_lh:03d})[{target_start_dt.strftime('%HZ')}->{iv_e.strftime('%HZ')}]"],
                    "hybrid_cumulative_plus_contiguous_stitch",
                )
                if res is not None:
                    return res

    return {"ok": False, "reason": "ACCUMULATION_WINDOW_INCOMPLETE"}


def match_24h_precipitation_records(
    forecast_rows: list[dict[str, Any]],
    observation_rows: list[dict[str, Any]],
    *,
    model_id: str,
    max_distance_km: float = 35.0,
) -> dict[str, Any]:
    """Match 24h forecast precipitation strictly against [D-1 03:00Z, D 03:00Z] SYNOPTIC_24H_PERIOD_VERIFIED obs.

    Uses GRIB2 interval metadata (`valid_interval_start_utc`, `valid_interval_end_utc`) via
    `reconstruct_24h_tp_interval` rather than hardcoded lead-hour arithmetic.
    """
    import math as _math
    from datetime import timedelta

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
        rep_int = ob.get("reporting_interval") or ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL.value
        if rep_int != ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value:
            _rej("SOURCE_INTERVAL_UNVERIFIED")
            continue
        if str(ob.get("quality_flag", "")).lower() != "valid" or ob.get("value") is None:
            _rej("QUALITY_REJECTED")
            continue
        if str(ob.get("unit") or "").lower() != "mm":
            _rej("UNIT_MISMATCH")
            continue
        obs_end = _normalize_utc_hour(ob.get("observed_at_utc"))
        if not obs_end or not obs_end.endswith("T03:00:00+00:00"):
            _rej("TEMPORAL_MISMATCH")
            continue
        loc = str(ob.get("location_key") or ob.get("station_id") or "")
        if loc:
            obs_by_key[(loc, obs_end)] = ob

    # Group forecast rows by (init_time_utc, location_key) -> list[row]
    fc_groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for fc in forecast_rows:
        if fc.get("model_id") != model_id or fc.get("variable") != "tp":
            continue
        init_iso = _normalize_utc_hour(fc.get("init_time_utc"))
        loc = str(fc.get("location_key") or fc.get("station_id") or "")
        if not init_iso or not loc:
            _rej("TEMPORAL_MISMATCH")
            continue
        fc_groups.setdefault((init_iso, loc), []).append(fc)

    matched_pairs: list[dict[str, Any]] = []
    reconstruction_methods: dict[str, int] = {}
    now_utc = datetime.now(timezone.utc)

    for (init_iso, loc), group_rows in sorted(fc_groups.items()):
        init_dt = datetime.fromisoformat(init_iso)
        if init_dt.hour != 0:
            _rej("NON_00Z_CYCLE_EXCLUDED")
            continue

        target_start_dt = init_dt + timedelta(hours=3)
        obs_end_dt = init_dt + timedelta(hours=27)
        obs_end_iso = obs_end_dt.strftime("%Y-%m-%dT%H:00:00+00:00")

        sample_row = max(group_rows, key=lambda r: int(r.get("lead_hours", -1)))
        if float(sample_row.get("grid_distance_km", 0.0)) > max_distance_km:
            _rej("SPATIAL_MISMATCH")
            continue

        recon = reconstruct_24h_tp_interval(group_rows, init_dt, target_start_dt, obs_end_dt)
        if not recon.get("ok"):
            _rej(str(recon.get("reason") or "ACCUMULATION_WINDOW_INCOMPLETE"))
            continue

        fc_val = float(recon["value_mm"])
        method = str(recon["method"])
        reconstruction_methods[method] = reconstruction_methods.get(method, 0) + 1

        ob = obs_by_key.get((loc, obs_end_iso))
        if not ob:
            _rej("AWAITING_VALID_TIME" if obs_end_dt > now_utc else "AWAITING_OBSERVATION")
            continue

        matched_pairs.append(
            {
                "model_id": model_id,
                "location_key": loc,
                "station_id": ob["station_id"],
                "init_time_utc": init_iso,
                "interval_start_utc": target_start_dt.strftime("%Y-%m-%dT%H:00:00+00:00"),
                "interval_end_utc": obs_end_iso,
                "forecast_value": round(fc_val, 3),
                "observed_value": round(float(ob["value"]), 3),
                "unit": "mm",
                "reporting_interval": ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value,
                "reconstruction_method": method,
                "segments_used": recon["segments_used"],
                "distance_km": float(sample_row.get("grid_distance_km", 0.0)),
            }
        )

    n = len(matched_pairs)
    init_cycles = len({p["init_time_utc"] for p in matched_pairs})
    stations = len({p["location_key"] for p in matched_pairs})
    if n < 20:
        status = "INSUFFICIENT_SAMPLES"
    elif n < 120 or init_cycles < 30:
        status = "EXPLORATORY"
    else:
        status = "VERIFIED"

    mae = round(sum(abs(p["forecast_value"] - p["observed_value"]) for p in matched_pairs) / n, 3) if n > 0 else None
    rmse = round(_math.sqrt(sum((p["forecast_value"] - p["observed_value"]) ** 2 for p in matched_pairs) / n), 3) if n > 0 else None
    bias = round(sum(p["forecast_value"] - p["observed_value"] for p in matched_pairs) / n, 3) if n > 0 else None

    return {
        "model_id": model_id,
        "variable": "tp",
        "interval_semantics": "24h_0300UTC_to_0300UTC",
        "observation_provider": "wmo-synop-ogimet",
        "status": status,
        "matched_samples": n,
        "init_cycles": init_cycles,
        "stations": stations,
        "mae": mae,
        "rmse": rmse,
        "mean_bias": bias,
        "reconstruction_methods": reconstruction_methods,
        "rejected_breakdown": rejected,
        "matched_pairs": matched_pairs,
    }
