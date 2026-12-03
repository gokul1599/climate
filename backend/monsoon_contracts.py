"""Canonical Phase 3 Monsoon Intelligence & Extreme Event Intelligence contracts.

Reuses TemporalClass, QualityFlag, and ProvenanceMeta from backend.contracts
without duplicating provenance schemas.
"""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.contracts import ProvenanceMeta, QualityFlag, TemporalClass
from backend.weather_contracts import LocationMetadata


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


class ScientificClassification(str, Enum):
    OFFICIAL_SOURCE = "OFFICIAL_SOURCE"
    OBSERVED = "OBSERVED"
    MODEL_FORECAST = "MODEL_FORECAST"
    DERIVED_INDICATOR = "DERIVED_INDICATOR"
    HISTORICAL_ANALYSIS = "HISTORICAL_ANALYSIS"
    EXPERIMENTAL_RISK = "EXPERIMENTAL_RISK"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class HazardCategory(str, Enum):
    EXTREME_RAINFALL = "EXTREME_RAINFALL"
    CYCLONE = "CYCLONE"
    HEATWAVE = "HEATWAVE"
    COLD_WAVE = "COLD_WAVE"
    DROUGHT = "DROUGHT"
    SEVERE_THUNDERSTORM_WIND = "SEVERE_THUNDERSTORM_WIND"


class EventLifecycleState(str, Enum):
    """Internal MonsoonVerse event lifecycle state (not an official IMD warning category)."""

    MONITORING = "MONITORING"
    WATCH = "WATCH"
    WARNING = "WARNING"
    ACTIVE = "ACTIVE"
    UPDATED = "UPDATED"
    EXPIRED = "EXPIRED"
    CLOSED = "CLOSED"


class MonsoonBulletinRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    bulletin_id: str
    bulletin_type: str  # onset | withdrawal | progression | active_break | seasonal_summary
    classification: ScientificClassification
    declaration_status: str  # DECLARED | NOT_DECLARED | NOT_CONFIGURED | EXPERIMENTAL
    region_name: str
    announced_at_utc: datetime | None = None
    effective_date: str | None = None
    source_name: str
    source_url: str | None = None
    original_text: str | None = None
    methodology: str | None = None
    uncertainty_note: str | None = None
    provenance: ProvenanceMeta

    @field_validator("announced_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime | None:
        return _ensure_utc(v, info.field_name)  # type: ignore[arg-type]


class RainfallAggregateRecord(BaseModel):
    region_key: str
    region_name: str
    region_type: str  # national | state | subdivision | district | location
    period_kind: str  # daily | weekly | monthly | seasonal
    period_start: str
    period_end: str
    area_weighted_mm: float | None = None
    unit: str = "mm"
    valid_samples: int = Field(..., ge=0)
    expected_samples: int = Field(..., ge=0)
    missing_coverage_pct: float = Field(..., ge=0.0, le=100.0)
    spatial_aggregation_method: str
    temporal_accumulation_rule: str
    classification: ScientificClassification
    source_name: str
    provenance: ProvenanceMeta


class RainfallAnomalyRecord(BaseModel):
    region_key: str
    region_name: str
    region_type: str
    calendar_interval: str
    observed_or_forecast_mm: float | None = None
    climatology_normal_mm: float | None = None
    climatology_std_mm: float | None = None
    absolute_departure_mm: float | None = None
    percentage_departure: float | None = None
    standardized_anomaly: float | None = None
    baseline_period: str | None = None
    historical_dataset: str | None = None
    computation_method: str
    sample_coverage_pct: float = Field(..., ge=0.0, le=100.0)
    classification: ScientificClassification
    reason: str | None = None
    provenance: ProvenanceMeta


class ActiveBreakAssessment(BaseModel):
    domain_name: str
    status: str  # ACTIVE | BREAK | NORMAL | INSUFFICIENT_DATA
    classification: ScientificClassification
    meteorological_definition: str
    variables_used: list[str]
    spatial_domain: str
    thresholds: str
    persistence_requirement: str
    temporal_resolution: str
    validation_methodology: str
    limitations: str
    consecutive_days_observed: int = Field(default=0, ge=0)
    standardized_index: float | None = None
    is_official_imd_declaration: bool = False
    reason: str | None = None
    provenance: ProvenanceMeta


class AtmosphericIndicatorRecord(BaseModel):
    indicator_id: str
    indicator_name: str
    region_key: str
    valid_time_utc: datetime | None = None
    value: float | None = None
    unit: str
    classification: ScientificClassification
    variables_used: list[str]
    equations: str
    pressure_integration: str
    pressure_levels_hpa: list[int] = Field(default_factory=list)
    preprocessing: str
    spatial_resolution: str
    temporal_resolution: str
    missing_inputs: list[str] = Field(default_factory=list)
    reason: str | None = None
    provenance: ProvenanceMeta

    @field_validator("valid_time_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime | None:
        return _ensure_utc(v, info.field_name)  # type: ignore[arg-type]


class CycloneTrackPoint(BaseModel):
    point_type: str  # OBSERVED_POSITION | FORECAST_POSITION
    valid_time_utc: datetime
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    max_wind_kt: float | None = Field(default=None, ge=0.0)
    central_pressure_hpa: float | None = Field(default=None, gt=0.0)
    category: str | None = None
    cone_radius_km: float | None = Field(default=None, ge=0.0)
    classification: ScientificClassification

    @field_validator("valid_time_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class CycloneEventRecord(BaseModel):
    cyclone_id: str
    name: str
    basin: str = "North Indian Ocean"
    classification: ScientificClassification
    lifecycle_state: EventLifecycleState
    issuer: str
    issue_time_utc: datetime | None = None
    valid_time_utc: datetime | None = None
    affected_regions: list[str] = Field(default_factory=list)
    bulletin_url: str | None = None
    track: list[CycloneTrackPoint] = Field(default_factory=list)
    disclaimer: str
    provenance: ProvenanceMeta

    @field_validator("issue_time_utc", "valid_time_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime | None:
        return _ensure_utc(v, info.field_name)  # type: ignore[arg-type]


class HazardEventUpdate(BaseModel):
    updated_at_utc: datetime
    lifecycle_state: EventLifecycleState
    severity: str
    summary: str
    source_bulletin_id: str | None = None

    @field_validator("updated_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class HazardEventRecord(BaseModel):
    model_config = ConfigDict(extra="allow")

    event_id: str
    dedupe_key: str
    hazard_category: HazardCategory
    title: str
    classification: ScientificClassification
    is_official: bool
    lifecycle_state: EventLifecycleState
    lifecycle_note: str = "Internal MonsoonVerse lifecycle state; not an official warning category."
    severity: str
    methodology: str
    region_name: str
    district_name: str | None = None
    provider_id: str
    issue_time_utc: datetime
    valid_from_utc: datetime
    valid_to_utc: datetime
    updated_at_utc: datetime
    observed_start_utc: datetime | None = None
    source_bulletin: str | None = None
    forecast_run_id: int | None = None
    confidence_or_uncertainty: str | None = None
    data_coverage_pct: float = Field(..., ge=0.0, le=100.0)
    quality_flags: list[QualityFlag] = Field(default_factory=list)
    history: list[HazardEventUpdate] = Field(default_factory=list)
    disclaimer: str
    provenance: ProvenanceMeta

    @field_validator(
        "issue_time_utc",
        "valid_from_utc",
        "valid_to_utc",
        "updated_at_utc",
        "observed_start_utc",
        mode="before",
    )
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime | None:
        return _ensure_utc(v, info.field_name)  # type: ignore[arg-type]

    @model_validator(mode="after")
    def _validate_official_flag(self) -> "HazardEventRecord":
        if self.is_official and self.classification != ScientificClassification.OFFICIAL_SOURCE:
            raise ValueError("is_official=True requires classification=OFFICIAL_SOURCE")
        if self.valid_to_utc < self.valid_from_utc:
            raise ValueError("valid_to_utc cannot precede valid_from_utc")
        return self


class ScientificEvidencePackage(BaseModel):
    package_id: str
    topic: str
    region_key: str
    generated_at_utc: datetime
    is_officially_declared: bool
    classification: ScientificClassification
    findings: list[dict[str, Any]]
    supporting_sources: list[str]
    circulation_indicators: list[dict[str, Any]]
    missing_data_disclosures: list[str]
    uncertainty_assessment: str
    disclaimer: str

    @field_validator("generated_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res
