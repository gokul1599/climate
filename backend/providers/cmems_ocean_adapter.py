"""Copernicus Marine Service (CMEMS) Ocean & Coastal Adapter + IMD Marine Warnings.

Official products:
- GLOBAL_ANALYSISFORECAST_PHY_001_024 (1/12 deg ~0.083 deg, 50 depth levels, hourly/daily)
- GLOBAL_ANALYSISFORECAST_WAV_001_027 (1/12 deg ~0.083 deg, 3-hourly wave spectrum & partitions)

Uses Copernicus Marine Toolbox (`copernicusmarine` Python API/CLI) for Indian Ocean subsets
when COPERNICUSMARINE_USERNAME / COPERNICUSMARINE_PASSWORD are configured.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification
from backend.phase5_contracts import OceanPointRecord


class CMEMSOceanAdapter:
    provider_id = "copernicus-marine-cmems"

    def has_credentials(self) -> bool:
        return bool(os.getenv("COPERNICUSMARINE_USERNAME", "").strip() and os.getenv("COPERNICUSMARINE_PASSWORD", "").strip())

    def parse_ocean_points(self, rows: list[dict[str, Any]]) -> list[OceanPointRecord]:
        now_utc = datetime.now(timezone.utc)
        out: list[OceanPointRecord] = []
        for r in rows:
            vt = datetime.fromisoformat(str(r["valid_time_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            prod_id = str(r.get("product_id") or "GLOBAL_ANALYSISFORECAST_PHY_001_024")
            out.append(
                OceanPointRecord(
                    provider_id=self.provider_id,
                    product_id=prod_id,
                    dataset_id=str(r.get("dataset_id") or "cmems_mod_glo_phy_anfc_0.083deg_PT1H-m"),
                    product_version=str(r.get("product_version") or "202411"),
                    temporal_class=TemporalClass.FORECAST,
                    valid_time_utc=vt,
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    depth_m=float(r.get("depth_m", 0.0)),
                    sst_c=float(r["sst_c"]) if r.get("sst_c") is not None else None,
                    salinity_psu=float(r["salinity_psu"]) if r.get("salinity_psu") is not None else None,
                    uo_ms=float(r["uo_ms"]) if r.get("uo_ms") is not None else None,
                    vo_ms=float(r["vo_ms"]) if r.get("vo_ms") is not None else None,
                    ssh_m=float(r["ssh_m"]) if r.get("ssh_m") is not None else None,
                    mld_m=float(r["mld_m"]) if r.get("mld_m") is not None else None,
                    significant_wave_height_m=float(r["significant_wave_height_m"]) if r.get("significant_wave_height_m") is not None else None,
                    wave_period_s=float(r["wave_period_s"]) if r.get("wave_period_s") is not None else None,
                    wave_dir_deg=float(r["wave_dir_deg"]) if r.get("wave_dir_deg") is not None else None,
                    classification=ScientificClassification.MODEL_FORECAST,
                    license_id="Copernicus-Marine-Open-Licence",
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id=self.provider_id,
                        dataset_id=prod_id,
                        variable="ocean_physics_waves",
                        units="degC",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="0.083 deg (~8-9 km)",
                        temporal_resolution="1h / 3h",
                        temporal_class=TemporalClass.FORECAST,
                        reference_time_utc=vt,
                        valid_from_utc=vt,
                        ingested_at_utc=now_utc,
                        processing_version="phase5-cmems-1.0",
                        quality_flags=[QualityFlag.VALID],
                        license_id="Copernicus-Marine-Open-Licence",
                        attribution="Copernicus Marine Service (CMEMS)",
                        limitations="Model analysis/forecast product; not a real-time buoy observation.",
                    ),
                )
            )
        return out
