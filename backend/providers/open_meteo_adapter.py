"""Optional replaceable Open-Meteo Multi-Model Adapter.

CRITICAL LICENSING GUARD:
Open-Meteo Free API is CC BY 4.0 STRICTLY FOR NON-COMMERCIAL USE.
Unless `MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true` (dev/eval) OR a paid
`OPEN_METEO_API_KEY` is configured, this adapter fails closed as NOT_CONFIGURED
to prevent accidental commercial non-compliance in production deployments.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, TemporalClass
from backend.providers.base import (
    AuthRequirement,
    NormalizedDataset,
    ProviderAdapter,
    ProviderDescriptor,
    ProviderError,
    ProviderErrorKind,
    ProviderRequest,
)
from backend.providers.catalog_loader import bounded_http_get, get_provider_config
from backend.weather_contracts import ForecastPoint, LocationMetadata


class OpenMeteoComparatorAdapter(ProviderAdapter):
    """Optional non-commercial / paid API multi-model weather comparator."""

    def __init__(self) -> None:
        self._cfg = get_provider_config("open-meteo")

    @staticmethod
    def is_enabled() -> bool:
        api_key = (os.environ.get("OPEN_METEO_API_KEY") or "").strip()
        if api_key:
            return True
        env = (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower()
        allow_nc = (os.environ.get("MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        return env != "production" and allow_nc

    def descriptor(self) -> ProviderDescriptor:
        has_commercial_key = bool((os.environ.get("OPEN_METEO_API_KEY") or "").strip())
        return ProviderDescriptor(
            provider_id="open-meteo",
            display_name=self._cfg.get("display_name", "Open-Meteo (Optional Eval Comparator)"),
            supported_products=["best_match", "ecmwf_ifs025", "gfs_seamless"],
            supported_variables=["t2m", "rh", "tp", "wind_speed", "wind_dir_deg", "msl", "tcc"],
            temporal_classes=[TemporalClass.FORECAST],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="Hourly + 7-10 day multi-model forecasts (optional comparator)",
            auth_requirement=AuthRequirement.API_KEY if has_commercial_key else AuthRequirement.NONE,
            rate_limit_note="Free tier non-commercial (<10k req/day); commercial requires paid key",
            license_id=self._cfg.get("license_id", "CC-BY-4.0-NonCommercial-FreeTier"),
            attribution=self._cfg.get("attribution", "Weather data by Open-Meteo.com"),
            commercial_allowed=has_commercial_key,
        )

    def fetch_live_forecast(
        self,
        location: LocationMetadata,
        *,
        model_slug: str = "ecmwf_ifs025",
        forecast_days: int = 7,
    ) -> tuple[dict[str, Any], list[ForecastPoint]]:
        if not self.is_enabled():
            raise ProviderError(
                "open-meteo",
                ProviderErrorKind.AUTH_FAILED,
                "Open-Meteo disabled (requires OPEN_METEO_API_KEY in prod or MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true in dev)",
            )
        api_key = (os.environ.get("OPEN_METEO_API_KEY") or "").strip()
        url = self._cfg["commercial_forecast_url"] if api_key else self._cfg["forecast_url"]
        params: dict[str, Any] = {
            "latitude": round(location.lat, 4),
            "longitude": round(location.lon, 4),
            "hourly": "temperature_2m,relative_humidity_2m,precipitation,pressure_msl,cloud_cover,wind_speed_10m,wind_direction_10m",
            "wind_speed_unit": "ms",
            "timezone": "UTC",
            "forecast_days": max(1, min(10, int(forecast_days))),
            "models": model_slug,
        }
        if api_key:
            params["apikey"] = api_key
        resp = bounded_http_get(url, provider_id="open-meteo", params=params, timeout_s=12.0, max_attempts=2)
        payload = resp.json()
        return self.normalize_json_response(payload, location, model_slug=model_slug)

    def normalize_json_response(
        self,
        payload: dict[str, Any],
        location: LocationMetadata,
        *,
        model_slug: str = "ecmwf_ifs025",
        ingested_at_utc: datetime | None = None,
    ) -> tuple[dict[str, Any], list[ForecastPoint]]:
        hourly = payload.get("hourly")
        if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list) or not hourly["time"]:
            raise ProviderError("open-meteo", ProviderErrorKind.SCHEMA_INVALID, "Missing hourly.time array")
        ingest_ts = (ingested_at_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        # Note: Open-Meteo REST does not always expose exact NWP cycle init time; anchor cycle conservatively to latest 6h UTC boundary <= ingest
        first_valid = datetime.fromisoformat(str(hourly["time"][0]).replace("Z", "+00:00"))
        if first_valid.tzinfo is None:
            first_valid = first_valid.replace(tzinfo=timezone.utc)
        ref_cycle = min(first_valid, ingest_ts).replace(minute=0, second=0, microsecond=0)
        ref_cycle = ref_cycle.replace(hour=(ref_cycle.hour // 6) * 6)

        times = hourly["time"]
        var_map = [
            ("t2m", "temperature_2m", "degC", None),
            ("rh", "relative_humidity_2m", "%", None),
            ("tp", "precipitation", "mm/h", 1),
            ("msl", "pressure_msl", "hPa", None),
            ("tcc", "cloud_cover", "%", None),
            ("wind_speed", "wind_speed_10m", "m/s", None),
            ("wind_dir_deg", "wind_direction_10m", "deg", None),
        ]

        points: list[ForecastPoint] = []
        lat_actual = float(payload.get("latitude", location.lat))
        lon_actual = float(payload.get("longitude", location.lon))
        for idx, ts_raw in enumerate(times):
            v_dt = datetime.fromisoformat(str(ts_raw).replace("Z", "+00:00"))
            if v_dt.tzinfo is None:
                v_dt = v_dt.replace(tzinfo=timezone.utc)
            v_utc = v_dt.astimezone(timezone.utc)
            if v_utc < ref_cycle:
                continue
            lead_h = int(round((v_utc - ref_cycle).total_seconds() / 3600.0))
            for canon_var, om_key, unit, acc_h in var_map:
                arr = hourly.get(om_key)
                if not isinstance(arr, list) or idx >= len(arr):
                    continue
                val = arr[idx]
                fval = float(val) if val is not None else None
                prov = ProvenanceMeta(
                    provider_id="open-meteo",
                    dataset_id=model_slug,
                    variable=canon_var,
                    units=unit,
                    geographic_coverage=INDIA_DOMAIN_BOUNDS,
                    spatial_resolution="model-dependent (0.1-0.25 deg)",
                    temporal_resolution="hourly",
                    temporal_class=TemporalClass.FORECAST,
                    reference_time_utc=ref_cycle,
                    valid_from_utc=v_utc,
                    valid_to_utc=v_utc,
                    ingested_at_utc=ingest_ts,
                    source_timezone="UTC",
                    processing_version=model_slug,
                    license_id=self.descriptor().license_id,
                    attribution=self.descriptor().attribution,
                    limitations="Init time approximated to 6h UTC boundary when upstream omits model cycle metadata; non-commercial free tier.",
                )
                points.append(
                    ForecastPoint(
                        provider_id="open-meteo",
                        dataset_id=model_slug,
                        model_id=f"openmeteo-{model_slug}",
                        model_version=ref_cycle.strftime("%Y%m%d_%Hz"),
                        location_key=location.location_key,
                        lat=lat_actual,
                        lon=lon_actual,
                        location_timezone=location.timezone_name,
                        init_time_utc=ref_cycle,
                        valid_time_utc=v_utc,
                        ingested_at_utc=ingest_ts,
                        lead_hours=lead_h,
                        accumulation_interval_hours=acc_h,
                        variable=canon_var,
                        value=fval,
                        unit=unit,
                        original_value=fval,
                        original_unit=unit,
                        provenance=prov,
                    )
                )
        meta = {
            "provider_id": "open-meteo",
            "model_id": f"openmeteo-{model_slug}",
            "model_version": ref_cycle.strftime("%Y%m%d_%Hz"),
            "init_time_utc": ref_cycle.isoformat(),
            "non_commercial_restricted": not bool((os.environ.get("OPEN_METEO_API_KEY") or "").strip()),
        }
        return meta, points

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        loc = LocationMetadata(
            location_key=req.dataset_id,
            canonical_name=req.dataset_id,
            lat=req.lat if req.lat is not None else 19.076,
            lon=req.lon if req.lon is not None else 72.8777,
        )
        _, pts = self.normalize_json_response(raw_payload, loc, model_slug=req.dataset_id)
        if not pts:
            raise ProviderError("open-meteo", ProviderErrorKind.SCHEMA_INVALID, "No points normalized")
        return self.assess_quality(
            NormalizedDataset(provenance=pts[0].provenance, records=[p.model_dump(mode="json") for p in pts])
        )
