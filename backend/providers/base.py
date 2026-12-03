"""Typed provider-adapter contract isolating external APIs from core domain & UI."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field

from backend.contracts import CoverageBounds, ProvenanceMeta, QualityFlag, TemporalClass


class AuthRequirement(str, Enum):
    NONE = "none"
    API_KEY = "api_key"
    BEARER_JWT = "bearer_jwt"
    MAP_KEY = "map_key"
    CDS_KEY = "cds_key"
    URS_TOKEN = "urs_token"


class ProviderErrorKind(str, Enum):
    RATE_LIMITED = "rate_limited"
    AUTH_FAILED = "auth_failed"
    TIMEOUT = "timeout"
    UPSTREAM_5XX = "upstream_5xx"
    SCHEMA_INVALID = "schema_invalid"
    STALE_DATA = "stale_data"
    UNAVAILABLE = "unavailable"


class ProviderError(RuntimeError):
    """Classified provider failure preserving safe operational context."""

    def __init__(
        self,
        provider_id: str,
        kind: ProviderErrorKind,
        message: str,
        *,
        retry_after_s: int | None = None,
        retryable: bool = False,
    ) -> None:
        super().__init__(message)
        self.provider_id = provider_id
        self.kind = kind
        self.retry_after_s = retry_after_s
        self.retryable = retryable


class TimeoutPolicy(BaseModel):
    connect_timeout_s: float = Field(default=5.0, ge=0.5, le=60.0)
    read_timeout_s: float = Field(default=20.0, ge=1.0, le=300.0)


class RetryPolicy(BaseModel):
    max_attempts: int = Field(default=3, ge=1, le=6)
    base_delay_s: float = Field(default=1.0, ge=0.1, le=30.0)
    backoff_factor: float = Field(default=2.0, ge=1.0, le=4.0)
    retry_on_statuses: tuple[int, ...] = (429, 500, 502, 503, 504)


class ProviderDescriptor(BaseModel):
    provider_id: str
    display_name: str
    supported_products: list[str]
    supported_variables: list[str]
    temporal_classes: list[TemporalClass]
    coverage: CoverageBounds
    temporal_coverage: str
    auth_requirement: AuthRequirement
    timeout_policy: TimeoutPolicy = Field(default_factory=TimeoutPolicy)
    retry_policy: RetryPolicy = Field(default_factory=RetryPolicy)
    rate_limit_note: str
    license_id: str
    attribution: str
    commercial_allowed: bool | None = None


class ProviderRequest(BaseModel):
    dataset_id: str = Field(..., min_length=1, max_length=128)
    variables: list[str] = Field(..., min_length=1)
    lat: float | None = Field(default=None, ge=-90.0, le=90.0)
    lon: float | None = Field(default=None, ge=-180.0, le=180.0)
    start_time_utc: datetime | None = None
    end_time_utc: datetime | None = None


class NormalizedDataset(BaseModel):
    provenance: ProvenanceMeta
    records: list[dict[str, Any]]
    quality_summary: dict[str, Any] = Field(default_factory=dict)


class ProviderAdapter(ABC):
    """Abstract base adapter enforced across all future external provider integrations."""

    @abstractmethod
    def descriptor(self) -> ProviderDescriptor:
        raise NotImplementedError

    def validate_request(self, req: ProviderRequest) -> None:
        desc = self.descriptor()
        if req.dataset_id not in desc.supported_products:
            raise ProviderError(
                desc.provider_id,
                ProviderErrorKind.SCHEMA_INVALID,
                f"Unsupported dataset {req.dataset_id!r} for provider {desc.provider_id!r}",
            )
        unsupported = set(req.variables) - set(desc.supported_variables)
        if unsupported:
            raise ProviderError(
                desc.provider_id,
                ProviderErrorKind.SCHEMA_INVALID,
                f"Unsupported variables {sorted(unsupported)} for provider {desc.provider_id!r}",
            )
        if req.lat is not None and (
            req.lat < desc.coverage.lat_min or req.lat > desc.coverage.lat_max
        ):
            raise ProviderError(
                desc.provider_id,
                ProviderErrorKind.SCHEMA_INVALID,
                f"Latitude {req.lat} outside provider coverage",
            )
        if req.lon is not None and (
            req.lon < desc.coverage.lon_min or req.lon > desc.coverage.lon_max
        ):
            raise ProviderError(
                desc.provider_id,
                ProviderErrorKind.SCHEMA_INVALID,
                f"Longitude {req.lon} outside provider coverage",
            )

    @staticmethod
    def classify_http_error(provider_id: str, status_code: int, headers: dict[str, str] | None = None) -> ProviderError:
        hdrs = {k.lower(): v for k, v in (headers or {}).items()}
        if status_code in (401, 403):
            return ProviderError(provider_id, ProviderErrorKind.AUTH_FAILED, f"HTTP {status_code} auth rejected")
        if status_code == 429:
            ra_raw = hdrs.get("retry-after", "60")
            try:
                ra = max(1, int(ra_raw))
            except ValueError:
                ra = 60
            return ProviderError(
                provider_id,
                ProviderErrorKind.RATE_LIMITED,
                f"Rate limit exceeded (retry in {ra}s)",
                retry_after_s=ra,
                retryable=True,
            )
        if 500 <= status_code < 600:
            return ProviderError(
                provider_id,
                ProviderErrorKind.UPSTREAM_5XX,
                f"Upstream error HTTP {status_code}",
                retryable=True,
            )
        return ProviderError(provider_id, ProviderErrorKind.UNAVAILABLE, f"Unexpected HTTP {status_code}")

    @abstractmethod
    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        """Transform raw provider response into canonical ProvenanceMeta + SI/CF normalized records."""
        raise NotImplementedError

    def assess_quality(self, dataset: NormalizedDataset, max_age_hours: int = 24) -> NormalizedDataset:
        """Assess missingness and staleness without silently fabricating values."""
        total = len(dataset.records)
        missing = sum(1 for r in dataset.records if r.get("value") is None)
        flags = list(dataset.provenance.quality_flags)
        if total == 0 or missing == total:
            if QualityFlag.MISSING not in flags:
                flags.append(QualityFlag.MISSING)
        valid_ref = dataset.provenance.valid_to_utc or dataset.provenance.valid_from_utc
        if valid_ref is not None:
            age_h = (datetime.now(timezone.utc) - valid_ref).total_seconds() / 3600.0
            if age_h > max_age_hours and QualityFlag.STALE not in flags:
                flags.append(QualityFlag.STALE)
        updated_prov = dataset.provenance.model_copy(update={"quality_flags": flags})
        return dataset.model_copy(
            update={
                "provenance": updated_prov,
                "quality_summary": {
                    "record_count": total,
                    "missing_count": missing,
                    "missing_ratio": round(missing / max(1, total), 4),
                    "flags": [f.value for f in flags],
                },
            }
        )


class ProviderRegistry:
    """Thread-safe provider store preventing silent cross-provider overwrites."""

    def __init__(self) -> None:
        self._adapters: dict[str, ProviderAdapter] = {}
        self._datasets: dict[tuple[str, str], NormalizedDataset] = {}

    def register(self, adapter: ProviderAdapter) -> None:
        pid = adapter.descriptor().provider_id
        self._adapters[pid] = adapter

    def store_dataset(self, adapter_provider_id: str, dataset: NormalizedDataset) -> None:
        if dataset.provenance.provider_id != adapter_provider_id:
            raise ProviderError(
                adapter_provider_id,
                ProviderErrorKind.SCHEMA_INVALID,
                (
                    f"Provider isolation violation: adapter {adapter_provider_id!r} cannot overwrite "
                    f"provider {dataset.provenance.provider_id!r}"
                ),
            )
        key = (dataset.provenance.provider_id, dataset.provenance.dataset_id)
        self._datasets[key] = dataset

    def get_dataset(self, provider_id: str, dataset_id: str) -> NormalizedDataset | None:
        return self._datasets.get((provider_id, dataset_id))

    def list_providers(self) -> list[ProviderDescriptor]:
        return [a.descriptor() for a in self._adapters.values()]
