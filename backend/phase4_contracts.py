"""Canonical Phase 4 Hydrology, Soil Moisture, and Agricultural Intelligence contracts.

Reuses ProvenanceMeta, QualityFlag, TemporalClass from backend.contracts and
ScientificClassification from backend.monsoon_contracts without duplicating schemas.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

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


# ─── Hydrology Contracts ─────────────────────────────────────────────────────
class FloodClassification(str, Enum):
    OBSERVED_HIGH_WATER = "OBSERVED_HIGH_WATER"
    OFFICIAL_FLOOD_WARNING = "OFFICIAL_FLOOD_WARNING"
    MODEL_BASED_FLOOD_RISK = "MODEL_BASED_FLOOD_RISK"
    EXPERIMENTAL_HYDROLOGICAL_ANALYSIS = "EXPERIMENTAL_HYDROLOGICAL_ANALYSIS"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class HydrologicalStation(BaseModel):
    station_id: str
    station_name: str
    river: str
    tributary: str | None = None
    sub_basin: str | None = None
    major_basin: str
    state: str
    district: str | None = None
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    agency: str = "CWC"
    measurement_types: list[str]
    datum_name: str | None = None
    gauge_zero_m_msl: float | None = None
    official_danger_level_m: float | None = None
    official_warning_level_m: float | None = None
    historical_availability_note: str | None = None


class RiverLevelRecord(BaseModel):
    station_id: str
    station_name: str
    river: str
    major_basin: str
    observed_at_utc: datetime
    water_level_m: float | None = None
    unit: str = "m"
    datum_name: str | None = None
    gauge_zero_m_msl: float | None = None
    official_danger_level_m: float | None = None
    above_danger_level: bool | None = None
    rate_of_change_m_per_hr: float | None = None
    observation_frequency: str = "hourly_telemetry"
    quality_flag: QualityFlag = QualityFlag.VALID
    classification: ScientificClassification
    provider_id: str
    provenance: ProvenanceMeta

    @field_validator("observed_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class RiverDischargeRecord(BaseModel):
    station_id: str
    station_name: str
    river: str
    major_basin: str
    observed_at_utc: datetime
    discharge_m3_s: float | None = Field(default=None, ge=0.0)
    unit: str = "m3/s"
    measurement_method: str | None = None
    quality_flag: QualityFlag = QualityFlag.VALID
    classification: ScientificClassification
    provider_id: str
    provenance: ProvenanceMeta

    @field_validator("observed_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class ReservoirRecord(BaseModel):
    reservoir_id: str
    reservoir_name: str
    river_basin: str
    state: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    observed_at_utc: datetime
    water_level_m: float | None = None
    live_storage_bcm: float | None = Field(default=None, ge=0.0)
    full_capacity_bcm: float | None = Field(default=None, gt=0.0)
    pct_of_capacity: float | None = Field(default=None, ge=0.0, le=120.0)
    collection_method: str = "manual_daily"
    classification: ScientificClassification
    provider_id: str
    provenance: ProvenanceMeta

    @field_validator("observed_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res

    @model_validator(mode="after")
    def _check_pct_requires_capacity(self) -> "ReservoirRecord":
        if self.pct_of_capacity is not None and self.full_capacity_bcm is None:
            raise ValueError("pct_of_capacity cannot be set when full_capacity_bcm is unknown")
        return self


# ─── Soil Moisture Contracts ─────────────────────────────────────────────────
class SoilProductType(str, Enum):
    REANALYSIS_SOIL_WATER_ESTIMATE = "REANALYSIS_SOIL_WATER_ESTIMATE"
    SATELLITE_SURFACE_RETRIEVAL = "SATELLITE_SURFACE_RETRIEVAL"
    STATIC_SOIL_PROPERTY = "STATIC_SOIL_PROPERTY"


class SoilMoistureRecord(BaseModel):
    provider_id: str
    product_id: str
    product_type: SoilProductType
    temporal_class: TemporalClass
    valid_time_utc: datetime
    ingested_at_utc: datetime
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    grid_id: str | None = None
    spatial_resolution: str
    depth_interval_cm: str
    is_root_zone: bool
    volumetric_water_m3_m3: float | None = Field(default=None, ge=0.0, le=1.0)
    unit: str = "m3/m3"
    retrieval_qual_flag: int | None = None
    surface_flags: list[str] = Field(default_factory=list)
    quality_acceptable: bool = True
    quality_flag: QualityFlag = QualityFlag.VALID
    processing_version: str
    license_id: str
    provenance: ProvenanceMeta

    @field_validator("valid_time_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


# ─── Agriculture & Irrigation Contracts ──────────────────────────────────────
class CropCalendarEntry(BaseModel):
    crop_id: str
    crop_name: str
    season: str  # Kharif | Rabi | Zaid
    region_context: str
    sowing_window: str
    harvest_window: str
    typical_duration_days: int = Field(..., gt=0)
    kc_ini: float = Field(..., gt=0.0, le=2.0)
    kc_mid: float = Field(..., gt=0.0, le=2.0)
    kc_end: float = Field(..., gt=0.0, le=2.0)
    root_depth_max_m: float = Field(..., gt=0.0, le=5.0)
    source_reference: str
    stages: list[dict[str, Any]]


class AgrometAdvisoryRecord(BaseModel):
    advisory_id: str
    classification: ScientificClassification
    is_official_imd: bool
    institution: str
    issued_at_utc: datetime
    valid_from_utc: datetime
    valid_to_utc: datetime
    state: str
    district: str
    block: str | None = None
    crop: str | None = None
    language: str = "en"
    original_text: str
    recommendations: list[str] = Field(default_factory=list)
    source_url: str | None = None
    provenance: ProvenanceMeta

    @field_validator("issued_at_utc", "valid_from_utc", "valid_to_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class FarmProfileCreate(BaseModel):
    farm_alias: str = Field(..., min_length=1, max_length=80)
    state: str = Field(..., min_length=1, max_length=80)
    district: str = Field(..., min_length=1, max_length=80)
    block: str | None = Field(default=None, max_length=80)
    crop_id: str = Field(..., min_length=1, max_length=40)
    variety: str | None = Field(default=None, max_length=80)
    sowing_date: str | None = None  # YYYY-MM-DD
    cultivation_method: str = Field(default="rainfed", max_length=40)
    irrigation_type: str = Field(default="none", max_length=40)
    area_hectares: float | None = Field(default=None, gt=0.0, le=10000.0)
    consent_given: bool = False

    @model_validator(mode="after")
    def _require_consent(self) -> "FarmProfileCreate":
        if not self.consent_given:
            raise ValueError("Explicit consent_given=True is required to store farm profile data.")
        return self
