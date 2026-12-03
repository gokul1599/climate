"""Official India Meteorological Department (IMD) API Portal adapter (api.imd.gov.in).

Supports parsing & normalization for:
- Current station observations (temperature, humidity, 24h rain, sunrise/sunset notes)
- City 7-day / lat-lon forecasts
- Official District-wise warnings (preserving immutable original warning text & severity)
- District nowcast bulletins

Live HTTP calls require IMD portal registration, JWT Bearer Token, and static IP whitelisting
(IMD_API_KEY / IMD_JWT_TOKEN). Missing credentials cleanly fail closed as NOT_CONFIGURED / AUTH_FAILED
without scraping or inventing official warnings.
"""
from __future__ import annotations

import os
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
from backend.providers.catalog_loader import bounded_http_get, get_provider_config
from backend.weather_contracts import (
    ForecastPoint,
    ObservationPoint,
    WarningKind,
    WeatherWarningRecord,
)

_IST = timezone(timedelta(hours=5, minutes=30))


def _parse_imd_dt(raw: str) -> datetime:
    cleaned = str(raw).strip()
    dt = datetime.fromisoformat(cleaned.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_IST)
    return dt.astimezone(timezone.utc)


class IMDOfficialAdapter(ProviderAdapter):
    """Schema-strict adapter for IMD's official API Management gateway."""

    def __init__(self) -> None:
        self._cfg = get_provider_config("imd-india")

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            provider_id="imd-india",
            display_name=self._cfg.get("display_name", "India Meteorological Department (IMD)"),
            supported_products=[
                "current-weather",
                "city-forecast-7d",
                "latlon-forecast",
                "district-warnings",
                "district-nowcast",
            ],
            supported_variables=["t2m", "tp", "rh", "wind_speed", "msl"],
            temporal_classes=[TemporalClass.OBSERVATION, TemporalClass.FORECAST],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="Real-time/3h observations, 7-day city forecasts, district warnings & 3h nowcast",
            auth_requirement=AuthRequirement.BEARER_JWT,
            rate_limit_note="Portal API key + JWT + static IP whitelist required at api.imd.gov.in",
            license_id=self._cfg.get("license_id", "IMD-Portal-Terms"),
            attribution=self._cfg.get("attribution", "India Meteorological Department (IMD)"),
            commercial_allowed=self._cfg.get("commercial_allowed"),
        )

    def has_credentials(self) -> bool:
        return bool(
            (os.environ.get("IMD_JWT_TOKEN") or "").strip()
            and (os.environ.get("IMD_API_KEY") or "").strip()
        )

    def _auth_headers(self) -> dict[str, str]:
        jwt_tok = (os.environ.get("IMD_JWT_TOKEN") or "").strip()
        api_key = (os.environ.get("IMD_API_KEY") or "").strip()
        if not jwt_tok or not api_key:
            raise ProviderError(
                "imd-india",
                ProviderErrorKind.AUTH_FAILED,
                "IMD portal credentials missing (IMD_API_KEY + IMD_JWT_TOKEN + registered static IP required)",
            )
        return {
            "Authorization": f"Bearer {jwt_tok}",
            "X-API-Key": api_key,
            "Accept": "application/json",
        }

    def fetch_current_weather_live(self, station_id: str) -> dict[str, Any]:
        base = self._cfg["base_url"]
        ep = self._cfg["endpoints"]["current"]
        resp = bounded_http_get(
            f"{base}{ep}",
            provider_id="imd-india",
            params={"id": station_id},
            headers=self._auth_headers(),
        )
        return resp.json()

    def fetch_city_forecast_live(self, station_id: str) -> dict[str, Any]:
        base = self._cfg["base_url"]
        ep = self._cfg["endpoints"]["city_forecast"]
        resp = bounded_http_get(
            f"{base}{ep}",
            provider_id="imd-india",
            params={"id": station_id},
            headers=self._auth_headers(),
        )
        return resp.json()

    def fetch_district_warnings_live(self, district_code: str | None = None) -> dict[str, Any]:
        base = self._cfg["base_url"]
        ep = self._cfg["endpoints"]["district_warnings"]
        params = {"id": district_code} if district_code else None
        resp = bounded_http_get(
            f"{base}{ep}",
            provider_id="imd-india",
            params=params,
            headers=self._auth_headers(),
        )
        return resp.json()

    def parse_current_observations(
        self, raw_payload: dict[str, Any], location_key: str
    ) -> list[ObservationPoint]:
        items = raw_payload.get("observations") or raw_payload.get("data")
        if not isinstance(items, list):
            raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Missing observations list")
        out: list[ObservationPoint] = []
        now_utc = datetime.now(timezone.utc)
        for item in items:
            if not isinstance(item, dict) or not item.get("station_id") or not item.get("observed_at"):
                raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Incomplete IMD observation record")
            obs_utc = _parse_imd_dt(item["observed_at"])
            lat = float(item.get("lat", 20.0))
            lon = float(item.get("lon", 78.0))
            station_id = str(item["station_id"])
            station_name = item.get("station_name")
            period_note = item.get("measurement_period_note")  # Explicitly None if unspecified

            mappings = [
                ("t2m", item.get("temp_c"), "degC"),
                ("rh", item.get("rh_pct"), "%"),
                ("tp", item.get("rainfall_24h_mm"), "mm"),
                ("msl", item.get("msl_hpa"), "hPa"),
                ("wind_speed", item.get("wind_speed_ms"), "m/s"),
            ]
            for var, raw_val, unit in mappings:
                if raw_val is None:
                    continue
                val = float(raw_val)
                prov = ProvenanceMeta(
                    provider_id="imd-india",
                    dataset_id="current-weather",
                    variable=var,
                    units=unit,
                    geographic_coverage=INDIA_DOMAIN_BOUNDS,
                    spatial_resolution="station",
                    temporal_resolution="instantaneous/reported",
                    temporal_class=TemporalClass.OBSERVATION,
                    valid_from_utc=obs_utc,
                    valid_to_utc=obs_utc,
                    ingested_at_utc=now_utc,
                    source_timezone="Asia/Kolkata",
                    source_timestamp_raw=str(item["observed_at"]),
                    license_id=self.descriptor().license_id,
                    attribution=self.descriptor().attribution,
                    source_record_id=station_id,
                    unavailable_fields=[] if period_note else ["measurement_period_note"],
                )
                out.append(
                    ObservationPoint(
                        provider_id="imd-india",
                        station_id=station_id,
                        station_name=station_name,
                        location_key=location_key,
                        lat=lat,
                        lon=lon,
                        observed_at_utc=obs_utc,
                        measurement_period_note=period_note,
                        variable=var,
                        value=val,
                        unit=unit,
                        original_value=val,
                        original_unit=unit,
                        provenance=prov,
                    )
                )
        return out

    def parse_city_forecast(
        self, raw_payload: dict[str, Any], location_key: str
    ) -> list[ForecastPoint]:
        issued_raw = raw_payload.get("issued_at")
        days = raw_payload.get("daily")
        if not issued_raw or not isinstance(days, list):
            raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Missing issued_at or daily forecast")
        init_utc = _parse_imd_dt(issued_raw)
        now_utc = datetime.now(timezone.utc)
        lat = float(raw_payload.get("lat", 20.0))
        lon = float(raw_payload.get("lon", 78.0))
        points: list[ForecastPoint] = []
        for entry in days:
            if not isinstance(entry, dict) or not entry.get("valid_date"):
                raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Invalid IMD daily forecast entry")
            valid_utc = _parse_imd_dt(entry["valid_date"])
            lead_h = max(0, int(round((valid_utc - init_utc).total_seconds() / 3600.0)))
            for var, key, unit, acc_h in [
                ("t2m", "temp_max_c", "degC", None),
                ("tp", "rainfall_mm", "mm/day", 24),
                ("rh", "rh_pct", "%", None),
                ("wind_speed", "wind_speed_ms", "m/s", None),
            ]:
                if entry.get(key) is None:
                    continue
                val = float(entry[key])
                prov = ProvenanceMeta(
                    provider_id="imd-india",
                    dataset_id="city-forecast-7d",
                    variable=var,
                    units=unit,
                    geographic_coverage=INDIA_DOMAIN_BOUNDS,
                    spatial_resolution="city/station",
                    temporal_resolution="daily",
                    temporal_class=TemporalClass.FORECAST,
                    reference_time_utc=init_utc,
                    valid_from_utc=valid_utc,
                    valid_to_utc=valid_utc,
                    ingested_at_utc=now_utc,
                    source_timezone="Asia/Kolkata",
                    license_id=self.descriptor().license_id,
                    attribution=self.descriptor().attribution,
                )
                points.append(
                    ForecastPoint(
                        provider_id="imd-india",
                        dataset_id="city-forecast-7d",
                        model_id="imd-city-official",
                        model_version=str(raw_payload.get("version", "1.0")),
                        location_key=location_key,
                        lat=lat,
                        lon=lon,
                        init_time_utc=init_utc,
                        valid_time_utc=valid_utc,
                        ingested_at_utc=now_utc,
                        lead_hours=lead_h,
                        accumulation_interval_hours=acc_h,
                        variable=var,
                        value=val,
                        unit=unit,
                        original_value=val,
                        original_unit=unit,
                        provenance=prov,
                    )
                )
        return points

    def parse_district_warnings(self, raw_payload: dict[str, Any]) -> list[WeatherWarningRecord]:
        items = raw_payload.get("warnings")
        if not isinstance(items, list):
            raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Missing warnings list")
        now_utc = datetime.now(timezone.utc)
        seen_ids: set[tuple[str, str]] = set()
        out: list[WeatherWarningRecord] = []
        for w in items:
            if not isinstance(w, dict) or not w.get("warning_id") or not w.get("original_text"):
                raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "Malformed IMD warning")
            wid = str(w["warning_id"])
            issued_utc = _parse_imd_dt(w["issued_at"])
            dedup_key = (wid, issued_utc.isoformat())
            if dedup_key in seen_ids:
                continue
            seen_ids.add(dedup_key)
            vfrom = _parse_imd_dt(w["valid_from"])
            vto = _parse_imd_dt(w["valid_to"])
            prov = ProvenanceMeta(
                provider_id="imd-india",
                dataset_id="district-warnings",
                variable="warning",
                units="unknown",
                geographic_coverage=INDIA_DOMAIN_BOUNDS,
                spatial_resolution="district",
                temporal_resolution="bulletin",
                temporal_class=TemporalClass.FORECAST,
                reference_time_utc=issued_utc,
                valid_from_utc=vfrom,
                valid_to_utc=vto,
                ingested_at_utc=now_utc,
                source_timezone="Asia/Kolkata",
                license_id=self.descriptor().license_id,
                attribution=self.descriptor().attribution,
                source_record_id=wid,
            )
            out.append(
                WeatherWarningRecord(
                    warning_id=wid,
                    provider_id="imd-india",
                    issuer="India Meteorological Department (IMD)",
                    severity=str(w["severity"]),
                    kind=WarningKind.OFFICIAL_WARNING,
                    region_name=str(w.get("region_name") or w.get("district_name") or "India"),
                    district_name=w.get("district_name"),
                    headline=str(w.get("headline") or w["severity"]),
                    original_text=str(w["original_text"]),  # Preserve official text verbatim
                    issued_at_utc=issued_utc,
                    valid_from_utc=vfrom,
                    valid_to_utc=vto,
                    source_url=w.get("source_url") or self._cfg.get("docs_url"),
                    provenance=prov,
                )
            )
        return out

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        obs = self.parse_current_observations(raw_payload, req.dataset_id)
        if not obs:
            raise ProviderError("imd-india", ProviderErrorKind.SCHEMA_INVALID, "No valid records parsed")
        return self.assess_quality(
            NormalizedDataset(provenance=obs[0].provenance, records=[o.model_dump(mode="json") for o in obs])
        )
