"""Copernicus CDS ERA5-Land Soil Water Reanalysis Adapter.

Official resource: https://cds.climate.copernicus.eu/datasets/reanalysis-era5-land
Variables:
  - swvl1: Volumetric soil water layer 1 (0–7 cm), m3/m3
  - swvl2: Volumetric soil water layer 2 (7–28 cm), m3/m3
  - swvl3: Volumetric soil water layer 3 (28–100 cm), m3/m3
  - swvl4: Volumetric soil water layer 4 (100–289 cm), m3/m3
License: CC BY 4.0 (Copernicus Climate Change Service / ECMWF).

Strictly labeled REANALYSIS_SOIL_WATER_ESTIMATE & TemporalClass.REANALYSIS (never live ground observation).
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.phase4_contracts import SoilMoistureRecord, SoilProductType

ERA5_LAND_DEPTHS_CM: dict[str, tuple[str, bool]] = {
    "swvl1": ("0-7 cm", False),
    "swvl2": ("7-28 cm", True),
    "swvl3": ("28-100 cm", True),
    "swvl4": ("100-289 cm", True),
}


class ERA5LandSoilAdapter:
    """Typed Copernicus ERA5-Land soil-water adapter."""

    provider_id = "copernicus-cds-era5-land"
    product_id = "reanalysis-era5-land"

    def has_credentials(self) -> bool:
        return bool(os.getenv("CDSAPI_KEY", "").strip())

    def parse_soil_water_samples(self, rows: list[dict[str, Any]]) -> list[SoilMoistureRecord]:
        now_utc = datetime.now(timezone.utc)
        out: list[SoilMoistureRecord] = []
        for r in rows:
            var = str(r.get("variable") or "swvl1")
            depth_cm, is_rz = ERA5_LAND_DEPTHS_CM.get(var, ("0-7 cm", False))
            vt = datetime.fromisoformat(str(r["valid_time_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            val = float(r["value"]) if r.get("value") is not None else None
            if val is not None and not (0.0 <= val <= 1.0):
                val = None
            out.append(
                SoilMoistureRecord(
                    provider_id=self.provider_id,
                    product_id=self.product_id,
                    product_type=SoilProductType.REANALYSIS_SOIL_WATER_ESTIMATE,
                    temporal_class=TemporalClass.REANALYSIS,
                    valid_time_utc=vt,
                    ingested_at_utc=now_utc,
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    grid_id=r.get("grid_id"),
                    spatial_resolution="0.1 deg (~9 km)",
                    depth_interval_cm=depth_cm,
                    is_root_zone=is_rz,
                    volumetric_water_m3_m3=val,
                    unit="m3/m3",
                    quality_acceptable=val is not None,
                    quality_flag=QualityFlag.VALID if val is not None else QualityFlag.MISSING,
                    processing_version="ERA5-Land-v1",
                    license_id="CC-BY-4.0",
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id=self.provider_id,
                        dataset_id=self.product_id,
                        variable=var,
                        units="1",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="0.1 deg (~9 km)",
                        temporal_resolution="1h",
                        temporal_class=TemporalClass.REANALYSIS,
                        reference_time_utc=vt,
                        valid_from_utc=vt,
                        ingested_at_utc=now_utc,
                        processing_version="ERA5-Land-v1",
                        quality_flags=[QualityFlag.VALID if val is not None else QualityFlag.MISSING],
                        license_id="CC-BY-4.0",
                        attribution="Contains modified Copernicus Climate Change Service information (ERA5-Land, CC BY 4.0)",
                        limitations="Reanalysis soil water estimate (~5-day ERA5T lag); not a direct field sensor.",
                    ),
                )
            )
        return out
