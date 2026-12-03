"""Canonical Phase 6 Unified Climate Data, Provider Registry, Ingestion & Verification Contracts.

Extends existing ProvenanceMeta, QualityFlag, and TemporalClass from backend.contracts
without duplicating provenance schemas.
"""
from __future__ import annotations

from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field, field_validator

from backend.contracts import ProvenanceMeta, QualityFlag, TemporalClass


class UnifiedProviderStatus(str, Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    NOT_CONFIGURED = "NOT_CONFIGURED"
    ACCESS_REQUIRES_CREDENTIALS = "ACCESS_REQUIRES_CREDENTIALS"
    RATE_LIMITED = "RATE_LIMITED"
    PROVIDER_UNAVAILABLE = "PROVIDER_UNAVAILABLE"
    INVALID_RESPONSE = "INVALID_RESPONSE"
    INSUFFICIENT_COVERAGE = "INSUFFICIENT_COVERAGE"


class CentralProviderEntry(BaseModel):
    provider_id: str
    display_name: str
    supported_products: list[str]
    supported_variables: list[str]
    access_method: str
    auth_required: bool
    credentials_configured: bool
    license_id: str
    attribution: str
    expected_update_frequency: str
    expected_data_latency: str
    geographic_coverage: str
    spatial_resolution: str
    temporal_resolution: str
    data_format: str
    health_status: UnifiedProviderStatus
    last_attempted_at_utc: datetime | None = None
    last_success_at_utc: datetime | None = None
    last_validated_at_utc: datetime | None = None
    failure_reason: str | None = None
    retry_policy: str = "bounded_exponential_backoff_max_3"


class HistoricalIngestRequest(BaseModel):
    provider_id: str = Field(default="nasa-power", pattern="^(nasa-power|copernicus-cds-era5|copernicus-cds-era5-land)$")
    location_key: str = Field(default="mumbai", min_length=1, max_length=64)
    start_date: date
    end_date: date
    variables: list[str] = Field(default_factory=lambda: ["t2m", "t2m_max", "t2m_min", "tp", "rh"])


class HistoricalIngestionJobRecord(BaseModel):
    job_id: str
    provider_id: str
    dataset_id: str
    location_key: str
    variables: list[str]
    start_date: str
    end_date: str
    status: str  # QUEUED | RUNNING | COMPLETED | FAILED | ACCESS_REQUIRES_CREDENTIALS
    retry_count: int = 0
    error_category: str | None = None
    progress_pct: int = Field(default=0, ge=0, le=100)
    output_uri: str | None = None
    output_sha256: str | None = None
    records_ingested: int = 0
    created_at_utc: datetime
    completed_at_utc: datetime | None = None
    provenance: ProvenanceMeta | None = None


class UnifiedClimatePoint(BaseModel):
    provider_id: str
    dataset_id: str
    location_key: str
    lat: float = Field(..., ge=-90.0, le=90.0)
    lon: float = Field(..., ge=-180.0, le=180.0)
    valid_date: str
    variable: str
    value: float | None = None
    unit: str
    temporal_class: TemporalClass
    provisional_status: str = "final"
    quality_flag: QualityFlag = QualityFlag.VALID
    provenance: ProvenanceMeta


class VerificationSegmentSummary(BaseModel):
    status: str  # INSUFFICIENT_VERIFICATION_DATA | VERIFIED
    provider_id: str
    model_id: str
    observation_source: str | None = None
    location_key: str
    variable: str
    lead_hours: int | None = None
    matched_samples: int = Field(..., ge=0)
    min_required_samples: int = Field(default=20, ge=1)
    missing_data_rate: float | None = None
    evaluation_window_utc: list[str] = Field(default_factory=list)
    mae: float | None = None
    rmse: float | None = None
    bias: float | None = None
    correlation: float | None = None
    csi: float | None = None
    pod: float | None = None
    far: float | None = None
    methodology_version: str = "phase6-verify-1.0"
    reason: str | None = None
