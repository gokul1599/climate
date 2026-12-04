from __future__ import annotations

import asyncio
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest
import xarray as xr

from backend.backtest_engine import check_temporal_leakage, evaluate_calibration_readiness
from backend.contracts import QualityFlag, TemporalClass
from backend.observation_catalogue import list_observation_catalogue
from backend.providers.ghcn_observation_adapter import (
    INDIA_GHCN_STATIONS,
    parse_ghcn_daily_csv,
)
from backend.providers.imd_observation_adapter import (
    IMD_EXPECTED_NLAT,
    IMD_EXPECTED_NLON,
    parse_imd_grd_bytes,
    parse_imd_netcdf_file,
)
from backend.verification_pathways import (
    compute_rainfall_event_metrics,
    remap_imd_0p25_to_target_grid,
    verify_grid_to_grid,
    verify_point_to_point,
)
from serve import app


def test_observation_catalogue_and_ghcn_csv_parsing():
    cat = list_observation_catalogue()
    ids = {c["dataset_id"] for c in cat}
    assert {"imd-gridded-rainfall-0p25", "imd-dsp-station-obs", "noaa-ghcn-daily-india", "imd-gridded-temp-1p0"} <= ids

    csv_text = (
        '"STATION","DATE","LATITUDE","LONGITUDE","ELEVATION","NAME","PRCP","PRCP_ATTRIBUTES","TMAX","TMAX_ATTRIBUTES"\n'
        '"IN009010100","2026-11-17","12.967","77.583","921.0","BANGALORE, IN","  156",",,2","  278","H,,2"\n'
        '"IN009010100","2026-11-18","12.967","77.583","921.0","BANGALORE, IN","   50",",X,2","  288","H,,2"\n'
    )
    rows = parse_ghcn_daily_csv(
        csv_text,
        location_key="bengaluru",
        station_meta=INDIA_GHCN_STATIONS["bengaluru"],
        start_date=date(2026, 11, 17),
        end_date=date(2026, 11, 18),
    )
    assert len(rows) == 4
    prcp_valid = [r for r in rows if r["variable"] == "tp" and r["valid_date"] == "2026-11-17"][0]
    assert prcp_valid["value"] == 15.6
    assert prcp_valid["unit"] == "mm"
    assert prcp_valid["original_value"] == 156.0
    assert prcp_valid["temporal_class"] == TemporalClass.OBSERVATION.value
    assert prcp_valid["observed_at_utc"].hour == 0

    prcp_suspect = [r for r in rows if r["variable"] == "tp" and r["valid_date"] == "2026-11-18"][0]
    assert prcp_suspect["quality_flag"] == QualityFlag.DEGRADED_PROVIDER.value
    assert prcp_suspect["value"] is None


def test_imd_netcdf_and_grd_parsing_with_leap_year_and_qc(tmp_path: Path):
    # Leap year 2024 NetCDF (366 days, 129 lats, 135 lons)
    lats = np.linspace(6.5, 38.5, IMD_EXPECTED_NLAT)
    lons = np.linspace(66.5, 100.0, IMD_EXPECTED_NLON)
    times = [np.datetime64(date(2024, 1, 1) + timedelta(days=i)) for i in range(366)]
    data = np.full((366, IMD_EXPECTED_NLAT, IMD_EXPECTED_NLON), 5.0, dtype=np.float32)
    data[0, 0, 0] = -999.0  # missing value must remain NaN, never 0.0

    ds = xr.Dataset(
        {"RAINFALL": (("TIME", "LATITUDE", "LONGITUDE"), data, {"units": "mm"})},
        coords={"TIME": times, "LATITUDE": lats, "LONGITUDE": lons},
        attrs={"title": "IMD 0.25x0.25 Gridded Rainfall"},
    )
    nc_path = tmp_path / "imd_2024.nc"
    ds.to_netcdf(nc_path)

    parsed_nc = parse_imd_netcdf_file(nc_path, year=2024)
    assert parsed_nc["time_steps"] == 366
    assert parsed_nc["grid_lat_count"] == 129
    assert parsed_nc["grid_lon_count"] == 135
    assert parsed_nc["missing_count"] == 1
    assert np.isnan(parsed_nc["qc_data"][0, 0, 0])
    assert parsed_nc["qc_passed"] is True

    # Non-leap year 2023 GRD with negative rainfall QC failure
    grd_arr = np.full((365, IMD_EXPECTED_NLAT, IMD_EXPECTED_NLON), 2.5, dtype="<f4")
    grd_arr[10, 5, 5] = -3.0
    parsed_grd = parse_imd_grd_bytes(grd_arr.tobytes(), year=2023)
    assert parsed_grd["time_steps"] == 365
    assert parsed_grd["negative_count"] == 1
    assert parsed_grd["qc_passed"] is False


