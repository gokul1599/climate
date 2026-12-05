"""Offline-safe scientific & API validation suite for Stage 2 (S2-01 through S2-06)."""
from __future__ import annotations

from backend.calibration_engine import (
    compute_custom_threshold_probabilities,
    compute_deterministic_skill,
    compute_ensemble_crps,
    compute_probabilistic_skill,
    decompose_forecast_uncertainty,
    evaluate_temporal_calibration,
)
from backend.climate_statistics import (
    compute_anomaly_series,
    compute_climate_trends,
    compute_etccdi_extremes,
)
from backend.cmip6_engine import (
    compute_cmip6_multimodel_projections,
    discover_esgf_cmip6_datasets,
    normalize_cmip6_calendar_info,
    normalize_cmip6_value,
    plan_cmip6_acquisition,
)
from backend.forecast_intelligence import compare_models_at_valid_times, normalize_forecast_unit


def test_s2_01_unit_normalization_and_multimodel_comparison():
    v_c, u_c = normalize_forecast_unit(300.15, "K", "t2m")
    assert v_c == 27.0 and u_c == "degC"
    v_mm, u_mm = normalize_forecast_unit(0.0125, "m", "tp")
    assert v_mm == 12.5 and u_mm == "mm"
    v_ms, u_ms = normalize_forecast_unit(36.0, "km/h", "wind_speed")
    assert v_ms == 10.0 and u_ms == "m/s"

    records = [
        {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "run_id": "gfs-1",
            "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 24,
            "valid_time_utc": "2026-12-02T00:00:00+00:00",
            "accumulation_hours": 0,
            "location_key": "bengaluru",
            "variable": "t2m",
            "value": 298.15,
            "unit": "K",
        },
        {
            "provider_id": "ecmwf-open-data",
            "model_id": "ecmwf-ifs-0p25",
            "run_id": "ifs-1",
            "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 24,
            "valid_time_utc": "2026-12-02T00:00:00+00:00",
            "accumulation_hours": 0,
            "location_key": "bengaluru",
            "variable": "t2m",
            "value": 23.0,
            "unit": "degC",
        },
        {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "run_id": "gfs-1",
            "cycle_label": "00z",
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 48,
            "valid_time_utc": "2026-12-03T00:00:00+00:00",
            "accumulation_hours": 0,
            "location_key": "bengaluru",
            "variable": "t2m",
            "value": 24.0,
            "unit": "degC",
        },
    ]
    res = compare_models_at_valid_times(location_key="bengaluru", variable="t2m", records=records)
    assert res["status"] == "AVAILABLE"
    assert res["total_valid_slots"] == 2
    assert res["compatible_pair_slots"] == 1
    assert res["mean_intermodel_disagreement"] == 2.0
    slot_matched = [c for c in res["comparisons"] if c["compatible_comparison"]][0]
    assert slot_matched["disagreement_signed_gfs_minus_ifs"] == 2.0


def test_s2_02_ensemble_custom_probabilities_and_zero_inflated_precip():
    members = [0.0] * 30 + [2.0] * 10 + [20.0] * 10
    out = compute_custom_threshold_probabilities(
        members,
        variable="tp",
        unit="mm",
        above_thresholds=[15.6],
        below_thresholds=[0.1],
        expected_members=50,
    )
    assert out["calibration_status"] == "RAW_ENSEMBLE_FREQUENCY_UNVERIFIED"
    assert out["prob_exceeding"]["15.6"] == 0.2
    assert out["zero_inflated_precip"]["measurable_precip_prob_gt_0_1mm"] == 0.4
    assert out["zero_inflated_precip"]["dry_member_fraction"] == 0.6


