"""Stage 2.1D tests: Ensemble member/summary/probability persistence, valid-time verification & APIs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from backend.ensemble_engine import (
    compute_brier_score,
    compute_ensemble_crps,
    get_probabilistic_verification_report,
)
from backend.forecast_intelligence_routes import (
    forecast_intelligence_ensemble_cycles,
    forecast_intelligence_ensemble_members,
    forecast_intelligence_ensemble_summaries,
    forecast_intelligence_ensemble_verification,
)


def test_probabilistic_verification_suppresses_insufficient_data() -> None:
    now = datetime.now(timezone.utc)
    fake_rows = [
        {
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-ens-0p25",
            "init_time_utc": (now - timedelta(hours=24)).isoformat(),
            "lead_hours": 24,
            "valid_time_utc": now.isoformat(),
            "location_key": "bengaluru",
            "station_id": "bengaluru",
            "variable": "t2m",
            "event_id": "heat_stress_35c",
            "lifecycle_state": "VERIFIED",
            "observed_event": 0,
            "brier_score": 0.0,
            "crps": 0.42,
        }
    ]
    with patch("backend.ensemble_engine.db.is_db_configured", return_value=True), patch(
        "backend.ensemble_engine.db._acquire_connection"
    ) as mock_acq:
        mock_conn = mock_acq.return_value.__enter__.return_value
        mock_conn.fetch_all.return_value = fake_rows
        rep = get_probabilistic_verification_report(model_id="ecmwf-ifs-ens-0p25", variable="t2m")
        assert rep["sufficiency_state"] == "INSUFFICIENT_SAMPLES"
        assert rep["verified_pairs"] == 1
        assert rep["unique_init_cycles"] == 1
        assert rep["brier_score"] is None
        assert rep["crps"] is None
        assert "need >=120" in (rep["reason"] or "")


def test_probabilistic_verification_scores_when_sufficient() -> None:
    now = datetime.now(timezone.utc)
    fake_rows = []
    for cyc_idx in range(30):
        init_dt = now - timedelta(hours=12 * (cyc_idx + 2))
        for st_idx in range(4):
            fake_rows.append(
                {
                    "provider_id": "ecmwf-open-data",
                    "model_id": "ecmwf-ifs-ens-0p25",
                    "init_time_utc": init_dt.isoformat(),
                    "lead_hours": 24,
                    "valid_time_utc": (init_dt + timedelta(hours=24)).isoformat(),
                    "location_key": f"loc_{st_idx}",
                    "station_id": f"loc_{st_idx}",
                    "variable": "t2m",
                    "event_id": "heat_stress_35c",
                    "lifecycle_state": "VERIFIED",
                    "observed_event": 1 if cyc_idx % 3 == 0 else 0,
                    "brier_score": 0.04,
                    "crps": 0.5,
                }
            )
    with patch("backend.ensemble_engine.db.is_db_configured", return_value=True), patch(
        "backend.ensemble_engine.db._acquire_connection"
    ) as mock_acq:
        mock_conn = mock_acq.return_value.__enter__.return_value
        mock_conn.fetch_all.return_value = fake_rows
        rep = get_probabilistic_verification_report(model_id="ecmwf-ifs-ens-0p25", variable="t2m")
        assert rep["sufficiency_state"] == "VERIFIED"
        assert rep["verified_pairs"] == 120
        assert rep["unique_init_cycles"] == 30
        assert rep["brier_score"] == 0.04
        assert rep["crps"] == 0.5


def test_independent_brier_and_crps_reference_checks() -> None:
    # Independent analytical check: p=[0.2, 0.9], o=[0, 1] -> ((0.2)^2 + (-0.1)^2)/2 = 0.025
    assert compute_brier_score([0.2, 0.9], [0, 1]) == 0.025
    # Independent analytical check: members=[1, 3], obs=2 -> E|X-y|=1, 0.5*E|X-X'|=0.5*(0+2+2+0)/4=0.5 -> CRPS=0.5
    assert compute_ensemble_crps([1.0, 3.0], 2.0) == 0.5


def test_stage2_1d_ensemble_route_handlers() -> None:
    c = forecast_intelligence_ensemble_cycles(model_id="ecmwf-ifs-ens-0p25", limit=10)
    assert "cycles" in c
    m = forecast_intelligence_ensemble_members(model_id="ecmwf-ifs-ens-0p25", location_key="bengaluru", variable="t2m", init_time_utc=None, limit=50)
    assert "members" in m
    s = forecast_intelligence_ensemble_summaries(model_id="ecmwf-ifs-ens-0p25", location_key="all", variable="t2m", limit=50)
    assert "summaries" in s and "probabilities" in s
    v = forecast_intelligence_ensemble_verification(model_id="ecmwf-ifs-ens-0p25", variable="t2m", location_key="all")
    assert "sufficiency_state" in v


def test_matching_preserves_init_time_and_explicit_rejections() -> None:
    from backend.forecast_matcher import match_instant_synop_records

    fcst = [
        # Valid match
        {
            "provider_id": "noaa-gfs", "model_id": "noaa-gfs-0p25", "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 12,
            "valid_time_utc": "2026-12-01T12:00:00+00:00", "location_key": "bengaluru",
            "station_id": "VOBL", "grid_distance_km": 10.0, "variable": "t2m", "value": 24.5, "unit": "degC",
        },
        # Spatial mismatch (>35 km)
        {
            "provider_id": "noaa-gfs", "model_id": "noaa-gfs-0p25", "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 12,
            "valid_time_utc": "2026-12-01T12:00:00+00:00", "location_key": "chennai",
            "station_id": "VOMM", "grid_distance_km": 42.0, "variable": "t2m", "value": 27.0, "unit": "degC",
        },
        # Non-top-of-hour temporal mismatch
        {
            "provider_id": "noaa-gfs", "model_id": "noaa-gfs-0p25", "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00", "lead_hours": 12,
            "valid_time_utc": "2026-12-01T12:30:00+00:00", "location_key": "hyderabad",
            "station_id": "VOHS", "grid_distance_km": 8.0, "variable": "t2m", "value": 25.0, "unit": "degC",
        },
    ]
    obs = [
        {
            "location_key": "bengaluru", "station_id": "VOBL",
            "observed_at_utc": "2026-12-01T12:00:00+00:00", "variable": "t2m",
            "value": 24.0, "unit": "degC", "quality_flag": "valid",
            "temporal_class": "observation", "reporting_interval": "UTC_INSTANT_SYNOP",
            "maturity_status": "PROVISIONAL",
        },
        {
            "location_key": "chennai", "station_id": "VOMM",
            "observed_at_utc": "2026-12-01T12:00:00+00:00", "variable": "t2m",
            "value": 27.2, "unit": "degC", "quality_flag": "valid",
            "temporal_class": "observation", "reporting_interval": "UTC_INSTANT_SYNOP",
            "maturity_status": "PROVISIONAL",
        },
    ]
    res = match_instant_synop_records(fcst, obs, model_id="noaa-gfs-0p25", variable="t2m", primary_cycle="00z")
    assert len(res["matched_pairs"]) == 1
    assert res["matched_pairs"][0]["init_time_utc"] == "2026-12-01T00:00:00+00:00"
    assert res["excluded_counts"]["SPATIAL_MISMATCH"] == 1
    assert res["excluded_counts"]["TEMPORAL_MISMATCH"] == 1


def test_ensemble_report_suppresses_scores_below_sufficiency_gate() -> None:
    fake_rows = [
        {
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "location_key": "bengaluru",
            "lifecycle_state": "VERIFIED",
            "observed_event": 0,
            "brier_score": 0.05,
            "crps": 0.4,
        }
    ]
    with patch("backend.ensemble_engine.db.is_db_configured", return_value=True), patch(
        "backend.ensemble_engine.db._acquire_connection"
    ) as mock_acq:
        mock_conn = mock_acq.return_value.__enter__.return_value
        mock_conn.fetch_all.return_value = fake_rows
        rep = get_probabilistic_verification_report(model_id="ecmwf-ifs-ens-0p25", variable="t2m")
        assert rep["sufficiency_state"] == "INSUFFICIENT_SAMPLES"
        assert rep["calibration_status"] == "DEFERRED"
        assert rep["brier_score"] is None
        assert rep["crps"] is None
        assert rep["lifecycle_gates"]["min_sample_met"] is False
