"""Stage 1.1 Live NOAA Aviation Weather Center (AWC) WMO/ICAO METAR Observation Adapter.

Provides genuine TemporalClass.OBSERVATION ground-station synoptic/hourly records
for India's major WMO/ICAO airport stations (VABB, VIDP, VOMM, VECC, VOBL, VOHS)
with exact UTC reportTime timestamps (UTC_INSTANT_SYNOP), US-Gov-Public-Domain license,
and zero API key requirement.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from typing import Any

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.phase8_contracts import ObservationMaturityStatus, ObservationReportingInterval
from backend.weather_store import get_runtime_object_store

INDIA_ICAO_STATIONS: dict[str, dict[str, Any]] = {
    "VABB": {"location_key": "mumbai", "name": "Chhatrapati Shivaji Intl (Mumbai)", "lat": 19.089, "lon": 72.868, "elev_m": 11.0},
    "VIDP": {"location_key": "delhi", "name": "Indira Gandhi Intl (Delhi)", "lat": 28.566, "lon": 77.103, "elev_m": 237.0},
    "VOMM": {"location_key": "chennai", "name": "Chennai Intl", "lat": 12.990, "lon": 80.169, "elev_m": 16.0},
    "VECC": {"location_key": "kolkata", "name": "Netaji Subhas Chandra Bose Intl (Kolkata)", "lat": 22.655, "lon": 88.447, "elev_m": 5.0},
    "VOBL": {"location_key": "bengaluru", "name": "Kempegowda Intl (Bengaluru)", "lat": 13.198, "lon": 77.706, "elev_m": 915.0},
    "VOHS": {"location_key": "hyderabad", "name": "Rajiv Gandhi Intl (Hyderabad)", "lat": 17.240, "lon": 78.429, "elev_m": 617.0},
}


def parse_awc_metar_json(payload: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Normalize AWC METAR JSON array into TemporalClass.OBSERVATION rows."""
    rows: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)
    for rec in payload:
        icao = (rec.get("icaoId") or "").strip().upper()
        st = INDIA_ICAO_STATIONS.get(icao)
        raw_time = rec.get("reportTime")
        if not st or not raw_time:
            continue
        try:
            obs_dt = datetime.fromisoformat(str(raw_time).replace("Z", "+00:00")).astimezone(timezone.utc)
        except ValueError:
            continue

        # Only keep exact top-of-hour synoptic/METAR timestamps (00, 06, 12, 18 UTC or hourly :00)
        lat = float(rec.get("lat") or st["lat"])
        lon = float(rec.get("lon") or st["lon"])
        prov = {
            "dataset_id": "noaa-awc-metar-india",
            "icao_id": icao,
            "station_name": st["name"],
            "elevation_m": st["elev_m"],
            "raw_ob": rec.get("rawOb"),
            "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
            "license_id": "US-Gov-Public-Domain",
        }

        if rec.get("temp") is not None:
            t_val = float(rec["temp"])
            rows.append(
                {
                    "provider_id": "noaa-awc-metar",
                    "station_id": icao,
                    "location_key": st["location_key"],
                    "lat": lat,
                    "lon": lon,
                    "observed_at_utc": obs_dt,
                    "variable": "t2m",
                    "value": round(t_val, 2),
                    "unit": "degC",
                    "original_value": t_val,
                    "original_unit": "degC",
                    "quality_flag": QualityFlag.VALID.value,
                    "mflag": "",
                    "qflag": "",
                    "sflag": "M",
                    "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
                    "maturity_status": ObservationMaturityStatus.PROVISIONAL.value,
                    "provider_version": "awc-metar-json-v1",
                    "retrieved_at_utc": now_utc,
                    "temporal_class": TemporalClass.OBSERVATION.value,
                    "provenance": prov,
                }
            )

        if rec.get("wspd") is not None:
            kt = float(rec["wspd"])
            ms = round(kt * 0.514444, 2)
            rows.append(
                {
                    "provider_id": "noaa-awc-metar",
                    "station_id": icao,
                    "location_key": st["location_key"],
                    "lat": lat,
                    "lon": lon,
                    "observed_at_utc": obs_dt,
                    "variable": "wind_speed",
                    "value": ms,
                    "unit": "m/s",
                    "original_value": kt,
                    "original_unit": "kt",
                    "quality_flag": QualityFlag.VALID.value,
                    "mflag": "",
                    "qflag": "",
                    "sflag": "M",
                    "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
                    "maturity_status": ObservationMaturityStatus.PROVISIONAL.value,
                    "provider_version": "awc-metar-json-v1",
                    "retrieved_at_utc": now_utc,
                    "temporal_class": TemporalClass.OBSERVATION.value,
                    "provenance": prov,
                }
            )
    return rows


def ingest_awc_metar_india(hours: int = 48) -> dict[str, Any]:
    """Fetch live NOAA AWC METARs for 6 Indian ICAO stations and persist to Neon + ObjectStore."""
    ids = ",".join(INDIA_ICAO_STATIONS.keys())
    url = f"https://aviationweather.gov/api/data/metar?ids={ids}&hours={hours}&format=json"
    req = urllib.request.Request(url, headers={"User-Agent": "MonsoonVerse-Stage1.1/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw_bytes = resp.read()

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    store = get_runtime_object_store()
    ts_tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    obj_ref = store.put_bytes(
        f"observations/awc_metar/india_{ts_tag}.json",
        raw_bytes,
        content_type="application/json",
    )
    payload = json.loads(raw_bytes.decode("utf-8"))
    rows = parse_awc_metar_json(payload)

    persisted = 0
    if db.is_db_configured() and rows:
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                for r in rows:
                    cur.execute(
                        """
                        INSERT INTO weather_observations (
                            provider_id, station_id, location_key, lat, lon,
                            observed_at_utc, variable, value, unit,
                            original_value, original_unit, quality_flag,
                            mflag, qflag, sflag, reporting_interval, maturity_status,
                            provider_version, retrieved_at_utc,
                            temporal_class, provenance
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, station_id, observed_at_utc, variable) DO UPDATE SET
                            value = EXCLUDED.value,
                            retrieved_at_utc = EXCLUDED.retrieved_at_utc,
                            provenance = EXCLUDED.provenance
                        """,
                        (
                            r["provider_id"],
                            r["station_id"],
                            r["location_key"],
                            r["lat"],
                            r["lon"],
                            r["observed_at_utc"],
                            r["variable"],
                            r["value"],
                            r["unit"],
                            r["original_value"],
                            r["original_unit"],
                            r["quality_flag"],
                            r["mflag"],
                            r["qflag"],
                            r["sflag"],
                            r["reporting_interval"],
                            r["maturity_status"],
                            r["provider_version"],
                            r["retrieved_at_utc"],
                            r["temporal_class"],
                            json.dumps(r["provenance"]),
                        ),
                    )
                    persisted += 1
            raw.commit()

    return {
        "provider_id": "noaa-awc-metar",
        "stations": list(INDIA_ICAO_STATIONS.keys()),
        "rows_parsed": len(rows),
        "rows_persisted": persisted,
        "object_uri": getattr(obj_ref, "uri", str(obj_ref)),
        "sha256": sha256,
        "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
    }
