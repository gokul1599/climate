"""Phase 7.1 India Observation Source Catalogue.

Documents official India meteorological observation sources, native units,
time conventions, licensing, redistribution constraints, and live availability.
"""
from __future__ import annotations

import json
from typing import Any

from backend import db

INDIA_OBSERVATION_CATALOGUE: list[dict[str, Any]] = [
    {
        "dataset_id": "imd-gridded-rainfall-0p25",
        "provider_id": "imd",
        "product_name": "IMD 0.25° × 0.25° Daily Gridded Rainfall (Pai et al., 2014)",
        "variables": ["tp"],
        "temporal_coverage": "1901-01-01 to 2024-12-31 (archive)",
        "spatial_coverage": "India Mainland (6.5N–38.5N, 66.5E–100.0E)",
        "spatial_resolution": "0.25° × 0.25° (135 × 129 grid)",
        "native_units": "mm (24h accumulated rainfall ending 08:30 IST / 03:00 UTC)",
        "time_convention": "IST_0830_24H",
        "access_method": "NetCDF / Binary GRD (imdpune.gov.in or locally staged official file)",
        "credentials_required": False,
        "license_id": "IMD-Research-NonCommercial",
        "redistribution_permitted": False,
        "citation": "Pai, D. S., et al. (2014), Development of a new high spatial resolution (0.25° × 0.25°) long period (1901–2010) daily gridded rainfall data set over India, Mausam, 65(1), 1–18.",
        "availability_status": "TLS_OR_PORTAL_GATED",
        "suitability": "PRIMARY_GRIDDED_RAINFALL_VERIFICATION (grid-to-grid pathway; requires official file staging when imdpune.gov.in TLS chain fails)",
    },
    {
        "dataset_id": "imd-dsp-station-obs",
        "provider_id": "imd",
        "product_name": "IMD Data Service Portal Surface / AWS / Daily Rainfall",
        "variables": ["tp", "t2m_max", "t2m_min", "rh", "ws10m"],
        "temporal_coverage": "Operational & Historical (station-dependent)",
        "spatial_coverage": "India National Station Network",
        "spatial_resolution": "Point Station",
        "native_units": "mm, degC, %, m/s",
        "time_convention": "IST_0830_24H / 0300_UTC",
        "access_method": "Portal Request (https://dsp.imdpune.gov.in/)",
        "credentials_required": True,
        "license_id": "IMD-DSP-Restricted",
        "redistribution_permitted": False,
        "citation": "India Meteorological Department Data Supply Portal (dsp.imdpune.gov.in).",
        "availability_status": "PORTAL_REGISTRATION_REQUIRED",
        "suitability": "OFFICIAL_POINT_VERIFICATION (blocked until DSP credentials/license granted)",
    },
    {
        "dataset_id": "noaa-ghcn-daily-india",
        "provider_id": "noaa-ncei",
        "product_name": "NOAA NCEI GHCN-Daily India WMO/GSN Station Network",
        "variables": ["tp", "t2m_max", "t2m_min", "tavg"],
        "temporal_coverage": "1901 to present (station-dependent, up to 2026-11)",
        "spatial_coverage": "India (3,807 catalogued stations; active WMO/GSN synoptic subset)",
        "spatial_resolution": "Point Station (with lat, lon, elevation_m)",
        "native_units": "PRCP tenths of mm; TMAX/TMIN/TAVG tenths of degC",
        "time_convention": "LOCAL_SYNOPTIC_DAY (08:30 IST for Indian WMO stations)",
        "access_method": "HTTPS CSV (ncei.noaa.gov/data/global-historical-climatology-network-daily/access/)",
        "credentials_required": False,
        "license_id": "US-Gov-Public-Domain (WMO Res. 40)",
        "redistribution_permitted": True,
        "citation": "Menne, M. J., et al. (2012), An Overview of the Global Historical Climatology Network-Daily Database, J. Atmos. Oceanic Technol., 29, 897–910.",
        "availability_status": "HEALTHY_LIVE",
        "suitability": "PRIMARY_LIVE_POINT_VERIFICATION (true TemporalClass.OBSERVATION ground-station records)",
    },
    {
        "dataset_id": "imd-gridded-temp-1p0",
        "provider_id": "imd",
        "product_name": "IMD 1.0° × 1.0° Daily Maximum & Minimum Temperature",
        "variables": ["t2m_max", "t2m_min"],
        "temporal_coverage": "1951–2024 (archive)",
        "spatial_coverage": "India Mainland (7.5N–37.5N, 67.5E–97.5E)",
        "spatial_resolution": "1.0° × 1.0°",
        "native_units": "degC",
        "time_convention": "IST_CALENDAR_DAY",
        "access_method": "NetCDF / Binary (imdpune.gov.in)",
        "credentials_required": False,
        "license_id": "IMD-Research-NonCommercial",
        "redistribution_permitted": False,
        "citation": "Srivastava, A. K., et al. (2009), Development of a high resolution daily gridded temperature data set (1969–2005) for the Indian region, Atmos. Sci. Lett., 10, 249–254.",
        "availability_status": "TLS_OR_PORTAL_GATED",
        "suitability": "TEMPERATURE_EXTREMES_ONLY (never compare TMAX/TMIN directly against daily mean T2M)",
    },
]


def sync_observation_catalogue_to_db() -> int:
    if not db.is_db_configured():
        return 0
    count = 0
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                for item in INDIA_OBSERVATION_CATALOGUE:
                    cur.execute(
                        """
                        INSERT INTO observation_dataset_catalogue (
                            dataset_id, provider_id, product_name, variables,
                            temporal_coverage, spatial_coverage, spatial_resolution,
                            native_units, time_convention, access_method,
                            credentials_required, license_id, redistribution_permitted,
                            citation, availability_status, suitability, last_checked_utc
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
                        ON CONFLICT (dataset_id) DO UPDATE SET
                            availability_status = EXCLUDED.availability_status,
                            suitability = EXCLUDED.suitability,
                            last_checked_utc = NOW()
                        """,
                        (
                            item["dataset_id"],
                            item["provider_id"],
                            item["product_name"],
                            json.dumps(item["variables"]),
                            item["temporal_coverage"],
                            item["spatial_coverage"],
                            item["spatial_resolution"],
                            item["native_units"],
                            item["time_convention"],
                            item["access_method"],
                            item["credentials_required"],
                            item["license_id"],
                            item["redistribution_permitted"],
                            item["citation"],
                            item["availability_status"],
                            item["suitability"],
                        ),
                    )
                    count += 1
            raw.commit()
    except Exception:
        return 0
    return count


def list_observation_catalogue() -> list[dict[str, Any]]:
    return [dict(item) for item in INDIA_OBSERVATION_CATALOGUE]
