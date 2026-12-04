"""Canonical Phase 2 operational weather, warning, trust, and verification contracts."""
from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from backend.contracts import ProvenanceMeta, QualityFlag, TemporalClass


class ProviderHealthState(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    UNAVAILABLE = "UNAVAILABLE"
    NOT_CONFIGURED = "NOT_CONFIGURED"


class WarningKind(str, Enum):
    OFFICIAL_WARNING = "official_warning"
    MODEL_DERIVED_RISK = "model_derived_risk"
    INFORMATIONAL = "informational"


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


class LocationMetadata(BaseModel):
    location_key: str = Field(..., min_length=1, max_length=64)
    canonical_name: str = Field(..., min_length=1, max_length=128)
    state: str = Field(default="India", max_length=128)
    district: str | None = Field(default=None, max_length=128)
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    timezone_name: str = Field(default="Asia/Kolkata", max_length=64)


class ObservationPoint(BaseModel):
    model_config = ConfigDict(extra="allow")

    provider_id: str
    station_id: str
    station_name: str | None = None
    location_key: str | None = None
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    distance_km: float | None = Field(default=None, ge=0.0)
    observed_at_utc: datetime
    measurement_period_note: str | None = None
    location_timezone: str = "Asia/Kolkata"
    variable: str
    value: float | None = None
    unit: str
    original_value: float | None = None
    original_unit: str | None = None
    quality_flag: QualityFlag = QualityFlag.VALID
    temporal_class: Literal[TemporalClass.OBSERVATION] = TemporalClass.OBSERVATION
    provenance: ProvenanceMeta

    @field_validator("observed_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res


class ForecastPoint(BaseModel):
    model_config = ConfigDict(extra="allow")

    provider_id: str
    dataset_id: str
    model_id: str
    model_version: str
    location_key: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    location_timezone: str = "Asia/Kolkata"
    init_time_utc: datetime
    valid_time_utc: datetime
    ingested_at_utc: datetime
    lead_hours: int = Field(..., ge=0)
    accumulation_interval_hours: int | None = Field(default=None, ge=0)
    variable: str
    value: float | None = None
    unit: str
    original_value: float | None = None
    original_unit: str | None = None
    quality_flag: QualityFlag = QualityFlag.VALID
    temporal_class: Literal[TemporalClass.FORECAST] = TemporalClass.FORECAST
    provenance: ProvenanceMeta
    snapshot_hash: str | None = None

    @field_validator("init_time_utc", "valid_time_utc", "ingested_at_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res

    @model_validator(mode="after")
    def _check_times_and_lead(self) -> "ForecastPoint":
        expected_lead_h = int(round((self.valid_time_utc - self.init_time_utc).total_seconds() / 3600.0))
        if expected_lead_h < 0:
            raise ValueError("valid_time_utc cannot precede init_time_utc")
        if abs(expected_lead_h - self.lead_hours) > 1:
            raise ValueError(f"lead_hours ({self.lead_hours}) mismatches init/valid difference ({expected_lead_h})")
        return self


class WeatherWarningRecord(BaseModel):
    warning_id: str
    provider_id: str
    issuer: str
    severity: str
    kind: WarningKind
    region_name: str
    district_name: str | None = None
    headline: str
    original_text: str
    issued_at_utc: datetime
    valid_from_utc: datetime
    valid_to_utc: datetime
    source_url: str | None = None
    provenance: ProvenanceMeta

    @field_validator("issued_at_utc", "valid_from_utc", "valid_to_utc", mode="before")
    @classmethod
    def _val_utc(cls, v: object, info) -> datetime:
        res = _ensure_utc(v, info.field_name)  # type: ignore[arg-type]
        assert res is not None
        return res

    @model_validator(mode="after")
    def _check_window(self) -> "WeatherWarningRecord":
        if self.valid_to_utc < self.valid_from_utc:
            raise ValueError("warning valid_to_utc must be >= valid_from_utc")
        return self


class ProviderStatusSnapshot(BaseModel):
    provider_id: str
    display_name: str
    state: ProviderHealthState
    license_id: str
    attribution: str
    commercial_allowed: bool | None = None
    verification_level: Literal[
        "LIVE API VERIFIED",
        "MOCK VERIFIED",
        "CODE IMPLEMENTED",
        "BLOCKED BY CREDENTIALS OR INFRASTRUCTURE",
    ]
    last_success_at_utc: datetime | None = None
    last_failure_at_utc: datetime | None = None
    last_data_at_utc: datetime | None = None
    latency_ms: float | None = None
    error_category: str | None = None
    retry_count: int = 0
    detail: str | None = None


class MultiModelSpreadPoint(BaseModel):
    valid_time_utc: datetime
    variable: str
    unit: str
    model_count: int
    min_value: float
    max_value: float
    mean_value: float
    spread_range: float
    models_present: list[str]
    missing_models: list[str]
    disclaimer: str = (
        "Multi-model spread shows model disagreement across compatible valid times only; "
        "a small-model range is NOT a statistically calibrated probability interval."
    )


class VerificationMetricReport(BaseModel):
    status: Literal["INSUFFICIENT_VERIFICATION_DATA", "VERIFIED"]
    provider_id: str
    model_id: str
    observation_source: str | None = None
    location_key: str
    variable: str
    lead_hours: int | None = None
    threshold_mm: float | None = None
    matched_samples: int
    min_required_samples: int = 20
    missing_data_rate: float | None = None
    evaluation_window_utc: list[str] = Field(default_factory=list)
    mae: float | None = None
    rmse: float | None = None
    bias: float | None = None
    correlation: float | None = None
    csi: float | None = None
    pod: float | None = None
    far: float | None = None
    brier_score: float | None = None
    crps: float | None = None
    reason: str


def convert_to_canonical_display(variable: str, value: float, source_unit: str) -> tuple[float, str]:
    """Normalize raw meteorological units while keeping caller free to retain original unit."""
    u = source_unit.strip()
    if variable in ("t2m", "td2m", "temp") and u == "K":
        return round(value - 273.15, 3), "degC"
    if variable in ("msl", "prmsl", "pressure") and u == "Pa":
        return round(value / 100.0, 2), "hPa"
    if variable in ("tp", "prate") and u in ("kg/m2/s", "kg m-2 s-1", "kg m**-2 s**-1"):
        # Rate kg/m2/s == mm/s -> mm/h (*3600)
        return round(max(0.0, value * 3600.0), 4), "mm/h"
    if variable == "tp" and u == "m":
        return round(max(0.0, value * 1000.0), 3), "mm"
    if variable == "tp" and u in ("mm", "mm/h", "mm/day"):
        return round(max(0.0, value), 3), u
    if variable in ("wind_speed", "u10", "v10") and u in ("km/h", "kmh"):
        return round(value / 3.6, 3), "m/s"
    return round(value, 4), u
