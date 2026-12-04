"""Phase 4 Soil Moisture Intelligence Service.

Strictly distinguishes:
- ERA5-Land (`REANALYSIS_SOIL_WATER_ESTIMATE`, 4 layers: 0-7, 7-28, 28-100, 100-289 cm, CC BY 4.0)
- NASA SMAP SPL3SMP_E (`SATELLITE_SURFACE_RETRIEVAL`, 0-5 cm surface only, quality-filtered)
- Static Soil Properties (SoilGrids WebDAV; rest.isric.org marked NOT_SUITABLE due to outage)

Never derives agricultural drought from surface soil moisture alone or fabricates readings.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.monsoon_contracts import ScientificClassification
from backend.providers.era5_land_adapter import ERA5_LAND_DEPTHS_CM, ERA5LandSoilAdapter
from backend.providers.smap_adapter import NASASMAPAdapter


def compute_available_water_fraction(
    vwc_m3_m3: float | None,
    field_capacity_m3_m3: float | None,
    wilting_point_m3_m3: float | None,
) -> dict[str, Any]:
    """Compute Plant Available Water Fraction = (theta - theta_wp) / (theta_fc - theta_wp).

    Requires verified local hydraulic parameters (fc > wp > 0). Never applies one universal threshold.
    """
    if vwc_m3_m3 is None or field_capacity_m3_m3 is None or wilting_point_m3_m3 is None:
        return {
            "status": "INSUFFICIENT_DATA",
            "available_water_fraction": None,
            "reason": "Requires measured/reanalysis VWC plus local field_capacity and wilting_point.",
        }
    fc = float(field_capacity_m3_m3)
    wp = float(wilting_point_m3_m3)
    if fc <= wp or wp <= 0.0:
        raise ValueError("Invalid soil hydraulic parameters: require field_capacity > wilting_point > 0")
    awf = max(0.0, min(1.2, (float(vwc_m3_m3) - wp) / (fc - wp)))
    return {
        "status": "COMPUTED",
        "available_water_fraction": round(awf, 4),
        "wetness_class": "DRY" if awf < 0.25 else ("OPTIMAL" if awf <= 0.85 else "WET_NEAR_SATURATION"),
        "reason": None,
    }


def compute_soil_moisture_anomaly(
    current_vwc: float | None,
    historical_vwc_samples: list[float],
) -> dict[str, Any]:
    """Compute standardized & absolute soil moisture anomaly against >= 10 compatible seasonal years."""
    clean = [float(x) for x in historical_vwc_samples if x is not None and 0.0 <= float(x) <= 1.0]
    if current_vwc is None or len(clean) < 10:
        return {
            "status": "INSUFFICIENT_DATA",
            "anomaly_m3_m3": None,
            "percentile": None,
            "sample_years": len(clean),
            "min_required_years": 10,
            "reason": "Requires >= 10 compatible seasonal years of the same product & depth layer.",
        }
    mean_hist = sum(clean) / len(clean)
    anom = round(float(current_vwc) - mean_hist, 4)
    below = sum(1 for x in clean if x <= float(current_vwc))
    pct = round((below / len(clean)) * 100.0, 1)
    return {
        "status": "COMPUTED",
        "anomaly_m3_m3": anom,
        "percentile": pct,
        "sample_years": len(clean),
        "min_required_years": 10,
        "reason": None,
    }


class SoilMoistureService:
    """Orchestrates Phase 4 Soil Moisture Intelligence."""

    def __init__(self) -> None:
        self._era5 = ERA5LandSoilAdapter()
        self._smap = NASASMAPAdapter()

    def get_overview(self, location_key: str = "mumbai") -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        return {
            "generated_at_utc": now_utc.isoformat(),
            "location_key": location_key,
            "products": [
                {
                    "provider_id": self._era5.provider_id,
                    "product_id": self._era5.product_id,
                    "product_type": "REANALYSIS_SOIL_WATER_ESTIMATE",
                    "temporal_class": "reanalysis",
                    "spatial_resolution": "0.1 deg (~9 km)",
                    "license": "CC BY 4.0",
                    "credentials_configured": self._era5.has_credentials(),
                    "access_status": "LIVE_ACCESS" if self._era5.has_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                    "required_env": ["CDSAPI_KEY"],
                    "layers": [
                        {"variable": k, "depth_cm": v[0], "is_root_zone": v[1], "unit": "m3/m3", "value": None}
                        for k, v in ERA5_LAND_DEPTHS_CM.items()
                    ],
                    "note": "Hourly land reanalysis (~5-day ERA5T lag); NOT a direct ground sensor.",
                },
                {
                    "provider_id": self._smap.provider_id,
                    "product_id": self._smap.product_id,
                    "product_type": "SATELLITE_SURFACE_RETRIEVAL",
                    "temporal_class": "observation",
                    "spatial_resolution": "9 km EASE-Grid 2.0",
                    "license": "NASA Open Data",
                    "credentials_configured": self._smap.has_credentials(),
                    "access_status": "LIVE_ACCESS" if self._smap.has_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                    "required_env": ["EARTHDATA_TOKEN"],
                    "layers": [
                        {"variable": "soil_moisture", "depth_cm": "0-5 cm (L-band surface)", "is_root_zone": False, "unit": "m3/m3", "value": None}
                    ],
                    "note": "Surface L-band satellite retrieval (~0-5 cm ONLY); filtered by retrieval_qual_flag in {0,8} & surface_flag.",
                },
                {
                    "provider_id": "isric-soilgrids",
                    "product_id": "SoilGrids-250m",
                    "product_type": "STATIC_SOIL_PROPERTY",
                    "access_status": "NOT_SUITABLE (REST API paused; use static WebDAV GeoTIFFs)",
                    "docs_url": "https://files.isric.org/soilgrids/latest/data/",
                    "note": "Static soil texture/hydraulic properties only — NOT dynamic soil moisture.",
                },
            ],
            "anomaly_status": compute_soil_moisture_anomaly(None, []),
            "scientific_note": (
                "Surface wetness (0-5 cm SMAP), root-zone water availability (7-100 cm ERA5-Land), "
                "agricultural drought, and hydrological drought are distinct concepts and are never conflated."
            ),
        }


_soil_service: SoilMoistureService | None = None


def get_soil_moisture_service() -> SoilMoistureService:
    global _soil_service
    if _soil_service is None:
        _soil_service = SoilMoistureService()
    return _soil_service