def test_point_to_point_and_grid_to_grid_verification_pathways():
    # Known-value rainfall event metrics
    ev = compute_rainfall_event_metrics([20.0, 20.0, 5.0, 5.0], [18.0, 5.0, 18.0, 2.0], threshold_mm=15.6)
    assert ev["hits"] == 1
    assert ev["false_alarms"] == 1
    assert ev["misses"] == 1
    assert ev["correct_negatives"] == 1
    assert ev["pod"] == 0.5
    assert ev["far"] == 0.5
    assert ev["csi"] == pytest.approx(0.3333, abs=1e-4)
    assert ev["frequency_bias"] == 1.0

    # Point-to-point rejects mismatched variable, non-observation, elevation > 300m
    valid_pairs = [
        {
            "station_id": "IN009010100",
            "valid_date": f"2026-11-{i+1:02d}",
            "observation_temporal_class": "observation",
            "obs_variable": "tp",
            "fcst_variable": "tp",
            "obs_unit": "mm",
            "fcst_unit": "mm",
            "quality_flag": "valid",
            "forecast_value": 18.0 if i % 2 == 0 else 2.0,
            "observed_value": 16.0 if i % 2 == 0 else 1.0,
            "distance_km": 5.0,
            "elevation_diff_m": 20.0,
        }
        for i in range(22)
    ] + [
        {
            "station_id": "BAD_REANALYSIS",
            "valid_date": "2026-11-25",
            "observation_temporal_class": "reanalysis",
            "obs_variable": "tp",
            "fcst_variable": "tp",
            "obs_unit": "mm",
            "fcst_unit": "mm",
            "quality_flag": "valid",
            "forecast_value": 10.0,
            "observed_value": 10.0,
            "distance_km": 1.0,
            "elevation_diff_m": 0.0,
        },
        {
            "station_id": "BAD_ELEV",
            "valid_date": "2026-11-26",
            "observation_temporal_class": "observation",
            "obs_variable": "tp",
            "fcst_variable": "tp",
            "obs_unit": "mm",
            "fcst_unit": "mm",
            "quality_flag": "valid",
            "forecast_value": 10.0,
            "observed_value": 10.0,
            "distance_km": 1.0,
            "elevation_diff_m": 500.0,
        },
    ]
    res_p2p = verify_point_to_point(
        valid_pairs,
        model_id="ifs-hres",
        forecast_source="open-meteo",
        observation_source="noaa-ghcn-daily",
        variable="tp",
        lead_hours=24,
    )
    assert res_p2p["status"] == "VERIFIED"
    assert res_p2p["matched_samples"] == 22
    assert res_p2p["rejected_count"] == 2
    assert res_p2p["confidence_intervals"]["method"] == "moving_block_bootstrap"

    # Grid-to-grid conservative remapping
    imd_lats = np.linspace(6.5, 38.5, IMD_EXPECTED_NLAT)
    imd_lons = np.linspace(66.5, 100.0, IMD_EXPECTED_NLON)
    imd_grid = np.full((25, IMD_EXPECTED_NLAT, IMD_EXPECTED_NLON), 10.0, dtype=np.float32)
    target_lats = np.linspace(8.0, 36.0, 8)
    target_lons = np.linspace(68.0, 98.0, 8)
    remapped, cov = remap_imd_0p25_to_target_grid(imd_grid, imd_lats, imd_lons, target_lats, target_lons)
    assert remapped.shape == (25, 8, 8)
    assert cov == 100.0

    fcst_grid = np.full((25, 8, 8), 12.0, dtype=np.float32)
    res_g2g = verify_grid_to_grid(
        fcst_grid,
        remapped,
        model_id="LocalResNet-v4",
        forecast_source="monsoonverse-hindcast",
        observation_source="imd-gridded-rainfall-0p25",
        lead_hours=24,
        spatial_coverage_pct=cov,
    )
    assert res_g2g["status"] == "VERIFIED"
    assert res_g2g["metrics"]["domain_mean_mae"] == 2.0
    assert res_g2g["metrics"]["domain_mean_bias"] == 2.0


def test_leakage_calibration_and_phase7_asgi_endpoints():
    assert check_temporal_leakage(date(2021, 12, 31)) is False
    assert check_temporal_leakage(date(2022, 1, 1)) is True
    cal = evaluate_calibration_readiness(25)
    assert cal["status"] == "DEFERRED"
    assert cal["frozen_checkpoints_untouched"] is True

    async def _call(path: str, query: str = "") -> tuple[int, dict]:
        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": path,
            "raw_path": path.encode(),
            "query_string": query.encode(),
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8000),
        }
        status_code = 500
        chunks: list[bytes] = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(msg):
            nonlocal status_code
            if msg["type"] == "http.response.start":
                status_code = msg["status"]
            elif msg["type"] == "http.response.body":
                chunks.append(msg.get("body", b""))

        await app(scope, receive, send)
        return status_code, json.loads(b"".join(chunks).decode("utf-8"))

    for ep in [
        "/api/observations/catalogue",
        "/api/observations/stations",
        "/api/observations/series",
        "/api/observations/gridded-artifacts",
        "/api/verification/summary",
        "/api/verification/backtest",
    ]:
        code, body = asyncio.run(_call(ep))
        assert code == 200, f"{ep} returned {code}: {body}"