def test_s2_03_skill_crps_temporal_holdout_and_sufficiency_gate():
    # Exact CRPS check: deterministic forecast [2.0] vs obs 5.0 => CRPS = 3.0
    assert compute_ensemble_crps([2.0], 5.0) == 3.0
    # Two-member ensemble [0.0, 2.0] vs obs 1.0 => |0-1|/2 + |2-1|/2 - |2-0|/4 = 1.0 - 0.5 = 0.5
    assert abs(compute_ensemble_crps([0.0, 2.0], 1.0) - 0.5) < 1e-9

    prob = compute_probabilistic_skill(
        [
            {"members": [10.0, 12.0, 14.0, 16.0], "observed": 13.0},
            {"members": [20.0, 22.0, 24.0, 26.0], "observed": 25.0},
        ],
        event_threshold=15.0,
    )
    assert prob["status"] == "COMPUTED"
    assert len(prob["reliability_bins"]) == 10
    assert len(prob["rank_histogram"]) == 5

    # Insufficient samples must DEFER calibration
    small_pairs = [
        {"forecast": 25.0 + i * 0.1, "observed": 24.0 + i * 0.1, "valid_time_utc": f"2026-11-{i+1:02d}T00:00:00Z"}
        for i in range(10)
    ]
    deferred = evaluate_temporal_calibration(small_pairs, enforce_sufficiency_gate=True)
    assert deferred["calibration_status"] == "DEFERRED"

    # Offline evaluation with strict temporal holdout
    offline_eval = evaluate_temporal_calibration(small_pairs, method="additive_bias", enforce_sufficiency_gate=False)
    assert offline_eval["leakage_free"] is True
    assert offline_eval["calibrated_test_skill"]["mae"] < offline_eval["raw_test_skill"]["mae"]

    unc = decompose_forecast_uncertainty(ensemble_spread=1.2, intermodel_disagreement=0.8, available_models=2, expected_models=3)
    assert unc["data_availability_uncertainty"]["completeness_ratio"] == 0.6667


def test_s2_05_trends_anomalies_and_etccdi_extremes():
    years = list(range(1991, 2021))
    # Monotonic +0.05/yr warming => +0.5/decade
    vals = [25.0 + 0.05 * (y - 1991) for y in years]
    tr = compute_climate_trends(years, vals, variable="t2m", unit="degC")
    assert tr["status"] == "COMPUTED"
    assert abs(tr["theil_sen_slope_per_decade"] - 0.5) < 1e-3
    assert tr["mann_kendall"]["significant_at_alpha"] is True
    assert "hamed_rao_autocorr_adjusted" in tr

    anoms = compute_anomaly_series(
        [{"year": y, "value": v} for y, v in zip(years, vals)],
        baseline_start_year=1991,
        baseline_end_year=2020,
    )
    assert anoms["status"] == "COMPUTED"
    assert len(anoms["series"]) == 30

    daily = [
        {"valid_date": "2020-05-01", "tmax": 38.5, "tmin": 24.0, "tp": 0.0},
        {"valid_date": "2020-05-02", "tmax": 40.2, "tmin": 25.0, "tp": 0.2},
        {"valid_date": "2020-05-03", "tmax": 33.0, "tmin": 19.0, "tp": None},  # breaks dry spell
        {"valid_date": "2020-05-04", "tmax": 34.0, "tmin": 21.0, "tp": 25.0},
        {"valid_date": "2020-05-05", "tmax": 31.0, "tmin": 20.5, "tp": 12.0},
    ]
    ext = compute_etccdi_extremes(daily)
    assert ext["indices"]["TXx"]["value"] == 40.2
    assert ext["indices"]["TNn"]["value"] == 19.0
    assert ext["indices"]["SU35"]["value"] == 2
    assert ext["indices"]["TR20"]["value"] == 4
    assert ext["indices"]["Rx1day"]["value"] == 25.0
    assert ext["indices"]["R10mm"]["value"] == 2
    assert ext["indices"]["R20mm"]["value"] == 1
    assert ext["indices"]["CDD"]["value"] == 2
    assert ext["indices"]["CWD"]["value"] == 2


