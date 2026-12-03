"""NASA NSIDC SMAP Enhanced L3 Radiometer Global Daily 9 km Soil Moisture (SPL3SMP_E v006) Adapter.

Official resources:
- https://nsidc.org/data/SPL3SMP_E
- https://search.earthdata.nasa.gov/

Strictly enforces:
- Surface sensing depth ONLY (~0-5 cm, is_root_zone=False). Never labeled root-zone soil moisture!
- Official `retrieval_qual_flag` (0 or 8 = recommended quality) & `surface_flag` bitmask decoding.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.phase4_contracts import SoilMoistureRecord, SoilProductType

# Bit positions in SMAP surface_flag (NSIDC SPL3SMP_E User Guide)
SMAP_SURFACE_FLAG_BITS: dict[int, str] = {
    0: "static_water_fraction",
    1: "radar_water_fraction",
    2: "coastal_proximity",
    3: "urban_area",
    4: "precipitation_detected",
    5: "snow_or_ice",
    6: "frozen_ground_model",
    7: "frozen_ground_radar",
    8: "mountainous_topography",
    9: "dense_vegetation_vwc_gt_3kg_m2",
    10: "rfi_contamination",
}


def decode_smap_surface_flags(surface_flag: int) -> list[str]:
    return [name for bit, name in SMAP_SURFACE_FLAG_BITS.items() if (int(surface_flag) & (1 << bit)) != 0]


def is_smap_retrieval_acceptable(retrieval_qual_flag: int, surface_flags: list[str]) -> bool:
    """NASA NSIDC recommended quality: retrieval_qual_flag in {0, 8} and no fatal surface masks."""
    if int(retrieval_qual_flag) not in (0, 8):
        return False
    fatal_masks = {"static_water_fraction", "urban_area", "snow_or_ice", "frozen_ground_model", "rfi_contamination"}
    return not any(f in fatal_masks for f in surface_flags)


class NASASMAPAdapter:
    """Typed NASA SMAP SPL3SMP_E v006 surface soil-moisture adapter."""

    provider_id = "nasa-nsidc-smap"
    product_id = "SPL3SMP_E-v006"

    def has_credentials(self) -> bool:
        return bool(os.getenv("EARTHDATA_TOKEN", "").strip() or os.getenv("NASA_EARTHDATA_TOKEN", "").strip())

    def parse_smap_retrievals(self, rows: list[dict[str, Any]]) -> list[SoilMoistureRecord]:
        now_utc = datetime.now(timezone.utc)
        out: list[SoilMoistureRecord] = []
        for r in rows:
            vt = datetime.fromisoformat(str(r["valid_time_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            rqf = int(r.get("retrieval_qual_flag", 0))
            sf_int = int(r.get("surface_flag", 0))
            flags = decode_smap_surface_flags(sf_int)
            acceptable = is_smap_retrieval_acceptable(rqf, flags)
            val = float(r["soil_moisture"]) if r.get("soil_moisture") is not None else None
            if val is not None and not (0.0 <= val <= 1.0):
                val = None
                acceptable = False
            out.append(
                SoilMoistureRecord(
                    provider_id=self.provider_id,
                    product_id=self.product_id,
                    product_type=SoilProductType.SATELLITE_SURFACE_RETRIEVAL,
                    temporal_class=TemporalClass.OBSERVATION,
                    valid_time_utc=vt,
                    ingested_at_utc=now_utc,
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    grid_id=r.get("grid_id"),
                    spatial_resolution="9 km EASE-Grid 2.0",
                    depth_interval_cm="0-5 cm (L-band surface)",
                    is_root_zone=False,  # SMAP L-band radiometer senses top ~5 cm ONLY
                    volumetric_water_m3_m3=val,
                    unit="m3/m3",
                    retrieval_qual_flag=rqf,
                    surface_flags=flags,
                    quality_acceptable=acceptable and (val is not None),
                    quality_flag=QualityFlag.VALID if (acceptable and val is not None) else QualityFlag.PRELIMINARY,
                    processing_version="v006",
                    license_id="NASA-Open-Data",
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id=self.provider_id,
                        dataset_id=self.product_id,
                        variable="soil_moisture",
                        units="1",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="9 km EASE-Grid 2.0",
                        temporal_resolution="24h",
                        temporal_class=TemporalClass.OBSERVATION,
                        reference_time_utc=vt,
                        valid_from_utc=vt,
                        ingested_at_utc=now_utc,
                        processing_version="v006",
                        quality_flags=[QualityFlag.VALID if acceptable else QualityFlag.PRELIMINARY],
                        license_id="NASA-Open-Data",
                        attribution="NASA NSIDC DAAC SMAP SPL3SMP_E v006",
                        limitations="Satellite L-band surface retrieval (~0-5 cm ONLY); not root-zone soil moisture.",
                    ),
                )
            )
        return out
