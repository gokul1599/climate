"""Canonical Phase 8 Unified Forecast Archival, Observation Harmonisation & Verification Contracts.

Extends backend.contracts and backend.phase6_contracts without duplicating provenance models.
Strictly separates: init_time_utc, valid_time_utc, valid_interval_start/end, obs_reporting_interval, ingested_at_utc.
"""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.contracts import QualityFlag


class ForecastJobStatus(str, Enum):
    SCHEDULED = "SCHEDULED"
    WAITING_FOR_PROVIDER = "WAITING_FOR_PROVIDER"
    DOWNLOADING = "DOWNLOADING"
    DECODING = "DECODING"
    VALIDATING = "VALIDATING"
    PERSISTING = "PERSISTING"
    COMPLETED = "COMPLETED"
    PARTIAL = "PARTIAL"
    RETRY_PENDING = "RETRY_PENDING"
    FAILED = "FAILED"
    EXPIRED = "EXPIRED"


class ObservationReportingInterval(str, Enum):
    UTC_INSTANT_SYNOP = "UTC_INSTANT_SYNOP"
    UTC_CALENDAR_DAY = "UTC_CALENDAR_DAY"
    LOCAL_STANDARD_DAY = "LOCAL_STANDARD_DAY"
    LOCAL_CLIMATOLOGICAL_DAY = "LOCAL_CLIMATOLOGICAL_DAY"
    SYNOPTIC_24H_PERIOD = "SYNOPTIC_24H_PERIOD"
    SYNOPTIC_24H_PERIOD_VERIFIED = "SYNOPTIC_24H_PERIOD_VERIFIED"
    SSOD_V2_INTERVAL_VERIFIED = "SSOD_V2_INTERVAL_VERIFIED"
    PARTIAL_DAY_ACCUMULATION = "PARTIAL_DAY_ACCUMULATION"
    MULTI_DAY_ACCUMULATION = "MULTI_DAY_ACCUMULATION"
    UNKNOWN_REPORTING_INTERVAL = "UNKNOWN_REPORTING_INTERVAL"
    SOURCE_INTERVAL_UNVERIFIED = "SOURCE_INTERVAL_UNVERIFIED"


class ObservationMaturityStatus(str, Enum):
    PROVISIONAL = "PROVISIONAL"
    FINAL = "FINAL"


class Phase8TrustState(str, Enum):
    COLLECTING_FORECASTS = "COLLECTING_FORECASTS"
    WAITING_FOR_OBSERVATIONS = "WAITING_FOR_OBSERVATIONS"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    PROVISIONAL_VERIFICATION = "PROVISIONAL_VERIFICATION"
    VERIFIED = "VERIFIED"
    SUPERSEDED = "SUPERSEDED"
    INVALID_MATCHES = "INVALID_MATCHES"
    SOURCE_INTERVAL_UNVERIFIED = "SOURCE_INTERVAL_UNVERIFIED"


class UnifiedForecastPoint(BaseModel):
    run_id: str
    provider_id: str
    model_id: str
    cycle_label: str
    dataset_id: str
    init_time_utc: datetime
    reference_time_utc: datetime
    ingested_at_utc: datetime
    lead_hours: int = Field(..., ge=0)
    valid_time_utc: datetime
    valid_interval_start_utc: datetime | None = None
    valid_interval_end_utc: datetime | None = None
    accumulation_hours: int | None = None
    temporal_aggregation: str = "instantaneous"
    station_id: str
    location_key: str
    station_lat: float
    station_lon: float
    station_elevation_m: float | None = None
    grid_resolution: str
    grid_lat: float
    grid_lon: float
    grid_distance_km: float
    spatial_method: str
    variable: str
    source_param: str
    value: float | None = None
    native_value: float | None = None
    native_unit: str
    unit: str
    nearest_diagnostic_value: float | None = None
    quality_flag: QualityFlag = QualityFlag.VALID
    license_id: str
    attribution: str
    artifact_uri: str | None = None
    artifact_sha256: str | None = None
    processing_version: str = "phase8-1.0"


class ForecastArchiveIngestRequest(BaseModel):
    provider_id: str = Field(default="noaa-gfs", pattern="^(noaa-gfs|ecmwf-open-data)$")
    lead_hours: list[int] = Field(default_factory=lambda: [0, 3, 6, 12, 18, 24, 36, 48])
    primary_cycle_only: bool = False
