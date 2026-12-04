"""Canonical scientific data contracts for MonsoonVerse (single source of truth)."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TemporalClass(str, Enum):
    """Strict six-class temporal taxonomy separating live, historical, and synthetic data."""

    OBSERVATION = "observation"
    REANALYSIS = "reanalysis"
    FORECAST = "forecast"
    PROJECTION = "projection"
    SCENARIO = "scenario"
    HISTORICAL_REPLAY = "historical_replay"


class QualityFlag(str, Enum):
    """Explicit quality-control status flags attached to normalized climate data products."""

    VALID = "valid"
    PRELIMINARY = "preliminary"
    STALE = "stale"
    INTERPOLATED = "interpolated"
    MISSING = "missing"
    UNVALIDATED_PROXY = "unvalidated_proxy"
    DEGRADED_PROVIDER = "degraded_provider"


class CoverageBounds(BaseModel):
    """Geographic domain metadata aligned with EPSG:4326 bounds."""

    model_config = ConfigDict(extra="allow")

    region_name: str = Field(..., min_length=1, max_length=128)
    crs: str = Field(default="EPSG:4326", min_length=1, max_length=64)
    lat_min: float = Field(..., ge=-90.0, le=90.0)
    lat_max: float = Field(..., ge=-90.0, le=90.0)
    lon_min: float = Field(..., ge=-180.0, le=180.0)
    lon_max: float = Field(..., ge=-180.0, le=180.0)

    @model_validator(mode="after")
    def _check_bounds_order(self) -> "CoverageBounds":
        if self.lat_max < self.lat_min:
            raise ValueError("lat_max must be >= lat_min")
        if self.lon_max < self.lon_min:
            raise ValueError("lon_max must be >= lon_min")
        return self


ALLOWED_UNIT_TOKENS = {
    "K",
    "degC",
    "°C",
    "mm/day",
    "mm/24h",
    "mm/h",
    "mm",
    "m/s",
    "Pa",
    "hPa",
    "kg/m2",
    "kg/m²",
    "kg m-1 s-1",
    "ug/m3",
    "µg/m³",
    "m",
    "m3/s",
    "W/m2",
    "1",
    "index",
    "percent",
    "%",
    "deg",
    "unknown",
}


def _require_utc_datetime(val: datetime | str | None, field_name: str) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, str):
        parsed = datetime.fromisoformat(val.replace("Z", "+00:00"))
    elif isinstance(val, datetime):
        parsed = val
    else:
        raise ValueError(f"{field_name} must be an ISO-8601 timestamp or datetime")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include an explicit timezone offset (UTC required)")
    return parsed.astimezone(timezone.utc)


class ProvenanceMeta(BaseModel):
    """Typed, evolvable scientific provenance envelope attached to MonsoonVerse datasets."""

    model_config = ConfigDict(extra="allow")

    schema_version: Literal["1.0"] = "1.0"
    provider_id: str = Field(..., min_length=1, max_length=64)
    dataset_id: str = Field(..., min_length=1, max_length=128)
    variable: str = Field(..., min_length=1, max_length=64)
    units: str = Field(..., min_length=1, max_length=32)
    geographic_coverage: CoverageBounds | str
    spatial_resolution: str = Field(..., min_length=1, max_length=64)
    temporal_resolution: str = Field(..., min_length=1, max_length=64)
    temporal_class: TemporalClass
    reference_time_utc: datetime | None = None
    valid_from_utc: datetime | None = None
    valid_to_utc: datetime | None = None
    ingested_at_utc: datetime | None = None
    source_timezone: str | None = Field(default=None, max_length=64)
    source_timestamp_raw: str | None = Field(default=None, max_length=128)
    processing_version: str = Field(default="1.0.0", min_length=1, max_length=64)
    quality_flags: list[QualityFlag] = Field(default_factory=lambda: [QualityFlag.VALID])
    license_id: str = Field(..., min_length=1, max_length=64)
    attribution: str = Field(..., min_length=1, max_length=256)
    source_record_id: str | None = Field(default=None, max_length=128)
    unavailable_fields: list[str] = Field(default_factory=list)
    limitations: str | None = Field(default=None, max_length=512)

    @field_validator("units")
    @classmethod
    def _validate_units(cls, v: str) -> str:
        clean = v.strip()
        if not clean:
            raise ValueError("units cannot be empty")
        if clean not in ALLOWED_UNIT_TOKENS:
            raise ValueError(
                f"Unsupported unit {clean!r}; expected one of {sorted(ALLOWED_UNIT_TOKENS)}"
            )
        return clean

    @field_validator("reference_time_utc", "valid_from_utc", "valid_to_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _normalize_utc(cls, v: object, info) -> datetime | None:
        return _require_utc_datetime(v, info.field_name)  # type: ignore[arg-type]

    @model_validator(mode="after")
    def _validate_consistency(self) -> "ProvenanceMeta":
        if (
            self.valid_from_utc is not None
            and self.valid_to_utc is not None
            and self.valid_to_utc < self.valid_from_utc
        ):
            raise ValueError("valid_to_utc must be >= valid_from_utc")
        if self.temporal_class == TemporalClass.FORECAST and self.reference_time_utc is None:
            raise ValueError("forecast temporal_class requires reference_time_utc (issue time)")
        if (
            self.temporal_class == TemporalClass.OBSERVATION
            and self.valid_from_utc is None
            and "valid_from_utc" not in self.unavailable_fields
        ):
            raise ValueError(
                "observation temporal_class requires valid_from_utc or explicit unavailable_fields entry"
            )
        return self


INDIA_DOMAIN_BOUNDS = CoverageBounds(
    region_name="India Regional Grid",
    crs="EPSG:4326",
    lat_min=6.5,
    lat_max=37.5,
    lon_min=65.5,
    lon_max=100.5,
)


def build_simulation_provenance(
    *,
    is_scenario: bool,
    model_name: str,
    variable: str = "t2m,tp,u10,v10,msl,tcwv",
    units: str = "K",
    source_record_id: str | None = None,
) -> ProvenanceMeta:
    """Create canonical ProvenanceMeta for bundled historical replay or counterfactual scenario runs."""
    return ProvenanceMeta(
        provider_id="monsoonverse-local-model",
        dataset_id="reanalysis-daily-1deg-2005-2021",
        variable=variable,
        units=units,
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="1.0 deg (32x36)",
        temporal_resolution="daily",
        temporal_class=TemporalClass.SCENARIO if is_scenario else TemporalClass.HISTORICAL_REPLAY,
        reference_time_utc=None,
        valid_from_utc=None,
        valid_to_utc=None,
        ingested_at_utc=None,
        source_timezone="UTC",
        processing_version=model_name,
        quality_flags=[QualityFlag.VALID],
        license_id="CC-BY-4.0",
        attribution="Copernicus ERA5 reanalysis (CC BY 4.0) + MonsoonVerse Model Rollout",
        source_record_id=source_record_id,
        unavailable_fields=["reference_time_utc", "valid_from_utc", "valid_to_utc"],
        limitations=(
            "Deterministic historical initialization rollout (not a live operational weather forecast). "
            "Rolling calendar labels anchor lead steps to local viewing date only."
        ),
    )