def test_s2_06_cmip6_units_calendars_planner_and_projections(monkeypatch):
    c_val, c_u = normalize_cmip6_value(298.15, "K", "tas")
    assert c_val == 25.0 and c_u == "degC"
    p_val, p_u = normalize_cmip6_value(1e-4, "kg m-2 s-1", "pr")
    assert p_val == 8.64 and p_u == "mm/day"

    assert normalize_cmip6_calendar_info("360_day")["days_per_year"] == 360.0
    plan = plan_cmip6_acquisition()
    assert plan["status"] == "PLAN_READY"
    assert plan["estimated_regional_subset_mb"] > 0

    proj_empty = compute_cmip6_multimodel_projections([])
    assert proj_empty["status"] == "NO_INGESTED_CMIP6_NETCDF_DATA"

    records = [
        {"source_id": "MPI-ESM1-2-HR", "experiment_id": "historical", "year": 2000, "value": 298.15, "unit": "K", "calendar": "proleptic_gregorian"},
        {"source_id": "EC-Earth3", "experiment_id": "historical", "year": 2000, "value": 297.15, "unit": "K", "calendar": "noleap"},
        {"source_id": "MPI-ESM1-2-HR", "experiment_id": "ssp245", "year": 2050, "value": 299.65, "unit": "K", "calendar": "proleptic_gregorian"},
        {"source_id": "EC-Earth3", "experiment_id": "ssp245", "year": 2050, "value": 299.15, "unit": "K", "calendar": "noleap"},
    ]
    proj = compute_cmip6_multimodel_projections(
        records,
        variable_id="tas",
        baseline_start=1995,
        baseline_end=2014,
        horizon_start=2041,
        horizon_end=2060,
        apply_delta_bias_adjustment=True,
        observed_baseline_mean=26.0,
    )
    assert proj["status"] == "COMPUTED"
    assert proj["scenarios"]["ssp245"]["model_count"] == 2
    assert proj["scenarios"]["ssp245"]["anomaly_mean"] == 1.75

    # ESGF unreachable graceful fallback
    monkeypatch.setattr("backend.cmip6_engine.requests.get", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("offline")))
    disc = discover_esgf_cmip6_datasets()
    assert disc["status"] == "ESGF_UNREACHABLE"


def test_stage2_fastapi_routes_offline():
    from serve import app
    from backend.cmip6_routes import (
        get_cmip6_projections,
        list_cmip6_scenarios,
        plan_cmip6,
    )
    from backend.era5_research_routes import (
        export_climate_research,
        get_climate_extremes_endpoint,
        get_climate_trends_endpoint,
    )
    from backend.forecast_intelligence_routes import (
        forecast_intelligence_comparison_export,
        forecast_intelligence_skill_report,
    )

    registered_paths: set[str] = set()
    for r in app.routes:
        if hasattr(r, "path"):
            registered_paths.add(r.path)
        if hasattr(r, "routes"):
            for sub in r.routes:
                if hasattr(sub, "path"):
                    registered_paths.add(sub.path)
        if hasattr(r, "original_router") and hasattr(r.original_router, "routes"):
            for sub in r.original_router.routes:
                if hasattr(sub, "path"):
                    registered_paths.add(sub.path)
    for expected in (
        "/api/cmip6/scenarios",
        "/api/cmip6/discover",
        "/api/cmip6/plan",
        "/api/cmip6/projections",
        "/api/cmip6/export",
        "/api/forecast-intelligence/comparison/export",
        "/api/forecast-intelligence/skill-report",
        "/api/forecast-intelligence/ensemble/probabilities",
        "/api/climate-research/trends",
        "/api/climate-research/extremes",
        "/api/climate-research/compare-era5-land",
        "/api/climate-research/export",
    ):
        assert expected in registered_paths

    assert "ssp245" in list_cmip6_scenarios()["scenarios"]
    assert plan_cmip6(experiments="historical,ssp245", variables="tas,pr", start_year=1991, end_year=2100)["status"] == "PLAN_READY"
    assert get_cmip6_projections(variable_id="tas", baseline_start=1995, baseline_end=2014, horizon_start=2041, horizon_end=2060)["status"] == "NO_INGESTED_CMIP6_NETCDF_DATA"
    assert forecast_intelligence_comparison_export(location_key="bengaluru", variable="t2m", limit=10, fmt="csv").status_code == 200
    assert forecast_intelligence_skill_report(location_key="all", variable="t2m")["calibration_status"] == "DEFERRED"
    assert get_climate_trends_endpoint(dataset_id="open-meteo-era5", location_key="hyderabad", variable="t2m")["trend"]["variable"] == "t2m"
    assert get_climate_extremes_endpoint(dataset_id="open-meteo-era5", location_key="hyderabad", start_date="2020-01-01", end_date="2020-12-31")["location_key"] == "hyderabad"
    assert export_climate_research(dataset_id="open-meteo-era5", location_key="hyderabad", variable="t2m", fmt="csv").status_code == 200


