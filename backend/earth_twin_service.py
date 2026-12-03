"""Phase 5 Earth Twin 2D Engine, Ocean, Air Quality, Nowcasting & Exposure Service.

Integrates all five Phase 5 systems under one shared MapLayerDescriptor registry,
common ProvenanceMeta & TemporalClass contracts, and honest availability gates.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification
from backend.monsoon_service import get_monsoon_service
from backend.phase5_contracts import (
    ExposureIntersectionResult,
    MapLayerCategory,
    MapLayerDescriptor,
)
from backend.providers.cmems_ocean_adapter import CMEMSOceanAdapter
from backend.providers.cpcb_openaq_adapter import CPCBAndOpenAQAdapter
from backend.providers.nowcast_firms_adapter import NowcastAndFIRMSAdapter
from backend.weather_locations_catalog import list_core_locations

EXPOSURE_DATASETS: list[dict[str, Any]] = [
    {
        "dataset_id": "worldpop-india-1km",
        "display_name": "WorldPop Unconstrained Global Mosaics (1 km)",
        "category": "population",
        "reference_year": 2020,
        "spatial_resolution": "1 km (~30 arcsec)",
        "license_id": "CC-BY-4.0",
        "attribution": "WorldPop (University of Southampton)",
        "commercial_allowed": True,
        "access_status": "REFERENCE_METADATA (COG raster ingestion deferred to object store)",
    },
    {
        "dataset_id": "ghsl-built-s-2025",
        "display_name": "Copernicus GHSL Built-up Surface",
        "category": "settlements",
        "reference_year": 2020,
        "spatial_resolution": "100 m",
        "license_id": "CC-BY-4.0",
        "attribution": "European Commission JRC GHSL",
        "commercial_allowed": True,
        "access_status": "REFERENCE_METADATA",
    },
    {
        "dataset_id": "osm-india-critical-infra",
        "display_name": "OpenStreetMap India Hospitals, Schools & Primary Roads",
        "category": "infrastructure",
        "reference_year": 2026,
        "spatial_resolution": "vector",
        "license_id": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors (ODbL)",
        "commercial_allowed": True,
        "access_status": "REFERENCE_METADATA (PMTiles vector archive target)",
    },
]


def _layer_prov(provider_id: str, dataset_id: str, variable: str, units: str, tc: TemporalClass, license_id: str) -> ProvenanceMeta:
    now_utc = datetime.now(timezone.utc)
    return ProvenanceMeta(
        schema_version="1.0",
        provider_id=provider_id,
        dataset_id=dataset_id,
        variable=variable,
        units=units,
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="0.25 deg / vector",
        temporal_resolution="6h",
        temporal_class=tc,
        reference_time_utc=now_utc,
        valid_from_utc=now_utc,
        ingested_at_utc=now_utc,
        processing_version="phase5-earthtwin-1.0",
        quality_flags=[QualityFlag.VALID],
        license_id=license_id,
        attribution=provider_id,
    )


class EarthTwinService:
    def __init__(self) -> None:
        self._cmems = CMEMSOceanAdapter()
        self._aq = CPCBAndOpenAQAdapter()
        self._nowcast = NowcastAndFIRMSAdapter()

    def get_map_layers(self) -> list[dict[str, Any]]:
        now_utc = datetime.now(timezone.utc)
        layers = [
            MapLayerDescriptor(
                layer_id="india-admin-boundaries",
                layer_name="India States & UTs (DataMeet)",
                category=MapLayerCategory.BOUNDARIES,
                data_source="DataMeet Admin2",
                dataset_id="datameet-india-states",
                variable="admin_boundary",
                units="index",
                temporal_class=TemporalClass.REANALYSIS,
                valid_time_utc=now_utc,
                spatial_resolution="vector (PMTiles / TopoJSON)",
                geographic_coverage="India (28 States, 8 UTs)",
                attribution="DataMeet India Boundaries (CC BY 4.0)",
                availability_state="AVAILABLE",
                protocol="pmtiles",
                legend={"type": "categorical", "items": [{"label": "State / UT Boundary", "color": "#C7F36B"}]},
                provenance=_layer_prov("datameet", "datameet-india-states", "admin_boundary", "index", TemporalClass.REANALYSIS, "CC-BY-4.0"),
            ),
            MapLayerDescriptor(
                layer_id="gfs-live-city-weather",
                layer_name="Live NOAA GFS 0.25° City Forecast Points",
                category=MapLayerCategory.WEATHER,
                data_source="NOAA / NCEP GFS",
                dataset_id="noaa-gfs-0p25",
                variable="t2m",
                units="degC",
                temporal_class=TemporalClass.FORECAST,
                valid_time_utc=now_utc,
                spatial_resolution="0.25 deg point extraction",
                geographic_coverage="26 Indian Reference Cities",
                attribution="NOAA / NCEP (Public Domain)",
                availability_state="AVAILABLE",
                protocol="geojson",
                legend={"type": "continuous", "min": 5, "max": 45, "units": "°C", "colors": ["#38BDF8", "#C7F36B", "#F97316"]},
                provenance=_layer_prov("noaa-gfs", "noaa-gfs-0p25", "t2m", "degC", TemporalClass.FORECAST, "US-Gov-Public-Domain"),
            ),
            MapLayerDescriptor(
                layer_id="cmems-indian-ocean-sst",
                layer_name="Indian Ocean SST & Currents (CMEMS PHY 001_024)",
                category=MapLayerCategory.OCEAN,
                data_source="Copernicus Marine Service",
                dataset_id="GLOBAL_ANALYSISFORECAST_PHY_001_024",
                variable="thetao",
                units="degC",
                temporal_class=TemporalClass.FORECAST,
                spatial_resolution="0.083 deg (~8 km, 50 depth levels)",
                geographic_coverage="Arabian Sea, Bay of Bengal, Indian Ocean",
                attribution="Copernicus Marine Service (CMEMS)",
                availability_state="AVAILABLE" if self._cmems.has_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                protocol="cog",
                legend={"type": "continuous", "min": 22, "max": 32, "units": "°C", "colors": ["#0284C7", "#22D3EE", "#FACC15"]},
                provenance=_layer_prov("copernicus-marine-cmems", "GLOBAL_ANALYSISFORECAST_PHY_001_024", "thetao", "degC", TemporalClass.FORECAST, "Copernicus-Marine-Open-Licence"),
            ),
            MapLayerDescriptor(
                layer_id="cpcb-openaq-stations",
                layer_name="India Air Quality Stations (CPCB / OpenAQ v3)",
                category=MapLayerCategory.AIR_QUALITY,
                data_source="CPCB & OpenAQ v3",
                dataset_id="cpcb-openaq-india",
                variable="pm25",
                units="ug/m3",
                temporal_class=TemporalClass.OBSERVATION,
                spatial_resolution="station",
                geographic_coverage="India CAAQMS / OpenAQ Stations",
                attribution="CPCB India & OpenAQ",
                availability_state="AVAILABLE" if (self._aq.has_cpcb_credentials() or self._aq.has_openaq_credentials()) else "ACCESS_REQUIRES_CREDENTIALS",
                protocol="geojson",
                legend={"type": "categorical", "items": [{"label": "Good (0-50)", "color": "#22C55E"}, {"label": "Moderate (101-200)", "color": "#EAB308"}, {"label": "Severe (401-500)", "color": "#DC2626"}]},
                provenance=_layer_prov("cpcb-india", "cpcb-openaq-india", "pm25", "ug/m3", TemporalClass.OBSERVATION, "NDSAP-India"),
            ),
            MapLayerDescriptor(
                layer_id="imd-radar-firms-nowcast",
                layer_name="IMD Radar / Lightning & NASA FIRMS Hotspots",
                category=MapLayerCategory.RADAR,
                data_source="IMD & NASA FIRMS",
                dataset_id="imd-radar-firms-viirs",
                variable="radar_and_hotspots",
                units="1",
                temporal_class=TemporalClass.OBSERVATION,
                spatial_resolution="375 m (VIIRS) / Radar mosaic",
                geographic_coverage="India",
                attribution="IMD & NASA FIRMS",
                availability_state="AVAILABLE" if (self._nowcast.has_imd_credentials() or self._nowcast.has_firms_key()) else "ACCESS_REQUIRES_CREDENTIALS",
                protocol="raster_tiles",
                legend={"type": "categorical", "items": [{"label": "VIIRS Thermal Hotspot", "color": "#F97316"}, {"label": "IMD Lightning", "color": "#FACC15"}]},
                provenance=_layer_prov("nasa-firms", "imd-radar-firms-viirs", "radar_and_hotspots", "1", TemporalClass.OBSERVATION, "NASA-Open-Data"),
            ),
        ]
        return [l.model_dump(mode="json") for l in layers]

    def get_live_city_geojson(self) -> dict[str, Any]:
        """Build real GeoJSON FeatureCollection from live NOAA GFS 26-city forecast points."""
        monsoon = get_monsoon_service()
        locs = list_core_locations()
        features: list[dict[str, Any]] = []
        for loc in locs:
            summary = monsoon._compute_location_rain_summary(loc.location_key)
            if not summary["has_data"]:
                continue
            features.append(
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [loc.lon, loc.lat]},
                    "properties": {
                        "location_key": loc.location_key,
                        "name": loc.canonical_name,
                        "state": loc.state,
                        "t2m_c": summary.get("latest_t2m_c"),
                        "rh_pct": summary.get("latest_rh_pct"),
                        "wind_ms": summary.get("latest_wind_ms"),
                        "max_24h_rain_mm": summary.get("max_24h_mm"),
                        "provider_id": summary.get("provider_id"),
                        "valid_time_utc": summary.get("latest_valid_utc"),
                        "temporal_class": "forecast",
                    },
                }
            )
        return {"type": "FeatureCollection", "features": features}

    def get_ocean_overview(self) -> dict[str, Any]:
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "provider_id": self._cmems.provider_id,
            "credentials_configured": self._cmems.has_credentials(),
            "access_status": "LIVE_ACCESS" if self._cmems.has_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
            "products": [
                {
                    "product_id": "GLOBAL_ANALYSISFORECAST_PHY_001_024",
                    "display_name": "Global Ocean Physics Analysis and Forecast",
                    "spatial_resolution": "0.083 deg (~8 km), 50 depth levels",
                    "temporal_resolution": "Hourly / Daily",
                    "variables": ["thetao (SST/T)", "so (Salinity)", "uo/vo (Currents)", "zos (SSH)", "mlotst (Mixed Layer Depth)"],
                    "license": "Copernicus Marine Open Licence",
                },
                {
                    "product_id": "GLOBAL_ANALYSISFORECAST_WAV_001_027",
                    "display_name": "Global Ocean Waves Analysis and Forecast",
                    "spatial_resolution": "0.083 deg (~8-9 km)",
                    "temporal_resolution": "3-hourly instantaneous",
                    "variables": ["VHM0 (Significant Wave Height)", "VTPK (Peak Period)", "VMDR (Wave Direction)", "Swell"],
                    "license": "Copernicus Marine Open Licence",
                },
            ],
            "imd_marine_warnings": {
                "imd_configured": self._nowcast.has_imd_credentials(),
                "warnings": [],
                "status_message": "IMD Port/Coastal/Fishermen warning API unconfigured; zero marine warnings fabricated.",
            },
            "scientific_note": "CMEMS subsets cover Arabian Sea & Bay of Bengal via Copernicus Marine Toolbox when configured; delayed analysis is never labeled real-time buoy observation.",
        }

    def get_air_quality_overview(self) -> dict[str, Any]:
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "sources": [
                {
                    "provider_id": "cpcb-india",
                    "display_name": "CPCB National AQI & CAAQMS",
                    "authority": "Primary Indian AQI Authority",
                    "credentials_configured": self._aq.has_cpcb_credentials(),
                    "access_status": "LIVE_ACCESS" if self._aq.has_cpcb_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                    "note": "Official Indian AQI uses >=3 pollutants (incl. PM2.5 or PM10) and >=16h/24h completeness. Never substituted with US AQI.",
                },
                {
                    "provider_id": "openaq-v3",
                    "display_name": "OpenAQ v3 Global Stations",
                    "authority": "Supplementary Observational Aggregator",
                    "credentials_configured": self._aq.has_openaq_credentials(),
                    "access_status": "LIVE_ACCESS" if self._aq.has_openaq_credentials() else "ACCESS_REQUIRES_CREDENTIALS",
                    "rate_limit": "60 req/min, 2,000 req/hr (X-API-Key server-side)",
                    "note": "Incomplete India coverage; never used as a substitute for official CPCB AQI.",
                },
            ],
            "stations": [],
            "scientific_note": "No synthetic station AQI is generated when CPCB/OpenAQ keys are absent.",
        }

    def get_nowcast_overview(self) -> dict[str, Any]:
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "imd_radar": {
                "imd_configured": self._nowcast.has_imd_credentials(),
                "status": "NOT_CONFIGURED",
                "note": "IMD Radar imagery requires portal credentials & static IP; precipitation rates are never inferred from uncalibrated color palettes.",
            },
            "imd_lightning": {
                "imd_configured": self._nowcast.has_imd_credentials(),
                "status": "NOT_CONFIGURED",
                "note": "Distinguishes actual detected lightning events from official nowcast probability and model convective risk.",
            },
            "nasa_firms": {
                "firms_key_configured": self._nowcast.has_firms_key(),
                "status": "ACCESS_REQUIRES_CREDENTIALS" if not self._nowcast.has_firms_key() else "LIVE_ACCESS",
                "rate_limit": "5,000 transactions / 10 min",
                "note": "VIIRS/MODIS active-fire detections are satellite thermal hotspots, NOT independent confirmation of active wildfires.",
                "detections": [],
            },
        }

    def get_exposure_overview(self) -> dict[str, Any]:
        monsoon = get_monsoon_service()
        hazards = monsoon.get_extreme_events_summary()
        intersections: list[dict[str, Any]] = []
        for r in hazards.get("extreme_rainfall", [])[:3]:
            if r["max_24h_mm"] >= 15.6:
                res = ExposureIntersectionResult(
                    intersection_id=f"exp-int-{r['location_key']}",
                    hazard_title=f"Forecast 24h Rainfall ({r['max_24h_mm']} mm) — {r['canonical_name']}",
                    hazard_classification=ScientificClassification.MODEL_FORECAST,
                    exposure_dataset_id="worldpop-india-1km",
                    exposure_reference_year=2020,
                    exposure_spatial_resolution="1 km raster vs 0.25 deg NWP point",
                    intersection_method="City-point buffer intersection (requires WorldPop COG raster in object store for population count)",
                    region_name=f"{r['canonical_name']}, {r['state']}",
                    estimated_population_exposure=None,
                    affected_asset_count=0,
                    missing_coverage_pct=100.0,
                    uncertainty_note="WorldPop 2020 1 km COG not yet staged in object store; population exposure count withheld rather than fabricated.",
                    provenance=_layer_prov("worldpop", "worldpop-india-1km", "population_exposure", "1", TemporalClass.FORECAST, "CC-BY-4.0"),
                )
                intersections.append(res.model_dump(mode="json"))

        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "datasets": EXPOSURE_DATASETS,
            "intersections": intersections,
            "scientific_note": (
                "Hazard, Exposure, and Vulnerability are strictly separated. "
                "No casualty, damage, or economic loss estimates are fabricated from spatial overlap."
            ),
        }


_earth_twin_service: EarthTwinService | None = None


def get_earth_twin_service() -> EarthTwinService:
    global _earth_twin_service
    if _earth_twin_service is None:
        _earth_twin_service = EarthTwinService()
    return _earth_twin_service
