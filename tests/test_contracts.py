"""Unit tests for canonical TemporalClass and ProvenanceMeta scientific data contracts."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.contracts import (
    CoverageBounds,
    INDIA_DOMAIN_BOUNDS,
    ProvenanceMeta,
    QualityFlag,
    TemporalClass,
    build_simulation_provenance,
)
from scripts.export_contract_types import render_typescript


def test_temporal_class_enum_values_exact():
    assert [m.value for m in TemporalClass] == [
        "observation",
        "reanalysis",
        "forecast",
        "projection",
        "scenario",
        "historical_replay",
    ]


def test_valid_provenance_normalizes_timestamps_to_utc():
    ist = timezone(timedelta(hours=5, minutes=30))
    issue_local = datetime(2026, 11, 28, 12, 0, tzinfo=ist)
    meta = ProvenanceMeta(
        provider_id="ecmwf-open-data",
        dataset_id="ifs-0p25-india",
        variable="tp",
        units="mm/day",
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="0.25 deg",
        temporal_resolution="6-hourly",
        temporal_class=TemporalClass.FORECAST,
        reference_time_utc=issue_local,
        valid_from_utc="2026-11-28T12:00:00Z",
        valid_to_utc="2026-11-29T12:00:00Z",
        source_timezone="Asia/Kolkata",
        source_timestamp_raw="2026-11-28T12:00:00+05:30",
        license_id="CC-BY-4.0",
        attribution="ECMWF Open Data (CC BY 4.0)",
        extra_future_field="schema-evolution-ok",
    )
    assert meta.reference_time_utc is not None
    assert meta.reference_time_utc.tzinfo == timezone.utc
    assert meta.reference_time_utc.hour == 6
    assert meta.reference_time_utc.minute == 30
    assert meta.model_extra == {"extra_future_field": "schema-evolution-ok"}


def test_invalid_provenance_records_are_rejected():
    # Reject naive timestamps without explicit timezone offset
    with pytest.raises(ValidationError, match="explicit timezone offset"):
        ProvenanceMeta(
            provider_id="imd",
            dataset_id="aws",
            variable="t2m",
            units="degC",
            geographic_coverage="India",
            spatial_resolution="station",
            temporal_resolution="hourly",
            temporal_class=TemporalClass.OBSERVATION,
            valid_from_utc="2026-11-28T12:00:00",
            license_id="GovIndia",
            attribution="IMD",
        )

    # Reject forecast without issue/reference time
    with pytest.raises(ValidationError, match="reference_time_utc"):
        ProvenanceMeta(
            provider_id="noaa",
            dataset_id="gfs",
            variable="tp",
            units="mm/day",
            geographic_coverage=INDIA_DOMAIN_BOUNDS,
            spatial_resolution="0.25 deg",
            temporal_resolution="hourly",
            temporal_class=TemporalClass.FORECAST,
            license_id="PublicDomain",
            attribution="NOAA",
        )

    # Reject valid_to before valid_from
    with pytest.raises(ValidationError, match="valid_to_utc"):
        ProvenanceMeta(
            provider_id="era5",
            dataset_id="era5-daily",
            variable="msl",
            units="hPa",
            geographic_coverage=INDIA_DOMAIN_BOUNDS,
            spatial_resolution="0.25 deg",
            temporal_resolution="daily",
            temporal_class=TemporalClass.REANALYSIS,
            valid_from_utc="2026-11-28T06:00:00Z",
            valid_to_utc="2026-11-28T00:00:00Z",
            license_id="CC-BY-4.0",
            attribution="Copernicus",
        )

    # Reject unsupported unit strings & inverted geographic bounds
    with pytest.raises(ValidationError, match="Unsupported unit"):
        ProvenanceMeta(
            provider_id="test",
            dataset_id="test",
            variable="tp",
            units="smoots",
            geographic_coverage="India",
            spatial_resolution="1 deg",
            temporal_resolution="daily",
            temporal_class=TemporalClass.SCENARIO,
            license_id="unknown",
            attribution="Test",
        )

    with pytest.raises(ValidationError, match="lat_max"):
        CoverageBounds(region_name="bad", lat_min=30.0, lat_max=10.0, lon_min=70.0, lon_max=80.0)


def test_historical_replay_never_labeled_forecast_and_ts_stays_synced():
    replay = build_simulation_provenance(is_scenario=False, model_name="MonsoonVerse-LocalResNet-v4")
    scen = build_simulation_provenance(is_scenario=True, model_name="MonsoonVerse-LocalResNet-v4")
    assert replay.temporal_class == TemporalClass.HISTORICAL_REPLAY
    assert scen.temporal_class == TemporalClass.SCENARIO
    assert QualityFlag.VALID in replay.quality_flags

    generated_path = (
        Path(__file__).resolve().parents[1] / "dashboard" / "src" / "types" / "contracts.generated.ts"
    )
    assert generated_path.read_text(encoding="utf-8") == render_typescript()