def test_stage2_scientific_edge_cases_and_independent_references():
    from scipy.stats import kendalltau, theilslopes

    # 1. Empty, single-sample, and constant series edge cases
    assert compute_deterministic_skill([])["status"] == "INSUFFICIENT_DATA"
    assert compute_probabilistic_skill([])["status"] == "INSUFFICIENT_DATA"
    assert compute_climate_trends([2020], [25.0])["status"] == "INSUFFICIENT_DATA"
    const_tr = compute_climate_trends([2000, 2001, 2002, 2003, 2004], [25.0] * 5)
    assert const_tr["theil_sen_slope_per_decade"] == 0.0
    assert const_tr["mann_kendall"]["S"] == 0
    assert compute_etccdi_extremes([])["status"] == "INSUFFICIENT_DATA"

    # 2. Independent scipy reference check for Theil-Sen slope & Mann-Kendall tau/p-value
    years = [1995, 1996, 1997, 1998, 1999, 2000, 2001, 2002, 2003, 2004]
    vals = [24.1, 24.4, 24.2, 24.8, 25.0, 24.9, 25.3, 25.5, 25.6, 26.0]
    tr = compute_climate_trends(years, vals, variable="t2m", unit="degC")
    ref_slope = float(theilslopes(vals, years).slope) * 10.0
    assert abs(tr["theil_sen_slope_per_decade"] - ref_slope) < 1e-3
    tau_res = kendalltau(years, vals)
    assert (tr["mann_kendall"]["S"] > 0) == (tau_res.statistic > 0)

    # 3. Zero-precipitation & Brier Score analytical check
    brier_res = compute_probabilistic_skill(
        [
            {"members": [0.0, 0.0, 0.0, 0.0], "observed": 0.0},
            {"members": [10.0, 10.0, 10.0, 10.0], "observed": 10.0},
        ],
        event_threshold=5.0,
    )
    assert brier_res["brier_score"] == 0.0
    assert brier_res["brier_skill_score"] == 1.0

    # 4. Rx5day must NOT bridge across missing days, and export filename must sanitize CRLF/quotes
    gapped_daily = [
        {"valid_date": "2020-05-01", "tp": 10.0},
        {"valid_date": "2020-05-02", "tp": 10.0},
        {"valid_date": "2020-05-03", "tp": None},
        {"valid_date": "2020-05-04", "tp": 10.0},
        {"valid_date": "2020-05-05", "tp": 10.0},
        {"valid_date": "2020-05-06", "tp": 10.0},
    ]
    gapped_ext = compute_etccdi_extremes(gapped_daily)
    assert "Rx5day" not in gapped_ext["indices"]

    from backend.forecast_intelligence_routes import forecast_intelligence_comparison_export

    exp_resp = forecast_intelligence_comparison_export(
        location_key='bad"\r\ninj', variable="t2m", limit=5, fmt="csv"
    )
    assert "\r" not in exp_resp.headers["content-disposition"]
    assert "\n" not in exp_resp.headers["content-disposition"]
