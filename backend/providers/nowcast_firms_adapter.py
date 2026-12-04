"""Weather Nowcasting (IMD Radar, Lightning, District Nowcast) & NASA FIRMS Active-Fire Adapter.

Official resources:
- https://api.imd.gov.in/public/api_reference.html
- https://firms.modaps.eosdis.nasa.gov/ (5,000 transactions / 10 min limit)
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification
from backend.phase5_contracts import FireDetectionEvent


class NowcastAndFIRMSAdapter:
    def has_imd_credentials(self) -> bool:
        return bool(os.getenv("IMD_API_KEY", "").strip() and os.getenv("IMD_JWT_TOKEN", "").strip())

    def has_firms_key(self) -> bool:
        return bool(os.getenv("NASA_FIRMS_MAP_KEY", "").strip() or os.getenv("FIRMS_MAP_KEY", "").strip())

    def parse_firms_detections(self, rows: list[dict[str, Any]]) -> list[FireDetectionEvent]:
        now_utc = datetime.now(timezone.utc)
        out: list[FireDetectionEvent] = []
        seen: set[str] = set()
        for r in rows:
            acq_dt = datetime.fromisoformat(str(r["acq_time_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            eid = f"firms-{r.get('satellite','VIIRS')}-{r['lat']:.4f}-{r['lon']:.4f}-{acq_dt.strftime('%Y%m%d%H%M')}"
            if eid in seen:
                continue
            seen.add(eid)
            out.append(
                FireDetectionEvent(
                    event_id=eid,
                    provider_id="nasa-firms",
                    product_id=str(r.get("product_id") or "VIIRS_SNPP_NRT"),
                    satellite=str(r.get("satellite") or "Suomi-NPP"),
                    sensor=str(r.get("sensor") or "VIIRS"),
                    acq_time_utc=acq_dt,
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    confidence=str(r.get("confidence") or "nominal"),
                    frp_mw=float(r["frp_mw"]) if r.get("frp_mw") is not None else None,
                    daynight=str(r.get("daynight") or "D"),
                    processing_status=str(r.get("processing_status") or "NRT"),
                    classification=ScientificClassification.OBSERVED,
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id="nasa-firms",
                        dataset_id=str(r.get("product_id") or "VIIRS_SNPP_NRT"),
                        variable="active_fire_hotspot",
                        units="1",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="375 m",
                        temporal_resolution="~60 min NRT",
                        temporal_class=TemporalClass.OBSERVATION,
                        reference_time_utc=acq_dt,
                        valid_from_utc=acq_dt,
                        ingested_at_utc=now_utc,
                        processing_version="phase5-firms-1.0",
                        quality_flags=[QualityFlag.VALID],
                        license_id="NASA-Open-Data",
                        attribution="NASA FIRMS (MODIS / VIIRS)",
                        limitations="Satellite thermal anomaly hotspot; not independent confirmation of wildfire.",
                    ),
                )
            )
        return sorted(out, key=lambda x: x.acq_time_utc, reverse=True)
