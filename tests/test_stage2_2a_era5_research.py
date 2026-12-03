"""Stage 2.2A tests: ERA5 & ERA5-Land reanalysis contracts, CDS gate, de-accumulation, normals & anomalies."""
from __future__ import annotations

import math
from pathlib import Path
from unittest.mock import patch

import pytest

from backend.era5_research import (
    build_cds_request_manifest,
    compute_climate_anomaly,
    compute_climatological_normal,
    deaccumulate_era5_land_tp,
    inspect_cds_access,
    run_era5_pilot_ingest,
    validate_hourly_series_completeness,
)
from backend.era5_research_routes import (
    get_cds_access_status,
    get_climate_research_anomalies,
    get_climate_research_baselines,
    list_climate_research_datasets,
)


def test_cds_access_inspection_never_exposes_secrets(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("CDSAPI_KEY", "secret-cds-token-do-not-leak")
    monkeypatch.setenv("CDSAPI_URL", "https://cds.climate.copernicus.eu/api")
    res = inspect_cds_access()
    assert res["env_cdsapi_key_present"] is True
    assert "secret-cds-token-do-not-leak" not in repr(res)


def test_build_cds_request_manifest_and_validation() -> None:
    m = build_cds_request_manifest(
        dataset_id="reanalysis-era5-single-levels",
        variables=["t2m", "tp"],
        year="2020",
        month="07",
        days=["15", "16"],
    )
    assert m["temporal_class"] == "reanalysis"
    assert m["resolution"] == "0.25 deg"
    assert m["request"]["variable"] == ["2m_temperature", "total_precipitation"]
    assert m["request"]["product_type"] == ["reanalysis"]

    with pytest.raises(ValueError):
        build_cds_request_manifest(
            dataset_id="reanalysis-era5-single-levels",
            variables=["invalid_var"],
            year="2020",
            month="07",
            days=["15"],
        )


def test_era5_land_tp_deaccumulation_and_completeness() -> None:
    # Cumulative from 00 UTC: [0.5, 1.5, 1.5, 3.0] -> increments [0.5, 1.0, 0.0, 1.5]
    cum = [0.5, 1.5, 1.5, 3.0]
    inc = deaccumulate_era5_land_tp(cum)
    assert inc == [0.5, 1.0, 0.0, 1.5]

    comp = validate_hourly_series_completeness(
        ["2020-02-29T00:00Z", "2020-02-29T01:00Z", "2020-02-29T01:00Z"],
        expected_hours=4,
    )
    assert comp["unique_hours"] == 2
    assert comp["duplicate_timestamps"] == 1
    assert comp["missing_hours"] == 2
    assert comp["complete"] is False


def test_wmo_climatological_normal_and_anomaly_known_answers() -> None:
    # Known values [20, 22, 24, 26] -> mean=23.0, std=sqrt(20/3)=2.5820
    norm = compute_climatological_normal(
        [20.0, 22.0, 24.0, 26.0],
        period_label="1991-2020",
        variable="t2m",
        unit="degC",
        expected_samples=4,
        min_completeness_pct=80.0,
    )
    assert norm["status"] == "VALID"
    assert norm["mean"] == 23.0
    assert norm["std_dev"] == round(math.sqrt(20.0 / 3.0), 4)

    insuff = compute_climatological_normal([20.0], period_label="1961-1990", expected_samples=30)
    assert insuff["status"] == "INSUFFICIENT_DATA"
    assert insuff["mean"] is None

    anom = compute_climate_anomaly(value=25.5, baseline_mean=23.0, variable="t2m", unit="degC")
    assert anom["anomaly_abs"] == 2.5
    assert anom["anomaly_pct"] is None

    zero_tp = compute_climate_anomaly(value=5.0, baseline_mean=0.0, variable="tp", unit="mm")
    assert zero_tp["anomaly_abs"] == 5.0
    assert zero_tp["anomaly_pct"] is None


def test_era5_pilot_gates_honestly_when_unauthenticated() -> None:
    with patch("backend.era5_research.inspect_cds_access", return_value={"status": "CREDENTIALS_MISSING", "owner_actions_required": ["Configure ~/.cdsapirc"]}):
        res = run_era5_pilot_ingest()
        assert res["status"] == "ACCESS_REQUIRES_CREDENTIALS"


def test_stage2_2a_route_handlers() -> None:
    ds = list_climate_research_datasets()
    assert len(ds["datasets"]) == 2
    assert "status" in get_cds_access_status()
    b = get_climate_research_baselines(location_key="hyderabad", variable="t2m", period_label="1991-2020")
    assert b["temporal_class"] == "reanalysis"
    assert b["baseline"]["status"] == "INSUFFICIENT_DATA"
    a = get_climate_research_anomalies(location_key="hyderabad", variable="t2m", period_label="1991-2020")
    assert a["anomaly"]["status"] == "INSUFFICIENT_DATA"
