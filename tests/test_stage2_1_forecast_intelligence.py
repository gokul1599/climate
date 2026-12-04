"""Stage 2.1 tests: Unified Forecast Contracts, Multi-Model Comparison, Ensemble Stats & Verification."""
from __future__ import annotations

import math
from datetime import datetime, timezone

import pytest

from backend.contracts import TemporalClass
from backend.ensemble_engine import (
    compute_brier_score,
    compute_ensemble_crps,
    compute_ensemble_statistics,
    compute_threshold_probability,
)
from backend.forecast_intelligence import (
    UnifiedForecastRecord,
    _cluster_bootstrap_mae_ci,
    assess_calibration_readiness,
    get_research_readiness_metadata,
)
from backend.forecast_intelligence_routes import (
    forecast_intelligence_comparison,
    forecast_intelligence_research_readiness,
    forecast_intelligence_thresholds,
    forecast_intelligence_verification,
)


def test_unified_forecast_record_contract() -> None:
    now = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
    rec = UnifiedForecastRecord(
        provider_id="ecmwf-open-data",
        model_id="ecmwf-ifs-ens-0p25",
        model_version="20261130_00z",
        stream="enfo",
        forecast_type="pf",
        init_time_utc=now,
        lead_hours=24,
        valid_time_utc=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
        ensemble_member=12,
        location_key="bengaluru",
        lat=12.9716,
        lon=77.5946,
        variable="t2m",
        source_param="2t",
        value=24.5,
        unit="degC",
        native_value=297.65,
        native_unit="K",
    )
    assert rec.temporal_class == TemporalClass.FORECAST
    assert rec.crs == "EPSG:4326"
    assert rec.ensemble_member == 12


def test_ensemble_statistics_and_incomplete_member_honesty() -> None:
    # Known values 1..10
    members = {i: float(i) for i in range(1, 11)}
    stats = compute_ensemble_statistics(members, expected_members=50, variable="t2m", unit="degC")
    assert stats["status"] == "PARTIAL_ENSEMBLE"
    assert stats["member_count_expected"] == 50
    assert stats["member_count_valid"] == 10
    assert stats["missing_member_count"] == 40
    assert stats["data_completeness_pct"] == 20.0
    assert stats["mean"] == 5.5
    assert stats["median"] == 5.5
    assert stats["spread"] == 9.0
    expected_std = round(math.sqrt(sum((x - 5.5) ** 2 for x in range(1, 11)) / 9), 4)
    assert stats["std_dev"] == expected_std
    assert stats["p10"] <= stats["p25"] <= stats["p50"] <= stats["p75"] <= stats["p90"]


def test_threshold_probability_rejects_deterministic_and_computes_known_values() -> None:
    members = {1: 10.0, 2: 20.0, 3: 30.0, 4: 40.0}
    prob = compute_threshold_probability(
        members,
        event_id="moderate_rain",
        threshold=15.6,
        unit="mm",
        event_definition="IMD Moderate Rainfall",
        source_ensemble="ecmwf-ifs-ens-0p25",
        init_time_utc="2026-11-30T00:00:00+00:00",
        valid_time_utc="2026-12-01T00:00:00+00:00",
        accumulation_hours=24,
        expected_members=50,
    )
    assert prob["probability"] == 0.75
    assert prob["exceeding_members"] == 3
    assert prob["status"] == "PARTIAL_ENSEMBLE"

    with pytest.raises(ValueError):
        compute_threshold_probability(
            members,
            event_id="moderate_rain",
            threshold=15.6,
            unit="mm",
            event_definition="Invalid deterministic",
            source_ensemble="noaa-gfs-0p25",
            init_time_utc="2026-11-30T00:00:00+00:00",
            valid_time_utc="2026-12-01T00:00:00+00:00",
        )


def test_brier_score_and_crps_known_answers() -> None:
    assert compute_brier_score([0.8, 0.2], [1, 0]) == round((0.2**2 + 0.2**2) / 2, 5)
    # Single deterministic-like member m=[10.0] vs obs=7.0 -> CRPS = |10 - 7| = 3.0
    assert compute_ensemble_crps([10.0], 7.0) == 3.0
    # Two members [0.0, 2.0] vs obs=1.0 -> E|X-y|=1.0, 0.5*E|X-X'|=0.5*(0+2+2+0)/4=0.5 -> CRPS=0.5
    assert compute_ensemble_crps([0.0, 2.0], 1.0) == 0.5


def test_cluster_bootstrap_and_calibration_deferred_when_undersampled() -> None:
    ci = _cluster_bootstrap_mae_ci({"2026-11-28T00Z": [1.0, 2.0], "2026-11-29T00Z": [0.5, 1.5]})
    assert ci["independent_clusters"] == 2
    assert ci["sufficiency_state"] == "EXPLORATORY_CLUSTER_LIMITED"
    assert ci["ci_95_low"] <= ci["ci_95_high"]

    cal = assess_calibration_readiness([{"model_id": "noaa-gfs-0p25", "matched_samples": 42, "init_cycles": 3}])
    assert cal["overall_status"] == "DEFERRED"
    assert cal["models"][0]["calibration_status"] == "DEFERRED"


def test_research_readiness_and_stage2_1_api_routes() -> None:
    rr = get_research_readiness_metadata()
    assert rr["stage_2_2_era5"]["temporal_class"] == "reanalysis"
    assert rr["stage_2_3_cmip6"]["temporal_class"] == "projection"

    r_cmp = forecast_intelligence_comparison(location_key="bengaluru", variable="t2m", limit=40)
    assert "comparisons" in r_cmp

    r_ver = forecast_intelligence_verification(location_key="all", variable="t2m")
    assert "calibration_readiness" in r_ver

    r_thr = forecast_intelligence_thresholds()
    assert "heavy_rain_imd" in r_thr["thresholds"]

    r_res = forecast_intelligence_research_readiness()
    assert "stage_2_2_era5" in r_res
