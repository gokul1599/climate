"""Bounded operational weather ingestion, caching, archiving, and service layer."""
from __future__ import annotations

import os
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from backend.forecast_trust import compare_compatible_forecasts, verify_forecasts_against_observations
from backend.providers.base import ProviderError, ProviderErrorKind
from backend.providers.catalog_loader import get_provider_config
from backend.providers.ecmwf_adapter import ECMWFOpenDataAdapter
from backend.providers.imd_adapter import IMDOfficialAdapter
from backend.providers.noaa_gfs_adapter import NOAAGFSAdapter
from backend.providers.open_meteo_adapter import OpenMeteoComparatorAdapter
from backend.weather_contracts import (
    ForecastPoint,
    LocationMetadata,
    ObservationPoint,
    ProviderHealthState,
    ProviderStatusSnapshot,
    WeatherWarningRecord,
)
from backend.weather_locations_catalog import list_core_locations, resolve_location
from backend.weather_store import (
    archive_forecast_run_and_points,
    get_memory_store,
    get_runtime_object_store,
    hydrate_location_from_db,
    load_recent_runs,
    record_provider_health,
    save_location_metadata,
)

DEFAULT_CACHE_TTL_S = 1800  # 30 min matches NWP operational cycle cadence politely

_INGEST_LOCK = threading.Lock()
_INFLIGHT_EVENTS: dict[str, threading.Event] = {}
_LAST_FETCH_MONO: dict[str, float] = {}


def _is_offline_locked() -> bool:
    return (os.environ.get("MONSOONVERSE_OFFLINE_ONLY") or "").strip().lower() in ("1", "true", "yes")


