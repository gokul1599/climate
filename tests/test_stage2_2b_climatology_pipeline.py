"""Stage 2.2B: 30-Year Historical Climatology Pipeline & WMO No. 1203 QC Tests."""
from __future__ import annotations

import hashlib
import json
from typing import Any

from fastapi import FastAPI

from backend import climatology_pipeline as cp
from backend.era5_research_routes import (
    AnomalyComputeRequest,
    get_backfill_status,
    post_compute_validated_anomaly,
    register_era5_research_routes,
    router as era5_router,
)


def _make_daily_series(
    *,
    years: list[int],
    variable: str = "t2m",
    unit: str = "°C",
    dataset_id: str = "open-meteo-era5",
    location_key: str = "hyderabad",
    base_val: float = 28.0,
    days_per_month: int | None = None,
    hours_valid: int = 24,
) -> list[dict[str, Any]]:
    import calendar

    rows: list[dict[str, Any]] = []
    for yr in years:
        for mo in range(1, 13):
            n_days = days_per_month if days_per_month is not None else calendar.monthrange(yr, mo)[1]
            for d in range(1, n_days + 1):
                rows.append(
                    {
                        "provider_id": "open-meteo",
                        "dataset_id": dataset_id,
                        "location_key": location_key,
                        "valid_date": f"{yr:04d}-{mo:02d}-{d:02d}",
                        "variable": variable,
                        "value": base_val + (yr - 1991) * 0.05 + mo * 0.1,
                        "unit": unit,
                        "hours_valid": hours_valid,
                    }
                )
    return rows


def test_dataset_variable_compatibility_matrix() -> None:
    era5 = cp.DATASET_VARIABLE_MATRIX["open-meteo-era5"]
    era5_land = cp.DATASET_VARIABLE_MATRIX["open-meteo-era5-land"]

    assert "tp" in era5["supported_variables"]
    assert "sp" in era5["supported_variables"]
    assert "ssrd" in era5["supported_variables"]
    assert "tp" in era5_land["unsupported_variables"]
    assert "tp" not in era5_land["supported_variables"]
    assert "stl1" in era5_land["supported_variables"]
    assert "swvl1" in era5_land["supported_variables"]


def test_wmo_daily_to_monthly_completeness_gating() -> None:
    # 20 valid days in January (11 missing days > 10) must be INCOMPLETE per WMO No. 1203
    incomplete_days = _make_daily_series(years=[2000], days_per_month=20)
    monthly_inc = cp.aggregate_daily_to_monthly(incomplete_days)
    assert len(monthly_inc) == 12
    jan = [m for m in monthly_inc if m["month"] == 1][0]
    assert jan["is_complete"] is False
    assert jan["monthly_value"] is None
    assert jan["qc_flag"] == "INCOMPLETE"

    # 5 consecutive missing days (days 6..10 missing in a 31-day month) must be INCOMPLETE even if 26/31 valid
    consec_missing = [
        r for r in _make_daily_series(years=[2000])
        if not (r["valid_date"].startswith("2000-01-") and int(r["valid_date"][8:10]) in {6, 7, 8, 9, 10})
    ]
    jan_consec = [m for m in cp.aggregate_daily_to_monthly(consec_missing) if m["month"] == 1][0]
    assert jan_consec["is_complete"] is False
    assert jan_consec["qc_flag"] == "INCOMPLETE"

    # Precipitation (sum) requires 100% valid days (0 missing days) per WMO No. 1203
    tp_missing_1 = _make_daily_series(years=[2000], variable="tp", unit="mm", days_per_month=27)
    tp_jan = [m for m in cp.aggregate_daily_to_monthly(tp_missing_1) if m["month"] == 1][0]
    assert tp_jan["is_complete"] is False
    assert tp_jan["monthly_value"] is None

    # Full month with < 20 hours/day must be rejected at hourly->daily gate
    low_hours = _make_daily_series(years=[2000], hours_valid=15)
    assert cp.aggregate_daily_to_monthly(low_hours) == []

    # Full month with >= 20 hours/day must be VALID
    complete_days = _make_daily_series(years=[2000], hours_valid=24)
    monthly_ok = cp.aggregate_daily_to_monthly(complete_days)
    assert len(monthly_ok) == 12
    assert all(m["is_complete"] and m["qc_flag"] == "VALID" and m["monthly_value"] is not None for m in monthly_ok)


def test_circular_wind_direction_mean() -> None:
    # 355 deg and 5 deg must average to 0.0 deg (North), not 180 deg (South)
    assert cp._circular_mean([355.0, 5.0]) == 0.0
    from backend.open_meteo_historical import build_open_meteo_request, parse_and_validate_open_meteo_response
    manifest = build_open_meteo_request(
        model="era5",
        location_keys=["hyderabad"],
        start_date="2020-07-15",
        end_date="2020-07-15",
        variables=["wind_direction_10m"],
    )
    payload = {
        "latitude": 17.5,
        "longitude": 78.5,
        "elevation": 505.0,
        "hourly_units": {"wind_direction_10m": "°"},
        "hourly": {
            "time": [f"2020-07-15T{h:02d}:00" for h in range(24)],
            "wind_direction_10m": [355.0 if h < 12 else 5.0 for h in range(24)],
        },
    }
    parsed = parse_and_validate_open_meteo_response(json.dumps(payload).encode("utf-8"), manifest=manifest)
    assert parsed["daily_records"][0]["value"] == 0.0


