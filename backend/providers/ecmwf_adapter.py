"""ECMWF Open Data (IFS & AIFS 0.25°) Adapter under CC BY 4.0.

Discovers live operational `.index` JSON-line catalogs from `ecmwf-forecasts` AWS S3
with zero credentials. Full binary GRIB2 Template 5.42 (CCSDS/AEC) decoding runs via
optional `eccodes` in Linux/worker environments; on hosts where native `eccodes` is blocked
or absent, index metadata + cycle freshness stay live while binary decode reports explicit
DEGRADED host capability status (zero fabricated forecast numbers).
"""
from __future__ import annotations

import json
import math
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


def _rh_from_temp_dewpoint(t_c: float, td_c: float) -> float:
    """Magnus-Tetens derived RH (%) from T2m and Td2m (strictly clamped to [0, 100])."""
    es = math.exp((17.625 * t_c) / (243.04 + t_c))
    e = math.exp((17.625 * td_c) / (243.04 + td_c))
    return round(max(0.0, min(100.0, 100.0 * (e / max(1e-6, es)))), 1)


class ECMWFOpenDataAdapter(ProviderAdapter):
    """ECMWF Open Data IFS / AIFS adapter (CC BY 4.0)."""

    def __init__(self) -> None:
        self._cfg = get_provider_config("ecmwf-open-data")

    def descriptor(self) -> ProviderDescriptor:
        return ProviderDescriptor(
            provider_id="ecmwf-open-data",
            display_name=self._cfg.get("display_name", "ECMWF Open Data (IFS & AIFS 0.25°)"),
            supported_products=["ifs-0p25-oper", "aifs-0p25-oper"],
            supported_variables=["t2m", "td2m", "rh", "tp", "u10", "v10", "wind_speed", "wind_dir_deg", "msl", "tcc"],
            temporal_classes=[TemporalClass.FORECAST],
            coverage=INDIA_DOMAIN_BOUNDS,
            temporal_coverage="00/06/12/18 UTC cycles (+0h..+240h), CC BY 4.0 Open Data",
            auth_requirement=AuthRequirement.NONE,
            rate_limit_note="Byte-range fetch via .index JSON-lines in worker containers",
            license_id=self._cfg.get("license_id", "CC-BY-4.0"),
            attribution=self._cfg.get("attribution", "ECMWF Open Data (CC BY 4.0)"),
            commercial_allowed=True,
        )

    @staticmethod
    def eccodes_available() -> tuple[bool, str | None]:
        try:
            import eccodes  # type: ignore[import-not-found]  # noqa: F401
            return True, None
        except Exception as exc:
            return False, f"{type(exc).__name__}: {exc}"

    def discover_latest_cycle_index(
        self,
        *,
        model: str = "ifs",
        now_utc: datetime | None = None,
    ) -> dict[str, Any]:
        """Probe official ECMWF AWS S3 `.index` JSON-lines for latest cycle & surface variable inventory."""
        now = (now_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        s3_base = self._cfg["aws_s3_base_url"]
        gcs_base = "https://storage.googleapis.com/ecmwf-open-data"
        for back_h in range(6, 48, 6):
            cand = (now - timedelta(hours=back_h)).replace(minute=0, second=0, microsecond=0)
            cyc_hour = (cand.hour // 6) * 6
            init_dt = cand.replace(hour=cyc_hour)
            dstr = init_dt.strftime("%Y%m%d")
            hh = f"{cyc_hour:02d}"
            if cyc_hour not in (0, 12):
                continue
            for mirror_base in (gcs_base, s3_base):
                idx_url = f"{mirror_base}/{dstr}/{hh}z/{model}/0p25/oper/{dstr}{hh}0000-24h-oper-fc.index"
                try:
                    resp = bounded_http_get(idx_url, provider_id="ecmwf-open-data", timeout_s=8.0, max_attempts=2)
                    entries = [json.loads(line) for line in resp.text.splitlines() if line.strip()]
                    sfc = {e.get("param"): e for e in entries if e.get("levtype") == "sfc"}
                    if "2t" in sfc:
                        return {
                            "provider_id": "ecmwf-open-data",
                            "model_id": f"ecmwf-{model}-0p25",
                            "model_version": f"{dstr}_{hh}z",
                            "init_time_utc": init_dt.isoformat(),
                            "index_url": idx_url,
                            "mirror_base_url": mirror_base,
                            "sfc_params_available": sorted(str(k) for k in sfc.keys()),
                            "two_t_byte_length": sfc["2t"].get("_length"),
                        }
                except ProviderError:
                    continue
        raise ProviderError("ecmwf-open-data", ProviderErrorKind.UNAVAILABLE, f"No recent ECMWF {model} index found")

    def normalize_extracted_steps(
        self,
        raw_payload: dict[str, Any],
        locations: list[LocationMetadata],
        *,
        ingested_at_utc: datetime | None = None,
    ) -> list[ForecastPoint]:
        """Normalize decoded ECMWF IFS/AIFS point steps (from worker eccodes decode or fixtures)."""
        issued_raw = raw_payload.get("init_time_utc") or raw_payload.get("issued_utc")
        steps = raw_payload.get("steps")
        if not issued_raw or not isinstance(steps, list):
            raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "Missing init_time_utc or steps")
        init_dt = datetime.fromisoformat(str(issued_raw).replace("Z", "+00:00"))
        if init_dt.tzinfo is None:
            raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "init_time_utc must include timezone")
        init_utc = init_dt.astimezone(timezone.utc)
        ingest_ts = (ingested_at_utc or datetime.now(timezone.utc)).astimezone(timezone.utc)
        model_id = str(raw_payload.get("model_id") or "ecmwf-ifs-0p25")
        model_ver = str(raw_payload.get("model_version") or init_utc.strftime("%Y%m%d_%Hz"))
        attr = self._cfg.get("attribution", "ECMWF Open Data (CC BY 4.0)")

        points: list[ForecastPoint] = []
        for loc in locations:
            prev_tp_mm: float | None = None
            prev_lead_h: int | None = None
            for step in sorted(steps, key=lambda s: int(s["lead_hours"])):
                lead_h = int(step["lead_hours"])
                valid_utc = init_utc + timedelta(hours=lead_h)

                def _pt(var: str, val: float | None, unit: str, orig_v: float | None, orig_u: str, acc: int | None = None) -> ForecastPoint:
                    prov = ProvenanceMeta(
                        provider_id="ecmwf-open-data",
                        dataset_id="ifs-0p25-oper" if "ifs" in model_id else "aifs-0p25-oper",
                        variable=var,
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
                        processing_version=model_ver,
                        license_id="CC-BY-4.0",
                        attribution=attr,
                    )
                    return ForecastPoint(
                        provider_id="ecmwf-open-data",
                        dataset_id=prov.dataset_id,
                        model_id=model_id,
                        model_version=model_ver,
                        location_key=loc.location_key,
                        lat=loc.lat,
                        lon=loc.lon,
                        location_timezone=loc.timezone_name,
                        init_time_utc=init_utc,
                        valid_time_utc=valid_utc,
                        ingested_at_utc=ingest_ts,
                        lead_hours=lead_h,
                        accumulation_interval_hours=acc,
                        variable=var,
                        value=val,
                        unit=unit,
                        original_value=orig_v,
                        original_unit=orig_u,
                        provenance=prov,
                    )

                t_c: float | None = None
                if step.get("2t") is not None or step.get("t2m") is not None:
                    raw_k = float(step.get("2t") if step.get("2t") is not None else step["t2m"])
                    t_c = round(raw_k - 273.15, 2) if raw_k > 150.0 else round(raw_k, 2)
                    points.append(_pt("t2m", t_c, "degC", raw_k, "K" if raw_k > 150.0 else "degC"))

                if step.get("2d") is not None and t_c is not None:
                    raw_dk = float(step["2d"])
                    td_c = round(raw_dk - 273.15, 2) if raw_dk > 150.0 else round(raw_dk, 2)
                    points.append(_pt("rh", _rh_from_temp_dewpoint(t_c, td_c), "%", raw_dk, "K"))

                if step.get("tp") is not None:
                    # ECMWF IFS `tp` is cumulative meters from cycle start; convert m -> step incremental mm
                    raw_m = max(0.0, float(step["tp"]))
                    cum_mm = raw_m * 1000.0 if raw_m < 2.0 else raw_m
                    if prev_tp_mm is not None and prev_lead_h is not None and lead_h > prev_lead_h:
                        delta_mm = max(0.0, round(cum_mm - prev_tp_mm, 3))
                        interval_h = lead_h - prev_lead_h
                        points.append(_pt("tp", round(delta_mm / interval_h, 3), "mm/h", raw_m, "m", acc=interval_h))
                    else:
                        points.append(_pt("tp", round(cum_mm, 3), "mm", raw_m, "m", acc=lead_h))
                    prev_tp_mm = cum_mm
                    prev_lead_h = lead_h

                if step.get("msl") is not None:
                    raw_pa = float(step["msl"])
                    hpa = round(raw_pa / 100.0, 2) if raw_pa > 2000 else round(raw_pa, 2)
                    points.append(_pt("msl", hpa, "hPa", raw_pa, "Pa" if raw_pa > 2000 else "hPa"))

                if step.get("tcc") is not None:
                    raw_frac = float(step["tcc"])
                    pct = round(max(0.0, min(100.0, raw_frac * 100.0 if raw_frac <= 1.0 else raw_frac)), 1)
                    points.append(_pt("tcc", pct, "%", raw_frac, "1" if raw_frac <= 1.0 else "%"))

                u_raw = step.get("10u") if step.get("10u") is not None else step.get("u10")
                v_raw = step.get("10v") if step.get("10v") is not None else step.get("v10")
                if u_raw is not None and v_raw is not None:
                    u_f, v_f = float(u_raw), float(v_raw)
                    spd = round(math.hypot(u_f, v_f), 2)
                    wdir = round((math.degrees(math.atan2(-u_f, -v_f)) + 360.0) % 360.0, 1)
                    points.append(_pt("wind_speed", spd, "m/s", spd, "m/s"))
                    points.append(_pt("wind_dir_deg", wdir, "deg", wdir, "deg"))
        return points

    def parse_and_normalize(self, raw_payload: dict[str, Any], req: ProviderRequest) -> NormalizedDataset:
        self.validate_request(req)
        loc = LocationMetadata(
            location_key=req.dataset_id,
            canonical_name=req.dataset_id,
            lat=req.lat if req.lat is not None else 19.076,
            lon=req.lon if req.lon is not None else 72.8777,
        )
        pts = self.normalize_extracted_steps(raw_payload, [loc])
        if not pts:
            raise ProviderError("ecmwf-open-data", ProviderErrorKind.SCHEMA_INVALID, "No ECMWF forecast points produced")
        return self.assess_quality(
            NormalizedDataset(provenance=pts[0].provenance, records=[p.model_dump(mode="json") for p in pts])
        )