class WeatherPlatformService:
    """Thread-safe coordinator isolating provider failures and bounding live fetches."""

    def __init__(self) -> None:
        self.imd = IMDOfficialAdapter()
        self.noaa = NOAAGFSAdapter()
        self.ecmwf = ECMWFOpenDataAdapter()
        self.open_meteo = OpenMeteoComparatorAdapter()
        self._init_default_statuses()

    def _init_default_statuses(self) -> None:
        store = get_memory_store()
        if not store.health:
            store.health["imd-india"] = ProviderStatusSnapshot(
                provider_id="imd-india",
                display_name=self.imd.descriptor().display_name,
                state=ProviderHealthState.NOT_CONFIGURED if not self.imd.has_credentials() else ProviderHealthState.STALE,
                license_id=self.imd.descriptor().license_id,
                attribution=self.imd.descriptor().attribution,
                commercial_allowed=self.imd.descriptor().commercial_allowed,
                verification_level="BLOCKED BY CREDENTIALS OR INFRASTRUCTURE"
                if not self.imd.has_credentials()
                else "CODE IMPLEMENTED",
                detail="Requires api.imd.gov.in portal JWT + API key + whitelisted static public IP (mock fixtures verified).",
            )
            store.health["noaa-gfs"] = ProviderStatusSnapshot(
                provider_id="noaa-gfs",
                display_name=self.noaa.descriptor().display_name,
                state=ProviderHealthState.STALE,
                license_id=self.noaa.descriptor().license_id,
                attribution=self.noaa.descriptor().attribution,
                commercial_allowed=True,
                verification_level="LIVE API VERIFIED",
                detail="Regional NOMADS India bounding-box GRIB2 (0.25 deg) ready for scheduled/cached refresh.",
            )
            ec_ok, ec_err = self.ecmwf.eccodes_available()
            store.health["ecmwf-open-data"] = ProviderStatusSnapshot(
                provider_id="ecmwf-open-data",
                display_name=self.ecmwf.descriptor().display_name,
                state=ProviderHealthState.DEGRADED if not ec_ok else ProviderHealthState.STALE,
                license_id=self.ecmwf.descriptor().license_id,
                attribution=self.ecmwf.descriptor().attribution,
                commercial_allowed=True,
                verification_level="MOCK VERIFIED" if not ec_ok else "LIVE API VERIFIED",
                detail=(
                    "AWS S3 .index discovery live under CC BY 4.0; binary GRIB2 Template 5.42 decode requires Linux eccodes."
                    if not ec_ok
                    else "ECMWF Open Data IFS/AIFS 0.25 deg ready."
                ),
            )
            om_desc = self.open_meteo.descriptor()
            store.health["open-meteo"] = ProviderStatusSnapshot(
                provider_id="open-meteo",
                display_name=om_desc.display_name,
                state=ProviderHealthState.NOT_CONFIGURED if not self.open_meteo.is_enabled() else ProviderHealthState.STALE,
                license_id=om_desc.license_id,
                attribution=om_desc.attribution,
                commercial_allowed=om_desc.commercial_allowed,
                verification_level="CODE IMPLEMENTED"
                if not self.open_meteo.is_enabled()
                else "LIVE API VERIFIED",
                detail=(
                    "Disabled cleanly by default (free tier non-commercial only; enable MONSOONVERSE_ALLOW_NONCOMMERCIAL_PROVIDERS=true in dev or supply OPEN_METEO_API_KEY)."
                    if not self.open_meteo.is_enabled()
                    else "Optional Open-Meteo multi-model comparator enabled (CC BY 4.0 Non-Commercial eval)."
                ),
            )

    def ensure_location_ingested(
        self,
        location: LocationMetadata,
        *,
        force_refresh: bool = False,
        include_ecmwf_probe: bool = True,
        lead_hours: tuple[int, ...] = (0, 6, 12, 24, 48, 72, 96, 120),
    ) -> dict[str, Any]:
        """Deduplicated, bounded ingest updating only stale providers without crashing on individual failure."""
        save_location_metadata(location)
        if _is_offline_locked():
            return {"status": "offline-only", "location_key": location.location_key}

        hydrate_location_from_db(location.location_key)

        cache_key = "global_india_gfs_cycle"
        now_mono = time.monotonic()
        with _INGEST_LOCK:
            last_t = _LAST_FETCH_MONO.get(cache_key)
            has_loc_points = any(
                p.location_key == location.location_key and p.provider_id == "noaa-gfs"
                for p in get_memory_store().points
            )
            if not force_refresh and last_t is not None and (now_mono - last_t) < DEFAULT_CACHE_TTL_S and has_loc_points:
                return {"status": "cache-hit", "location_key": location.location_key}
            inflight = _INFLIGHT_EVENTS.get(cache_key)
            if inflight is None:
                ev = threading.Event()
                _INFLIGHT_EVENTS[cache_key] = ev
                is_leader = True
            else:
                ev = inflight
                is_leader = False

        if not is_leader:
            ev.wait(timeout=20.0)
            return {"status": "coalesced", "location_key": location.location_key}

        results: dict[str, Any] = {"location_key": location.location_key, "providers": {}}
        try:
            core_locs = list({loc.location_key: loc for loc in [*list_core_locations(), location]}.values())

            # 1. NOAA GFS Regional India GRIB2 (Commercial Public Domain, Primary Live NWP)
            t0 = time.perf_counter()
            try:
                run_meta, gfs_pts = self.noaa.fetch_and_extract_live(core_locs, lead_hours=lead_hours)
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                init_dt = datetime.fromisoformat(run_meta["init_time_utc"])
                _, added = archive_forecast_run_and_points(run_meta, gfs_pts)
                age_h = (datetime.now(timezone.utc) - init_dt).total_seconds() / 3600.0
                snap = ProviderStatusSnapshot(
                    provider_id="noaa-gfs",
                    display_name=self.noaa.descriptor().display_name,
                    state=ProviderHealthState.STALE if age_h > 14 else ProviderHealthState.HEALTHY,
                    license_id="US-Gov-Public-Domain",
                    attribution=self.noaa.descriptor().attribution,
                    commercial_allowed=True,
                    verification_level="LIVE API VERIFIED",
                    last_success_at_utc=datetime.now(timezone.utc),
                    last_data_at_utc=init_dt,
                    latency_ms=latency_ms,
                    detail=f"Decoded live India 0.25° GRIB2 cycle {run_meta['cycle_label']} ({len(run_meta['leads_decoded'])} steps, {run_meta['bytes_downloaded']//1024} KB total).",
                )
                record_provider_health(snap)
                _LAST_FETCH_MONO[cache_key] = time.monotonic()
                results["providers"]["noaa-gfs"] = {"ok": True, "points_archived": added, "cycle": run_meta["cycle_label"]}
            except ProviderError as exc:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 1)
                record_provider_health(
                    ProviderStatusSnapshot(
                        provider_id="noaa-gfs",
                        display_name=self.noaa.descriptor().display_name,
                        state=ProviderHealthState.UNAVAILABLE,
                        license_id="US-Gov-Public-Domain",
                        attribution=self.noaa.descriptor().attribution,
                        commercial_allowed=True,
                        verification_level="LIVE API VERIFIED",
                        last_failure_at_utc=datetime.now(timezone.utc),
                        latency_ms=latency_ms,
                        error_category=exc.kind.value,
                        detail=f"NOAA GFS fetch unavailable ({exc.kind.value}).",
                    )
                )
                results["providers"]["noaa-gfs"] = {"ok": False, "error": exc.kind.value}

            # 2. ECMWF Open Data .index discovery & cycle freshness probe (CC BY 4.0)
            if include_ecmwf_probe:
                t_ec = time.perf_counter()
                ec_ok, _ = self.ecmwf.eccodes_available()
                try:
                    idx_info = self.ecmwf.discover_latest_cycle_index(model="ifs")
                    lat_ec = round((time.perf_counter() - t_ec) * 1000.0, 1)
                    init_ec = datetime.fromisoformat(idx_info["init_time_utc"])
                    archive_forecast_run_and_points(
                        {
                            "provider_id": "ecmwf-open-data",
                            "model_id": idx_info["model_id"],
                            "model_version": idx_info["model_version"],
                            "init_time_utc": idx_info["init_time_utc"],
                            "cycle_label": f"{idx_info['model_version']} (index metadata)",
                            "spatial_resolution": "0.25 deg",
                            "status": "index_verified_host_decode_blocked" if not ec_ok else "completed",
                        },
                        [],
                    )
                    record_provider_health(
                        ProviderStatusSnapshot(
                            provider_id="ecmwf-open-data",
                            display_name=self.ecmwf.descriptor().display_name,
                            state=ProviderHealthState.DEGRADED if not ec_ok else ProviderHealthState.HEALTHY,
                            license_id="CC-BY-4.0",
                            attribution=self.ecmwf.descriptor().attribution,
                            commercial_allowed=True,
                            verification_level="MOCK VERIFIED" if not ec_ok else "LIVE API VERIFIED",
                            last_success_at_utc=datetime.now(timezone.utc),
                            last_data_at_utc=init_ec,
                            latency_ms=lat_ec,
                            detail=(
                                f"Live IFS index verified ({idx_info['model_version']}, {len(idx_info['sfc_params_available'])} sfc params); binary GRIB2 Template 5.42 decode requires Linux eccodes."
                            ),
                        )
                    )
                    results["providers"]["ecmwf-open-data"] = {"ok": True, "cycle": idx_info["model_version"], "binary_decoded": ec_ok}
                except ProviderError as exc:
                    record_provider_health(
                        ProviderStatusSnapshot(
                            provider_id="ecmwf-open-data",
                            display_name=self.ecmwf.descriptor().display_name,
                            state=ProviderHealthState.UNAVAILABLE,
                            license_id="CC-BY-4.0",
                            attribution=self.ecmwf.descriptor().attribution,
                            commercial_allowed=True,
                            verification_level="MOCK VERIFIED",
                            last_failure_at_utc=datetime.now(timezone.utc),
                            error_category=exc.kind.value,
                            detail=f"ECMWF S3 index unavailable ({exc.kind.value}).",
                        )
                    )
                    results["providers"]["ecmwf-open-data"] = {"ok": False, "error": exc.kind.value}

            # 3. Optional Open-Meteo comparator ONLY when opted-in (non-commercial dev eval / paid key)
            if self.open_meteo.is_enabled():
                t_om = time.perf_counter()
                try:
                    om_meta, om_pts = self.open_meteo.fetch_live_forecast(location, model_slug="ecmwf_ifs025", forecast_days=5)
                    lat_om = round((time.perf_counter() - t_om) * 1000.0, 1)
                    archive_forecast_run_and_points(om_meta, om_pts)
                    record_provider_health(
                        ProviderStatusSnapshot(
                            provider_id="open-meteo",
                            display_name=self.open_meteo.descriptor().display_name,
                            state=ProviderHealthState.HEALTHY,
                            license_id=self.open_meteo.descriptor().license_id,
                            attribution=self.open_meteo.descriptor().attribution,
                            commercial_allowed=self.open_meteo.descriptor().commercial_allowed,
                            verification_level="LIVE API VERIFIED",
                            last_success_at_utc=datetime.now(timezone.utc),
                            last_data_at_utc=datetime.fromisoformat(om_meta["init_time_utc"]),
                            latency_ms=lat_om,
                            detail=f"Optional comparator synced ({om_meta['model_id']}, {len(om_pts)} points).",
                        )
                    )
                    results["providers"]["open-meteo"] = {"ok": True, "points": len(om_pts)}
                except ProviderError as exc:
                    record_provider_health(
                        ProviderStatusSnapshot(
                            provider_id="open-meteo",
                            display_name=self.open_meteo.descriptor().display_name,
                            state=ProviderHealthState.UNAVAILABLE,
                            license_id=self.open_meteo.descriptor().license_id,
                            attribution=self.open_meteo.descriptor().attribution,
                            commercial_allowed=self.open_meteo.descriptor().commercial_allowed,
                            verification_level="CODE IMPLEMENTED",
                            last_failure_at_utc=datetime.now(timezone.utc),
                            error_category=exc.kind.value,
                            detail=f"Optional Open-Meteo unavailable ({exc.kind.value}).",
                        )
                    )

            # 4. IMD Portal (honest NOT_CONFIGURED check unless portal keys set)
            if not self.imd.has_credentials():
                record_provider_health(
                    ProviderStatusSnapshot(
                        provider_id="imd-india",
                        display_name=self.imd.descriptor().display_name,
                        state=ProviderHealthState.NOT_CONFIGURED,
                        license_id=self.imd.descriptor().license_id,
                        attribution=self.imd.descriptor().attribution,
                        commercial_allowed=None,
                        verification_level="BLOCKED BY CREDENTIALS OR INFRASTRUCTURE",
                        detail="IMD API key, JWT Bearer Token, and whitelisted static IP not configured.",
                    )
                )
        finally:
            with _INGEST_LOCK:
                _INFLIGHT_EVENTS.pop(cache_key, None)
            ev.set()

        return results

    def get_current_weather(
        self,
        location: LocationMetadata,
        *,
        provider_id: str | None = None,
    ) -> dict[str, Any]:
        if not _is_offline_locked():
            hydrate_location_from_db(location.location_key)
        self.ensure_location_ingested(location)
        store = get_memory_store()
        now_utc = datetime.now(timezone.utc)
        tz = ZoneInfo(location.timezone_name)

        # Prefer real recent station observation (<3h) over model estimation
        obs = [
            o
            for o in store.observations
            if o.location_key == location.location_key
            and abs((now_utc - o.observed_at_utc).total_seconds()) <= 10800
            and (provider_id is None or o.provider_id == provider_id)
        ]
        if obs:
            by_var: dict[str, ObservationPoint] = {}
            for o in obs:
                cur = by_var.get(o.variable)
                if cur is None or o.observed_at_utc > cur.observed_at_utc:
                    by_var[o.variable] = o
            sample = next(iter(by_var.values()))
            return {
                "location": location.model_dump(mode="json"),
                "is_observation": True,
                "classification_label": "Actual Station Observation",
                "temporal_class": "observation",
                "provider_id": sample.provider_id,
                "station_id": sample.station_id,
                "station_name": sample.station_name,
                "observed_at_utc": sample.observed_at_utc.isoformat(),
                "observed_at_local": sample.observed_at_utc.astimezone(tz).isoformat(),
                "variables": {
                    k: {"value": v.value, "unit": v.unit, "original_value": v.original_value, "original_unit": v.original_unit}
                    for k, v in by_var.items()
                },
                "provenance": sample.provenance.model_dump(mode="json"),
            }

        # Fallback clearly labeled as Model-Estimated Current Conditions (never disguised as observation)
        pts = [
            p
            for p in store.points
            if p.location_key == location.location_key
            and (provider_id is None or p.provider_id == provider_id)
        ]
        if not pts:
            return {
                "location": location.model_dump(mode="json"),
                "is_observation": False,
                "classification_label": "Unavailable (No Observation or Forecast Data Loaded)",
                "temporal_class": "forecast",
                "provider_id": provider_id or "none",
                "variables": {},
                "provenance": None,
            }

        # Pick valid_time closest to now_utc across available points
        nearest_valid = min(pts, key=lambda p: abs((p.valid_time_utc - now_utc).total_seconds())).valid_time_utc
        slice_pts = [p for p in pts if p.valid_time_utc == nearest_valid]
        # Prefer latest init run per variable
        chosen: dict[str, ForecastPoint] = {}
        for p in slice_pts:
            cur = chosen.get(p.variable)
            if cur is None or p.init_time_utc > cur.init_time_utc:
                chosen[p.variable] = p
        rep = next(iter(chosen.values()))
        return {
            "location": location.model_dump(mode="json"),
            "is_observation": False,
            "classification_label": "Model-Estimated Current Conditions (Nearest Forecast Step; No Live Station Observation)",
            "temporal_class": "forecast",
            "provider_id": rep.provider_id,
            "model_id": rep.model_id,
            "init_time_utc": rep.init_time_utc.isoformat(),
            "valid_time_utc": rep.valid_time_utc.isoformat(),
            "valid_time_local": rep.valid_time_utc.astimezone(tz).isoformat(),
            "lead_hours": rep.lead_hours,
            "variables": {
                k: {
                    "value": v.value,
                    "unit": v.unit,
                    "original_value": v.original_value,
                    "original_unit": v.original_unit,
                    "accumulation_interval_hours": v.accumulation_interval_hours,
                }
                for k, v in chosen.items()
            },
            "provenance": rep.provenance.model_dump(mode="json"),
        }

    def get_forecast_bundle(
        self,
        location: LocationMetadata,
        *,
        provider_id: str | None = None,
        model_id: str | None = None,
    ) -> dict[str, Any]:
        if not _is_offline_locked():
            hydrate_location_from_db(location.location_key)
        self.ensure_location_ingested(location)
        store = get_memory_store()
        tz = ZoneInfo(location.timezone_name)
        pts = [
            p
            for p in store.points
            if p.location_key == location.location_key
            and (provider_id is None or p.provider_id == provider_id)
            and (model_id is None or p.model_id == model_id)
        ]
        available_models = sorted({p.model_id for p in store.points if p.location_key == location.location_key})
        if not pts:
            return {
                "location": location.model_dump(mode="json"),
                "available_models": available_models,
                "hourly_steps": [],
                "daily_summary": [],
                "provenance": None,
                "unavailable_reason": "No forecast points available for selected provider/model.",
            }

        # Group by (model_id, init_time_utc) and pick latest init_time for selected model
        sel_model = model_id or ("noaa-gfs-0p25" if "noaa-gfs-0p25" in available_models else available_models[0])
        model_pts = [p for p in pts if p.model_id == sel_model]
        latest_init = max(p.init_time_utc for p in model_pts)
        active_pts = [p for p in model_pts if p.init_time_utc == latest_init]

        by_valid: dict[datetime, dict[str, ForecastPoint]] = defaultdict(dict)
        for p in active_pts:
            by_valid[p.valid_time_utc][p.variable] = p

        hourly_steps: list[dict[str, Any]] = []
        daily_buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)

        for v_utc in sorted(by_valid.keys()):
            vmap = by_valid[v_utc]
            rep = next(iter(vmap.values()))
            local_dt = v_utc.astimezone(tz)
            step_obj: dict[str, Any] = {
                "valid_time_utc": v_utc.isoformat(),
                "valid_time_local": local_dt.isoformat(),
                "local_date": local_dt.strftime("%Y-%m-%d"),
                "local_label": local_dt.strftime("%d %b %H:%M IST"),
                "lead_hours": rep.lead_hours,
                "t2m_c": vmap["t2m"].value if "t2m" in vmap else None,
                "rh_pct": vmap["rh"].value if "rh" in vmap else None,
                "tp_mm_h": vmap["tp"].value if "tp" in vmap else None,
                "wind_speed_ms": vmap["wind_speed"].value if "wind_speed" in vmap else None,
                "wind_dir_deg": vmap["wind_dir_deg"].value if "wind_dir_deg" in vmap else None,
                "msl_hpa": vmap["msl"].value if "msl" in vmap else None,
                "tcc_pct": vmap["tcc"].value if "tcc" in vmap else None,
            }
            hourly_steps.append(step_obj)
            daily_buckets[step_obj["local_date"]].append(step_obj)

        daily_summary: list[dict[str, Any]] = []
        for date_key in sorted(daily_buckets.keys()):
            rows = daily_buckets[date_key]
            temps = [r["t2m_c"] for r in rows if r["t2m_c"] is not None]
            rains = [r["tp_mm_h"] for r in rows if r["tp_mm_h"] is not None]
            winds = [r["wind_speed_ms"] for r in rows if r["wind_speed_ms"] is not None]
            rhs = [r["rh_pct"] for r in rows if r["rh_pct"] is not None]
            msls = [r["msl_hpa"] for r in rows if r["msl_hpa"] is not None]
            tccs = [r["tcc_pct"] for r in rows if r["tcc_pct"] is not None]
            daily_summary.append(
                {
                    "local_date": date_key,
                    "steps_count": len(rows),
                    "temp_min_c": round(min(temps), 1) if temps else None,
                    "temp_max_c": round(max(temps), 1) if temps else None,
                    "temp_mean_c": round(sum(temps) / len(temps), 1) if temps else None,
                    "rain_max_rate_mm_h": round(max(rains), 2) if rains else None,
                    "rain_mean_rate_mm_h": round(sum(rains) / len(rains), 2) if rains else None,
                    "wind_max_ms": round(max(winds), 1) if winds else None,
                    "rh_mean_pct": round(sum(rhs) / len(rhs), 0) if rhs else None,
                    "msl_mean_hpa": round(sum(msls) / len(msls), 1) if msls else None,
                    "cloud_mean_pct": round(sum(tccs) / len(tccs), 0) if tccs else None,
                }
            )

        rep0 = active_pts[0]
        return {
            "location": location.model_dump(mode="json"),
            "available_models": available_models,
            "selected_model": sel_model,
            "provider_id": rep0.provider_id,
            "init_time_utc": latest_init.isoformat(),
            "init_time_local": latest_init.astimezone(tz).isoformat(),
            "temporal_class": rep0.temporal_class.value,
            "hourly_steps": hourly_steps,
            "daily_summary": daily_summary,
            "provenance": rep0.provenance.model_dump(mode="json"),
        }

    def get_warnings(self, location: LocationMetadata) -> dict[str, Any]:
        if not _is_offline_locked():
            hydrate_location_from_db(location.location_key)
        now_utc = datetime.now(timezone.utc)
        official = [
            w.model_dump(mode="json")
            for w in get_memory_store().warnings
            if w.valid_to_utc >= now_utc
            and (
                (w.district_name and location.district and w.district_name.lower() == location.district.lower())
                or (w.region_name.lower() in (location.state.lower(), "india"))
            )
        ]
        return {
            "location": location.model_dump(mode="json"),
            "official_warnings": official,
            "official_source_status": (
                "IMD live warning API unconfigured (portal credentials/static IP required); no official warnings synthesized."
                if not self.imd.has_credentials() and not official
                else "IMD official warning feed"
            ),
            "disclaimer": "Official Indian warnings originate exclusively from India Meteorological Department (IMD). MonsoonVerse never fabricates official warnings.",
        }

    def get_provider_statuses(self) -> list[dict[str, Any]]:
        self._init_default_statuses()
        return [s.model_dump(mode="json") for s in get_memory_store().health.values()]

    def get_runs_archive(self, limit: int = 20) -> list[dict[str, Any]]:
        return load_recent_runs(limit=limit)

    def get_trust_comparison(
        self,
        location: LocationMetadata,
        *,
        variable: str = "t2m",
    ) -> dict[str, Any]:
        if not _is_offline_locked():
            hydrate_location_from_db(location.location_key)
        self.ensure_location_ingested(location)
        return compare_compatible_forecasts(
            get_memory_store().points,
            location_key=location.location_key,
            variable=variable,
        )

    def get_verification_report(
        self,
        location: LocationMetadata,
        *,
        provider_id: str = "noaa-gfs",
        model_id: str = "noaa-gfs-0p25",
        variable: str = "t2m",
        lead_hours: int | None = 24,
    ) -> dict[str, Any]:
        if not _is_offline_locked():
            hydrate_location_from_db(location.location_key)
        store = get_memory_store()
        rep = verify_forecasts_against_observations(
            store.points,
            store.observations,
            provider_id=provider_id,
            model_id=model_id,
            location_key=location.location_key,
            variable=variable,
            lead_hours=lead_hours,
        )
        return rep.model_dump(mode="json")


_SERVICE = WeatherPlatformService()


def get_weather_service() -> WeatherPlatformService:
    return _SERVICE