def test_wmo_30yr_normals_and_indian_seasons() -> None:
    # 25/30 years (83.33% >= 80%) -> WMO_1203_METHOD_CRITERIA_MET
    daily_25 = _make_daily_series(years=list(range(1991, 2016)), variable="tp", unit="mm", base_val=5.0)
    monthly_25 = cp.aggregate_daily_to_monthly(daily_25)
    normals_25 = cp.compute_normals_from_monthly(monthly_25)
    codes = {(n["period_type"], n["period_code"]): n for n in normals_25}

    assert ("seasonal", "JJAS") in codes
    assert ("seasonal", "JF") in codes
    assert ("seasonal", "MAM") in codes
    assert ("seasonal", "OND") in codes
    assert ("annual", "ANNUAL") in codes
    assert codes[("seasonal", "JJAS")]["is_valid_normal"] is True
    assert codes[("seasonal", "JJAS")]["qc_flag"] == "WMO_1203_METHOD_CRITERIA_MET"
    assert codes[("seasonal", "JJAS")]["valid_years"] == 25

    # 23/30 years (76.67% < 80%) -> INSUFFICIENT_YEARS & normal_mean=None
    daily_23 = _make_daily_series(years=list(range(1991, 2014)), variable="t2m", unit="°C", base_val=26.0)
    monthly_23 = cp.aggregate_daily_to_monthly(daily_23)
    normals_23 = cp.compute_normals_from_monthly(monthly_23)
    assert all(n["is_valid_normal"] is False and n["qc_flag"] == "INSUFFICIENT_YEARS" and n["normal_mean"] is None for n in normals_23)


def test_validated_anomaly_refuses_incomplete_baseline() -> None:
    insufficient = cp.compute_validated_anomaly(
        dataset_id="open-meteo-era5",
        location_key="hyderabad",
        variable="tp",
        period_type="seasonal",
        period_code="JJAS",
        observed_value=750.0,
        normal_row={"is_valid_normal": False, "valid_years": 20, "normal_mean": None},
    )
    assert insufficient["status"] == "insufficient_baseline"
    assert insufficient["eligible"] is False

    computed = cp.compute_validated_anomaly(
        dataset_id="open-meteo-era5",
        location_key="hyderabad",
        variable="tp",
        period_type="seasonal",
        period_code="JJAS",
        observed_value=750.0,
        normal_row={
            "is_valid_normal": True,
            "valid_years": 30,
            "completeness_pct": 100.0,
            "unit": "mm",
            "normal_mean": 575.0,
            "normal_std": 140.0,
            "normal_p10": 410.0,
            "normal_p50": 540.0,
            "normal_p90": 730.0,
        },
    )
    assert computed["status"] == "computed"
    assert computed["eligible"] is True
    assert computed["anomaly"] == 175.0
    assert computed["classification"] == "EXCESS"

    # Incompatible dataset/variable (tp on ERA5-Land) must be refused
    incompat = cp.compute_validated_anomaly(
        dataset_id="open-meteo-era5-land",
        location_key="hyderabad",
        variable="tp",
        period_type="seasonal",
        period_code="JJAS",
        observed_value=750.0,
    )
    assert incompat["eligible"] is False
    assert incompat["status"] == "incompatible_dataset_variable"

    # Negative precipitation must be refused
    neg_tp = cp.compute_validated_anomaly(
        dataset_id="open-meteo-era5",
        location_key="hyderabad",
        variable="tp",
        period_type="seasonal",
        period_code="JJAS",
        observed_value=-10.0,
    )
    assert neg_tp["eligible"] is False
    assert neg_tp["status"] == "invalid_observed_value"


def test_resumable_backfill_skips_verified_chunks(monkeypatch) -> None:
    ingested_calls: list[tuple[str, int]] = []

    monkeypatch.setattr(cp, "_get_verified_chunk_years", lambda dataset_id, locs: {1991})

    def _fake_ingest(*, model: str, year: int, location_keys=None, store=None, http_get=None):
        ingested_calls.append((model, year))
        return {"model": model, "year": year, "sha256_verified": True}

    monkeypatch.setattr(cp, "run_yearly_chunk_ingest", _fake_ingest)

    res = cp.run_30yr_telangana_backfill(
        models=["era5"],
        location_keys=["hyderabad"],
        start_year=1991,
        end_year=1992,
        delay_seconds=0.0,
    )
    assert res["status"] == "completed"
    assert res["chunks_skipped_resumed"] == 1
    assert res["chunks_ingested"] == 1
    assert ingested_calls == [("era5", 1992)]


def test_stage2_2b_routes_contract(monkeypatch) -> None:
    app = FastAPI()
    register_era5_research_routes(app)
    paths = {getattr(r, "path", None) for r in era5_router.routes}
    assert "/api/climate-research/backfill/status" in paths
    assert "/api/climate-research/climatology" in paths
    assert "/api/climate-research/completeness" in paths
    assert "/api/climate-research/anomalies/compute" in paths

    monkeypatch.setattr(
        "backend.era5_research_routes.get_climatology_status_summary",
        lambda: {"baseline_period": "1991-2020", "chunk_manifest_summary": [], "normals_summary": []},
    )
    r_status = get_backfill_status()
    assert r_status["baseline_period"] == "1991-2020"

    monkeypatch.setattr(
        "backend.era5_research_routes.compute_validated_anomaly",
        lambda **kwargs: {"status": "computed", "eligible": True, **kwargs},
    )
    r_anom = post_compute_validated_anomaly(
        AnomalyComputeRequest(
            dataset_id="open-meteo-era5",
            location_key="hyderabad",
            variable="tp",
            period_type="seasonal",
            period_code="JJAS",
            observed_value=750.0,
        )
    )
    assert r_anom["eligible"] is True
