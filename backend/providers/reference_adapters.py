"""Mockable Phase 1 reference adapters validating normalization without calling real external APIs."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.providers.base import (
    AuthRequirement,
    NormalizedDataset,
    ProviderAdapter,
    ProviderDescriptor,
    ProviderError,
    ProviderErrorKind,
    ProviderRequest,
)


class IMDPointObservationAdapter(ProviderAdapter):
    """Schema & normalization adapter for India Meteorological Department station observations."""

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            provider_id="imd-india",
            display_name="India Meteorological Department (Reference Adapter)",
            supported_products=["aws-current-weather", "district-warning"],
            supported_variables=["t2m", "tp", "wind_speed", "msl"],
            temporal_classes=[TemporalClass.OBSERVATION],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="Real-time / hourly AWS/ARG (when portal keys configured)",
            auth_requirement=AuthRequirement.BEARER_JWT,
            rate_limit_note="Portal API key + JWT + PROD static IP registration required",
            license_id="IMD-Portal-Terms",
            attribution="India Meteorological Department (IMD)",
            commercial_allowed=None,
        )

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        obs_list = raw_payload.get("observations")
        if not isinstance(obs_list, list):
            raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Missing 'observations' list")

        ist = timezone(timedelta(hours=5, minutes=30))
        norm_records: list[dict[str, Any]] = []
        latest_valid: datetime | None = None

        for item in obs_list:
            if not isinstance(item, dict) or "observed_ist" not in item or "station_id" not in item:
                raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Invalid observation record")
            raw_ts = str(item["observed_ist"])
            try:
                parsed = datetime.fromisoformat(raw_ts)
                if parsed.tzinfo is None:
                    parsed = parsed.replace(tzinfo=ist)
                valid_utc = parsed.astimezone(timezone.utc)
            except ValueError as exc:
                raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, f"Invalid timestamp {raw_ts}") from exc

            if latest_valid is None or valid_utc > latest_valid:
                latest_valid = valid_utc

            if "temp_c" in req.variables or "t2m" in req.variables:
                val = item.get("temp_c")
                norm_records.append(
                    {
                        "station_id": str(item["station_id"]),
                        "variable": "t2m",
                        "units": "degC",
                        "value": float(val) if val is not None else None,
                        "valid_utc": valid_utc.isoformat(),
                    }
                )
            if "tp" in req.variables:
                rain = item.get("rainfall_mm")
                norm_records.append(
                    {
                        "station_id": str(item["station_id"]),
                        "variable": "tp",
                        "units": "mm",
                        "value": float(rain) if rain is not None else None,
                        "valid_utc": valid_utc.isoformat(),
                    }
                )

        prov = ProvenanceMeta(
            provider_id="imd-india",
            dataset_id=req.dataset_id,
            variable=",".join(req.variables),
            units="degC" if "t2m" in req.variables else "mm",
            geographic_coverage=INDIA_DOMAIN_BOUNDS,
            spatial_resolution="station",
            temporal_resolution="hourly",
            temporal_class=TemporalClass.OBSERVATION,
            valid_from_utc=latest_valid,
            valid_to_utc=latest_valid,
            ingested_at_utc=datetime.now(timezone.utc),
            source_timezone="Asia/Kolkata",
            license_id="IMD-Portal-Terms",
            attribution="India Meteorological Department (IMD)",
            unavailable_fields=[] if latest_valid is not None else ["valid_from_utc"],
        )
        return self.assess_quality(NormalizedDataset(provenance=prov, records=norm_records))


class ECMWFOpenForecastAdapter(ProviderAdapter):
    """Schema & normalization adapter for ECMWF IFS/AIFS Open Data forecast fields."""

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            provider_id="ecmwf-open-data",
            display_name="ECMWF Open Data (IFS/AIFS Reference Adapter)",
            supported_products=["ifs-0p25-india", "aifs-0p25-india"],
            supported_variables=["t2m", "tp", "u10", "v10", "msl", "tcwv"],
            temporal_classes=[TemporalClass.FORECAST],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="00/06/12/18 UTC operational cycles (+0h..+240h)",
            auth_requirement=AuthRequirement.NONE,
            rate_limit_note="Open data fair-share polite concurrency; subset on worker",
            license_id="CC-BY-4.0",
            attribution="ECMWF Open Data (CC BY 4.0)",
            commercial_allowed=True,
        )

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        issue_raw = raw_payload.get("issued_utc")
        steps = raw_payload.get("steps")
        if not issue_raw or not isinstance(steps, list):
            raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "Missing issued_utc or steps")

        issued_dt = datetime.fromisoformat(str(issue_raw).replace("Z", "+00:00"))
        if issued_dt.tzinfo is None:
            raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "issued_utc must have timezone")

        norm_records: list[dict[str, Any]] = []
        max_valid: datetime | None = None
        for step in steps:
            if not isinstance(step, dict) or "lead_hours" not in step:
                raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "Malformed forecast step")
            lead_h = int(step["lead_hours"])
            valid_dt = (issued_dt + timedelta(hours=lead_h)).astimezone(timezone.utc)
            if max_valid is None or valid_dt > max_valid:
                max_valid = valid_dt
            # Convert SI units K -> degC and Pa -> hPa explicitly if supplied
            for var in req.variables:
                val = step.get(var)
                out_unit = "K"
                if var == "t2m" and val is not None:
                    val = round(float(val) - 273.15, 3)
                    out_unit = "degC"
                elif var == "msl" and val is not None:
                    val = round(float(val) / 100.0, 3)
                    out_unit = "hPa"
                elif var == "tp" and val is not None:
                    val = max(0.0, float(val))
                    out_unit = "mm/day"
                norm_records.append(
                    {
                        "lead_hours": lead_h,
                        "valid_utc": valid_dt.isoformat(),
                        "variable": var,
                        "units": out_unit,
                        "value": val,
                    }
                )

        prov = ProvenanceMeta(
            provider_id="ecmwf-open-data",
            dataset_id=req.dataset_id,
            variable=",".join(req.variables),
            units="degC" if "t2m" in req.variables else "mm/day",
            geographic_coverage=INDIA_DOMAIN_BOUNDS,
            spatial_resolution="0.25 deg",
            temporal_resolution="6-hourly",
            temporal_class=TemporalClass.FORECAST,
            reference_time_utc=issued_dt.astimezone(timezone.utc),
            valid_from_utc=issued_dt.astimezone(timezone.utc),
            valid_to_utc=max_valid,
            ingested_at_utc=datetime.now(timezone.utc),
            source_timezone="UTC",
            license_id="CC-BY-4.0",
            attribution="ECMWF Open Data (CC BY 4.0)",
            quality_flags=[QualityFlag.VALID],
        )
        return self.assess_quality(NormalizedDataset(provenance=prov, records=norm_records), max_age_hours=48)
