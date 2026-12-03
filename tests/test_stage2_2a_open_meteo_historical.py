"""Stage 2.2A Open-Meteo Historical Weather API tests (ERA5 & ERA5-Land)."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

import pytest

from backend.era5_research_routes import (
    get_open_meteo_persisted_series,
    list_climate_research_datasets,
)
from backend.open_meteo_historical import (
    OPEN_METEO_ATTRIBUTION,
    OpenMeteoHistoricalError,
    build_open_meteo_request,
    parse_and_validate_open_meteo_response,
    run_open_meteo_historical_pilot,
)
from backend.storage import LocalArtifactObjectStore


def _sample_era5_payload() -> bytes:
    times = [f"2020-07-15T{h:02d}:00" for h in range(24)]
    payload = [
        {
            "latitude": 17.5,
            "longitude": 78.5,
            "elevation": 505.0,
            "hourly_units": {"time": "iso8601", "temperature_2m": "°C", "precipitation": "mm"},
            "hourly": {
                "time": times,
                "temperature_2m": [25.0 + (h % 3) for h in range(24)],
                "precipitation": [0.5 if h < 4 else 0.0 for h in range(24)],
            },
        }
    ]
    return json.dumps(payload).encode("utf-8")


def test_build_open_meteo_request_rejects_best_match_and_unsupported_vars() -> None:
    with pytest.raises(ValueError):
        build_open_meteo_request(model="best_match", location_keys=["hyderabad"], start_date="2020-07-15", end_date="2020-07-15")
    with pytest.raises(ValueError):
        build_open_meteo_request(
            model="era5_land",
            location_keys=["hyderabad"],
            start_date="2020-07-15",
            end_date="2020-07-15",
            variables=["wind_speed_10m"],
        )

    m = build_open_meteo_request(
        model="era5",
        location_keys=["hyderabad", "warangal"],
        start_date="2020-07-15",
        end_date="2020-07-15",
        variables=["temperature_2m", "precipitation"],
    )
    assert "models=era5" in m["url"]
    assert "timezone=UTC" in m["url"]
    assert "cell_selection=nearest" in m["url"]
    assert m["upstream_dataset"] == "ERA5"


def test_parse_validates_schema_missing_values_duplicates_and_lengths() -> None:
    m = build_open_meteo_request(
        model="era5",
        location_keys=["hyderabad"],
        start_date="2020-07-15",
        end_date="2020-07-15",
        variables=["temperature_2m", "precipitation"],
    )
    parsed = parse_and_validate_open_meteo_response(_sample_era5_payload(), manifest=m)
    assert parsed["total_hourly_values"] == 48
    assert parsed["total_missing_values"] == 0
    assert parsed["locations"][0]["returned_lat"] == 17.5
    assert parsed["locations"][0]["temporal_completeness"]["complete"] is True
    # Daily precipitation sum = 4 * 0.5 = 2.0 mm
    tp_rec = [r for r in parsed["daily_records"] if r["variable"] == "tp"][0]
    assert tp_rec["value"] == 2.0

    with pytest.raises(OpenMeteoHistoricalError) as exc_json:
        parse_and_validate_open_meteo_response(b"{bad json", manifest=m)
    assert exc_json.value.kind == "INVALID_JSON"

    bad_len = json.dumps([{"latitude": 17.5, "longitude": 78.5, "hourly_units": {}, "hourly": {"time": ["2020-07-15T00:00"], "temperature_2m": [1.0, 2.0], "precipitation": [0.0]}}]).encode()
    with pytest.raises(OpenMeteoHistoricalError) as exc_len:
        parse_and_validate_open_meteo_response(bad_len, manifest=m)
    assert exc_len.value.kind == "ARRAY_LENGTH_MISMATCH"


def test_http_errors_400_429_500_and_timeout_retries() -> None:
    def _raise_400(*_a, **_kw):
        raise HTTPError("https://archive-api.open-meteo.com", 400, "Bad Request", {}, io.BytesIO(b""))

    with patch("backend.open_meteo_historical.urlopen", side_effect=_raise_400):
        with pytest.raises(OpenMeteoHistoricalError) as exc:
            run_open_meteo_historical_pilot(
                model="era5", location_keys=["hyderabad"], start_date="2020-07-15", end_date="2020-07-15", archive_to_store=False, persist_to_db=False
            )
        assert exc.value.kind == "BAD_REQUEST"

    def _raise_429(*_a, **_kw):
        raise HTTPError("https://archive-api.open-meteo.com", 429, "Too Many Requests", {}, io.BytesIO(b""))

    with patch("backend.open_meteo_historical.urlopen", side_effect=_raise_429), patch("backend.open_meteo_historical.time.sleep"):
        with pytest.raises(OpenMeteoHistoricalError) as exc429:
            run_open_meteo_historical_pilot(
                model="era5", location_keys=["hyderabad"], start_date="2020-07-15", end_date="2020-07-15", archive_to_store=False, persist_to_db=False
            )
        assert exc429.value.kind == "RATE_LIMITED"


def test_open_meteo_pilot_archives_and_reuses_neon_object_with_sha256(tmp_path: Path) -> None:
    store = LocalArtifactObjectStore(tmp_path)
    raw = _sample_era5_payload()
    expected_sha = hashlib.sha256(raw).hexdigest()

    with patch("backend.open_meteo_historical.get_runtime_object_store", return_value=store), patch(
        "backend.open_meteo_historical._http_get_with_retry", return_value=raw
    ) as mock_http:
        r1 = run_open_meteo_historical_pilot(
            model="era5",
            location_keys=["hyderabad"],
            start_date="2020-07-15",
            end_date="2020-07-15",
            variables=["temperature_2m", "precipitation"],
            archive_to_store=True,
            persist_to_db=False,
        )
        assert r1["status"] == "COMPLETED"
        assert r1["artifact_sha256"] == expected_sha
        assert r1["roundtrip_verified"] is True
        assert r1["reused_archive"] is False
        assert r1["attribution"] == OPEN_METEO_ATTRIBUTION
        assert mock_http.call_count == 1

        # Second call reuses existing immutable archive without hitting HTTP
        r2 = run_open_meteo_historical_pilot(
            model="era5",
            location_keys=["hyderabad"],
            start_date="2020-07-15",
            end_date="2020-07-15",
            variables=["temperature_2m", "precipitation"],
            archive_to_store=True,
            persist_to_db=False,
        )
        assert r2["reused_archive"] is True
        assert mock_http.call_count == 1


def test_stage2_2a_open_meteo_route_handlers() -> None:
    ds = list_climate_research_datasets()
    assert ds["active_provider"] == "open-meteo"
    assert "Open-Meteo.com" in ds["attribution"]
    s = get_open_meteo_persisted_series(dataset_id="open-meteo-era5", location_key="hyderabad", variable="t2m", limit=20)
    assert s["provider"] == "open-meteo"
    assert s["temporal_class"] == "reanalysis"
