"""Live NOAA / NCEP Global Forecast System (GFS 0.25°) Adapter.

Uses NOAA NOMADS `filter_gfs_0p25.pl` with India bounding-box spatial subsetting
(6.0N..38.0N, 65.0E..101.0E) so each forecast lead step downloads ~250-350 KB instead
of 500+ MB global GRIB2 files. Decoded in pure Python/NumPy via Template 5.0.
"""
from __future__ import annotations

import math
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
from backend.providers.grib2_simple import DecodedGribMessage, decode_grib2_simple_messages, sample_nearest_point
from backend.weather_contracts import ForecastPoint, LocationMetadata

# Standard Phase 2 bounded lead steps (hours) balancing freshness, API courtesy, and 5-day horizon
DEFAULT_GFS_LEAD_HOURS: tuple[int, ...] = (0, 3, 6, 12, 18, 24, 36, 48, 72, 96, 120)


class NOAAGFSAdapter(ProviderAdapter):
    """Official NOAA GFS 0.25-degree adapter (US Public Domain Open Data)."""

    def __init__(self) -> None:
        self._cfg = get_provider_config("noaa-gfs")

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            provider_id="noaa-gfs",
            display_name=self._cfg.get("display_name", "NOAA / NCEP GFS 0.25°"),
            supported_products=["gfs-0p25-india"],
            supported_variables=["t2m", "rh", "tp", "u10", "v10", "wind_speed", "wind_dir_deg", "msl", "tcc"],
            temporal_classes=[TemporalClass.FORECAST],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="00/06/12/18 UTC cycles, hourly/3h/6h steps to 120h (India 0.25° subset)",
            auth_requirement=AuthRequirement.NONE,
            rate_limit_note="Regional NOMADS filter (6N-38N, 65E-101E) + run-level cache avoids bulk load",
            license_id=self._cfg.get("license_id", "US-Gov-Public-Domain"),
            attribution=self._cfg.get("attribution", "NOAA / NCEP GFS (0.25° Open Data)"),
            commercial_allowed=True,
        )

    def discover_latest_cycle(self, now_utc: datetime | None = None) -> tuple[str, str, datetime]:
        """Find most recent published GFS 0.25° cycle (00/06/12/18z) via lightweight .idx check."""
        now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        s3_base = self._cfg["aws_s3_base_url"]
        for back_h in range(3, 30, 3):
            cand = (now - timedelta(hours=back_h)).replace(minute=0, second=0, microsecond=0)
            cyc_hour = (cand.hour // 6) * 6
            init_dt = cand.replace(hour=cyc_hour)
            dstr = init_dt.strftime("%Y%m%d")
            hh = f"{cyc_hour:02d}"
            # Verify f006 idx availability so both f000..f006+ exist
            idx_url = f"{s3_base}/gfs.{dstr}/{hh}/atmos/gfs.t{hh}z.pgrb2.0p25.f006.idx"
            try:
                resp = bounded_http_get(idx_url, provider_id="noaa-gfs", timeout_s=8.0, max_attempts=2)
                if resp.status_code == 200 and ":TMP:2 m above ground:" in resp.text:
                    return dstr, hh, init_dt
            except ProviderError:
                continue
        raise ProviderError("noaa-gfs", ProviderErrorKind.UNAVAILABLE, "No recent NOAA GFS cycle available")

    def fetch_india_subset_grib(self, date_str: str, cycle_hh: str, lead_hour: int) -> bytes:
        """Download India bounding-box (6N-38N, 65E-101E) surface fields (~250-350 KB)."""
        filter_url = self._cfg["nomads_filter_url"]
        params = {
            "dir": f"/gfs.{date_str}/{cycle_hh}/atmos",
            "file": f"gfs.t{cycle_hh}z.pgrb2.0p25.f{lead_hour:03d}",
            "var_TMP": "on",
            "var_RH": "on",
            "var_PRATE": "on",
            "var_UGRD": "on",
            "var_VGRD": "on",
            "var_PRMSL": "on",
            "var_TCDC": "on",
            "lev_2_m_above_ground": "on",
            "lev_10_m_above_ground": "on",
            "lev_mean_sea_level": "on",
            "lev_surface": "on",
            "lev_entire_atmosphere": "on",
            "subregion": "",
            "toplat": "38",
            "bottomlat": "6",
            "leftlon": "65",
            "rightlon": "101",
        }
        resp = bounded_http_get(filter_url, provider_id="noaa-gfs", params=params, timeout_s=15.0, max_attempts=2)
        if resp.content[:4] != b"GRIB":
            raise ProviderError("noaa-gfs", ProviderErrorKind.SCHEMA_INVALID, "NOMADS filter did not return GRIB2 binary")
        return resp.content

    @staticmethod
    def extract_points_from_messages(
        messages: list[DecodedGribMessage],
        locations: list[LocationMetadata],
        *,
        ingested_at_utc: datetime | None = None,
    ) -> list[ForecastPoint]:
        """Extract normalized ForecastPoint records for any list of Indian locations from one decoded slice."""
        ingest_ts = (ingested_at_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        attr = "NOAA / NCEP Global Forecast System (GFS 0.25° Open Data)"

        # Map GRIB2 (discipline, category, parameter, level_type) to canonical MonsoonVerse variables
        by_lead: dict[int, dict[str, DecodedGribMessage]] = {}
        for m in messages:
            key = (m.discipline, m.category, m.parameter, m.level_type)
            var_name = {
                (0, 0, 0, 103): "t2m",
                (0, 1, 1, 103): "rh",
                (0, 2, 2, 103): "u10",
                (0, 2, 3, 103): "v10",
                (0, 1, 7, 1): "prate",
                (0, 3, 1, 101): "msl",
                (0, 6, 1, 10): "tcc",
            }.get(key)
            if var_name:
                by_lead.setdefault(m.lead_hours, {})[var_name] = m

        points: list[ForecastPoint] = []
        for loc in locations:
            for lead_h, vmap in sorted(by_lead.items()):
                ref_msg = next(iter(vmap.values()))
                init_utc = ref_msg.ref_time_utc
                valid_utc = ref_msg.valid_time_utc

                u_val: float | None = None
                v_val: float | None = None
                grid_lat = loc.lat
                grid_lon = loc.lon

                def _make_pt(
                    variable: str,
                    val: float | None,
                    unit: str,
                    orig_val: float | None,
                    orig_unit: str,
                    acc_h: int | None = None,
                ) -> ForecastPoint:
                    prov = ProvenanceMeta(
                        provider_id="noaa-gfs",
                        dataset_id="gfs-0p25-india",
                        variable=variable,
                        units=unit,
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="0.25 deg",
                        temporal_resolution="3h-6h steps",
                        temporal_class=TemporalClass.FORECAST,
                        reference_time_utc=init_utc,
                        valid_from_utc=valid_utc,
                        valid_to_utc=valid_utc,
                        ingested_at_utc=ingest_ts,
                        source_timezone="UTC",
                        processing_version="gfs-pgrb2-0p25",
                        license_id="US-Gov-Public-Domain",
                        attribution=attr,
                    )
                    return ForecastPoint(
                        provider_id="noaa-gfs",
                        dataset_id="gfs-0p25-india",
                        model_id="noaa-gfs-0p25",
                        model_version=init_utc.strftime("%Y%m%d_%Hz"),
                        location_key=loc.location_key,
                        lat=grid_lat,
                        lon=grid_lon,
                        location_timezone=loc.timezone_name,
                        init_time_utc=init_utc,
                        valid_time_utc=valid_utc,
                        ingested_at_utc=ingest_ts,
                        lead_hours=lead_h,
                        accumulation_interval_hours=acc_h,
                        variable=variable,
                        value=val,
                        unit=unit,
                        original_value=orig_val,
                        original_unit=orig_unit,
                        provenance=prov,
                    )

                if "t2m" in vmap:
                    raw_k, grid_lat, grid_lon = sample_nearest_point(vmap["t2m"], loc.lat, loc.lon)
                    deg_c = round(raw_k - 273.15, 2) if raw_k is not None else None
                    points.append(_make_pt("t2m", deg_c, "degC", round(raw_k, 3) if raw_k is not None else None, "K"))
                if "rh" in vmap:
                    raw_rh, _, _ = sample_nearest_point(vmap["rh"], loc.lat, loc.lon)
                    rh_clamped = round(max(0.0, min(100.0, raw_rh)), 1) if raw_rh is not None else None
                    points.append(_make_pt("rh", rh_clamped, "%", raw_rh, "%"))
                if "prate" in vmap:
                    raw_rate, _, _ = sample_nearest_point(vmap["prate"], loc.lat, loc.lon)
                    # Rate in kg/m2/s == mm/s; * 3600 yields instantaneous mm/h precipitation rate
                    mm_h = round(max(0.0, raw_rate * 3600.0), 3) if raw_rate is not None else None
                    points.append(_make_pt("tp", mm_h, "mm/h", raw_rate, "kg/m2/s", acc_h=1 if lead_h > 0 else 0))
                if "msl" in vmap:
                    raw_pa, _, _ = sample_nearest_point(vmap["msl"], loc.lat, loc.lon)
                    hpa = round(raw_pa / 100.0, 2) if raw_pa is not None else None
                    points.append(_make_pt("msl", hpa, "hPa", raw_pa, "Pa"))
                if "tcc" in vmap:
                    raw_tcc, _, _ = sample_nearest_point(vmap["tcc"], loc.lat, loc.lon)
                    tcc = round(max(0.0, min(100.0, raw_tcc)), 1) if raw_tcc is not None else None
                    points.append(_make_pt("tcc", tcc, "%", raw_tcc, "%"))
                if "u10" in vmap and "v10" in vmap:
                    u_val, _, _ = sample_nearest_point(vmap["u10"], loc.lat, loc.lon)
                    v_val, _, _ = sample_nearest_point(vmap["v10"], loc.lat, loc.lon)
                    if u_val is not None and v_val is not None:
                        spd = round(math.hypot(u_val, v_val), 2)
                        # Meteorological wind coming FROM direction (degrees)
                        wdir = round((math.degrees(math.atan2(-u_val, -v_val)) + 360.0) % 360.0, 1)
                        points.append(_make_pt("wind_speed", spd, "m/s", spd, "m/s"))
                        points.append(_make_pt("wind_dir_deg", wdir, "deg", wdir, "deg"))
                        points.append(_make_pt("u10", round(u_val, 3), "m/s", u_val, "m/s"))
                        points.append(_make_pt("v10", round(v_val, 3), "m/s", v_val, "m/s"))
        return points

    def fetch_and_extract_live(
        self,
        locations: list[LocationMetadata],
        *,
        lead_hours: tuple[int, ...] = DEFAULT_GFS_LEAD_HOURS,
    ) -> tuple[dict[str, Any], list[ForecastPoint]]:
        """Discover latest GFS cycle, fetch regional India slices with bounded concurrency, decode & extract."""
        from concurrent.futures import ThreadPoolExecutor, as_completed

        date_str, hh, init_dt = self.discover_latest_cycle()
        all_msgs: list[DecodedGribMessage] = []
        raw_total_bytes = 0
        failed_leads: list[int] = []

        def _fetch_one(lh: int) -> tuple[int, int, list[DecodedGribMessage]]:
            raw_grib = self.fetch_india_subset_grib(date_str, hh, lh)
            msgs = decode_grib2_simple_messages(raw_grib)
            fixed_msgs = [
                DecodedGribMessage(
                    discipline=m.discipline,
                    category=m.category,
                    parameter=m.parameter,
                    level_type=m.level_type,
                    ref_time_utc=init_dt,
                    lead_hours=lh,
                    valid_time_utc=init_dt + timedelta(hours=lh),
                    lats=m.lats,
                    lons=m.lons,
                    grid=m.grid,
                )
                for m in msgs
            ]
            return lh, len(raw_grib), fixed_msgs

        with ThreadPoolExecutor(max_workers=min(4, max(1, len(lead_hours)))) as pool:
            futs = {pool.submit(_fetch_one, lh): lh for lh in lead_hours}
            for fut in as_completed(futs):
                lh = futs[fut]
                try:
                    _, nbytes, msgs = fut.result()
                    raw_total_bytes += nbytes
                    all_msgs.extend(msgs)
                except ProviderError:
                    failed_leads.append(lh)

        if not all_msgs:
            raise ProviderError("noaa-gfs", ProviderErrorKind.UNAVAILABLE, "No NOAA GFS GRIB2 lead slices decoded")

        points = self.extract_points_from_messages(all_msgs, locations)
        run_meta = {
            "provider_id": "noaa-gfs",
            "model_id": "noaa-gfs-0p25",
            "model_version": f"{date_str}_{hh}z",
            "init_time_utc": init_dt.isoformat(),
            "cycle_label": f"{date_str} {hh}:00 UTC",
            "spatial_resolution": "0.25 deg",
            "bytes_downloaded": raw_total_bytes,
            "leads_decoded": sorted({m.lead_hours for m in all_msgs}),
            "leads_failed": failed_leads,
        }
        return run_meta, points

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        raw_grib = raw_payload.get("grib2_bytes")
        if isinstance(raw_grib, (bytes, bytearray)):
            msgs = decode_grib2_simple_messages(bytes(raw_grib))
            loc = LocationMetadata(
                location_key=req.dataset_id,
                canonical_name=req.dataset_id,
                lat=req.lat if req.lat is not None else 19.076,
                lon=req.lon if req.lon is not None else 72.8777,
            )
            pts = self.extract_points_from_messages(msgs, [loc])
            if not pts:
                raise ProviderError("noaa-gfs", ProviderErrorKind.SCHEMA_INVALID, "No GRIB2 variables decoded")
            return self.assess_quality(
                NormalizedDataset(provenance=pts[0].provenance, records=[p.model_dump(mode="json") for p in pts])
            )
        raise ProviderError("noaa-gfs", ProviderErrorKind.SCHEMA_INVALID, "Expected grib2_bytes payload")
