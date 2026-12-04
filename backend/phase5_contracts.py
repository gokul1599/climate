"""Canonical Phase 5 Earth Twin, Ocean, Air Quality, Nowcasting & Exposure contracts.

Reuses ProvenanceMeta, QualityFlag, TemporalClass from backend.contracts and
ScientificClassification from backend.monsoon_contracts.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.contracts import ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification


def _ensure_utc(dt: datetime | str | None, field_name: str) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        parsed = datetime.fromisoformat(dt.replace("Z", "+00:00"))
    elif isinstance(dt, datetime):
        parsed = dt
    else:
        raise ValueError(f"{field_name} must be datetime or ISO-8601 string")
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"{field_name} must include timezone offset (UTC required)")
    return parsed.astimezone(timezone.utc)


class MapLayerCategory(str, Enum):
    BASEMAP = "basemap"
    BOUNDARIES = "boundaries"
    WEATHER = "weather"
    RAINFALL = "rainfall"
    MONSOON = "monsoon"
    HAZARDS = "hazards"
    HYDROLOGY = "hydrology"
    SOIL_MOISTURE = "soil_moisture"
    AGRICULTURE = "agriculture"
    OCEAN = "ocean"
    AIR_QUALITY = "air_quality"
    RADAR = "radar"
    LIGHTNING = "lightning"
    FIRE = "fire"
    EXPOSURE = "exposure"


class MapLayerDescriptor(BaseModel):
    layer_id: str
    layer_name: str
    category: MapLayerCategory
    data_source: str
    dataset_id: str
    variable: str
    units: str
    temporal_class: TemporalClass
    valid_time_utc: datetime | None = None
    issue_time_utc: datetime | None = None
    ingested_at_utc: datetime | None = None
    spatial_resolution: str
    geographic_coverage: str
    attribution: str
    quality_flag: QualityFlag = QualityFlag.VALID
    availability_state: str  # AVAILABLE | STALE | NOT_CONFIGURED | ACCESS_REQUIRES_CREDENTIALS
    legend: dict[str, Any]
    default_opacity: float = Field(default=0.75, ge=0.0, le=1.0)
    min_zoom: int = Field(default=2, ge=0, le=22)
    max_zoom: int = Field(default=14, ge=0, le=22)
    protocol: str = "geojson"  # geojson | pmtiles | cog | raster_tiles
    cache_policy: str = "no-store"
    provenance: ProvenanceMeta

    @field_validator("valid_time_utc", "issue_time_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime | None:
        return _ensure_utc(v, info.field_name)  # type: ignore[arg-type]


class OceanPointRecord(BaseModel):
    provider_id: str
    product_id: str
    dataset_id: str
    product_version: str
    temporal_class: TemporalClass
    valid_time_utc: datetime
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    depth_m: float = Field(default=0.0, ge=0.0)
    sst_c: float | None = None
    salinity_psu: float | None = None
    uo_ms: float | None = None
    vo_ms: float | None = None
    ssh_m: float | None = None
    mld_m: float | None = None
    significant_wave_height_m: float | None = Field(default=None, ge=0.0)
    wave_period_s: float | None = Field(default=None, ge=0.0)
    wave_dir_deg: float | None = Field(default=None, ge=0.0, le=360.0)
    classification: ScientificClassification
    license_id: str
    provenance: ProvenanceMeta

    @field_validator("valid_time_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class AirQualityMeasurementRecord(BaseModel):
    provider_id: str
    station_id: str
    station_name: str
    city: str
    state: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    observed_at_utc: datetime
    averaging_interval_hours: int = Field(..., gt=0)
    pollutant: str  # pm25 | pm10 | no2 | so2 | co | o3 | nh3 | pb
    value: float | None = Field(default=None, ge=0.0)
    unit: str  # ug/m3 | mg/m3
    quality_flag: QualityFlag = QualityFlag.VALID
    is_outlier_flagged: bool = False
    provenance: ProvenanceMeta

    @field_validator("observed_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class FireDetectionEvent(BaseModel):
    event_id: str
    provider_id: str = "nasa-firms"
    product_id: str
    satellite: str
    sensor: str  # VIIRS | MODIS
    acq_time_utc: datetime
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    confidence: str
    frp_mw: float | None = Field(default=None, ge=0.0)
    daynight: str
    processing_status: str  # NRT | SCIENCE_QUALITY
    classification: ScientificClassification = ScientificClassification.OBSERVED
    disclaimer: str = "Satellite hotspot / active-fire detection; not independent confirmation of an active wildfire."
    provenance: ProvenanceMeta

    @field_validator("acq_time_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class ExposureIntersectionResult(BaseModel):
    intersection_id: str
    hazard_title: str
    hazard_classification: ScientificClassification
    exposure_dataset_id: str
    exposure_reference_year: int
    exposure_spatial_resolution: str
    intersection_method: str
    region_name: str
    estimated_population_exposure: int | None = Field(default=None, ge=0)
    population_label: str = "ESTIMATED_POPULATION_EXPOSURE"
    affected_asset_count: int = Field(default=0, ge=0)
    missing_coverage_pct: float = Field(default=0.0, ge=0.0, le=100.0)
    uncertainty_note: str
    disclaimer: str = "Spatial exposure intersection only; NOT a damage, casualty, or vulnerability prediction."
    provenance: ProvenanceMeta
