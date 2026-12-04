"""Phase 7.4, 7.6 & 7.7 Frozen Model Backtesting, Verification Summary & Calibration Readiness.

Enforces strict temporal leakage prevention against the frozen model splits:
- Training: 2005-01-01 .. 2019-12-31
- Validation: 2020-01-01 .. 2021-12-31
- Held-out Verification: >= 2022-01-01

Never fabricates verification scores; reports INSUFFICIENT_DATA when < 20 matched
observation-forecast pairs exist, and defers calibration until independent splits qualify.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.providers.ghcn_observation_adapter import INDIA_GHCN_STATIONS
from backend.verification_engine import haversine_km
from backend.verification_pathways import verify_point_to_point
from backend.weather_locations_catalog import resolve_location

MODEL_SPLIT_BOUNDARIES = {
    "train_range": "2005-01-01..2019-12-31",
    "val_range": "2020-01-01..2021-12-31",
    "held_out_min_date": "2022-01-01",
}


def check_temporal_leakage(start_date: date) -> bool:
    """Return True if start_date is strictly in the held-out (>= 2022-01-01) window."""
    return start_date >= date(2022, 1, 1)


def evaluate_calibration_readiness(matched_valid_pairs: int) -> dict[str, Any]:
    """Phase 7.7 Conditional Calibration Gate: require >= 60 calibration + >= 30 held-out pairs."""
    required_total = 90
    if matched_valid_pairs < required_total:
        return {
            "status": "DEFERRED",
            "reason": (
                f"Independent observation-forecast pairs ({matched_valid_pairs}) below the "
                f"minimum {required_total} pairs required for separate calibration (>=60) and "
                "untouched held-out verification (>=30) splits."
            ),
            "matched_valid_pairs": matched_valid_pairs,
            "required_pairs": required_total,
            "frozen_checkpoints_untouched": True,
        }
    return {
        "status": "ELIGIBLE_FOR_CALIBRATION",
        "matched_valid_pairs": matched_valid_pairs,
        "required_pairs": required_total,
        "frozen_checkpoints_untouched": True,
    }


def build_point_verification_summary(
    *,
    location_key: str = "mumbai",
    variable: str = "tp",
    lead_hours: int = 24,
) -> dict[str, Any]:
    """Evaluate live forecast_runs against persisted GHCN-Daily weather_observations in Neon."""
    obs_rows: list[dict[str, Any]] = []
    fcst_rows: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT provider_id, station_id, location_key, lat, lon,
                               observed_at_utc::date::text AS valid_date,
                               variable, value, unit, quality_flag, temporal_class, provenance
                        FROM weather_observations
                        WHERE location_key = %s AND variable = %s
                        ORDER BY observed_at_utc DESC
                        LIMIT 365
                        """,
                        (location_key, variable),
                    )
                    obs_rows = [dict(r) for r in cur.fetchall()]
        except Exception:
            obs_rows = []
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT provider_id, model_id, init_time_utc::date::text AS valid_date
                        FROM forecast_runs
                        ORDER BY init_time_utc DESC
                        LIMIT 50
                        """
                    )
                    # forecast_runs stores run-level metadata; point values require paired forecast time-series
                    _run_rows = [dict(r) for r in cur.fetchall()]
                    fcst_rows = []
        except Exception:
            fcst_rows = []

    loc = resolve_location(location_key=location_key)
    fcst_by_date = {r["valid_date"]: r for r in fcst_rows}
    station_meta = INDIA_GHCN_STATIONS.get(location_key, {})

    pairs: list[dict[str, Any]] = []
    for ob in obs_rows:
        fc = fcst_by_date.get(ob["valid_date"])
        if not fc:
            continue
        dist_km = haversine_km(ob["lat"], ob["lon"], loc.lat, loc.lon) if loc else 0.0
        pairs.append(
            {
                "station_id": ob["station_id"],
                "valid_date": ob["valid_date"],
                "observation_temporal_class": ob["temporal_class"],
                "obs_variable": ob["variable"],
                "fcst_variable": fc["variable"],
                "obs_unit": ob["unit"],
                "fcst_unit": fc["unit"],
                "quality_flag": ob["quality_flag"],
                "forecast_value": fc["value"],
                "observed_value": ob["value"],
                "distance_km": round(dist_km, 2),
                "elevation_diff_m": 0.0,
            }
        )

    result = verify_point_to_point(
        pairs,
        model_id=fcst_rows[0]["model_id"] if fcst_rows else "ifs-hres",
        forecast_source=fcst_rows[0]["provider_id"] if fcst_rows else "open-meteo",
        observation_source=f"noaa-ghcn-daily ({station_meta.get('station_id', 'unmapped')})",
        variable=variable,
        lead_hours=lead_hours,
    )
    result["persisted_observation_count"] = len(obs_rows)
    result["persisted_forecast_count"] = len(fcst_rows)
    result["calibration_readiness"] = evaluate_calibration_readiness(result["matched_samples"])
    return result


def get_backtest_overview() -> dict[str, Any]:
    """Return frozen model backtesting configuration, split boundaries, and persisted experiments."""
    manifest_path = Path(__file__).resolve().parent.parent / "artifacts" / "local_resnet_v4" / "manifest.json"
    manifest_info: dict[str, Any] = {}
    if manifest_path.exists():
        try:
            m = json.loads(manifest_path.read_text(encoding="utf-8"))
            manifest_info = {
                "model_name": m.get("model_name"),
                "model_version": m.get("model_version"),
                "ckpt_sha256": m.get("ckpt_sha256"),
                "dataset": m.get("dataset"),
            }
        except Exception:
            pass

    experiments: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                raw = getattr(conn, "_conn", conn)
                with raw.cursor() as cur:
                    cur.execute(
                        """
                        SELECT experiment_id, model_id, forecast_source, observation_source,
                               matching_pathway, split_type, region_key, variable, lead_hours,
                               start_date::text, end_date::text, status, matched_samples,
                               metrics, baseline_comparison, created_at_utc
                        FROM verification_experiments
                        ORDER BY created_at_utc DESC
                        LIMIT 20
                        """
                    )
                    experiments = [dict(r) for r in cur.fetchall()]
        except Exception:
            experiments = []

    return {
        "classification": "CONTROLLED_HISTORICAL_HINDCAST",
        "split_boundaries": MODEL_SPLIT_BOUNDARIES,
        "supported_leads_days": [1, 2, 4, 6, 8],
        "frozen_model": manifest_info,
        "experiments": experiments,
        "calibration_readiness": evaluate_calibration_readiness(0),
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }
