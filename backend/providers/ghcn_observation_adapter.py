"""Phase 7.1–7.2 Live NOAA NCEI GHCN-Daily India Station Observation Adapter.

Provides genuine TemporalClass.OBSERVATION ground-station records from India's
WMO/GSN synoptic stations via NOAA NCEI public HTTPS CSVs (zero API key required,
US Public Domain / WMO Resolution 40).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

import requests

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.phase8_contracts import ObservationMaturityStatus, ObservationReportingInterval
from backend.storage import StorageError
from backend.weather_store import get_runtime_object_store

# Verified WMO/GSN Indian stations from NOAA ghcnd-stations.txt
INDIA_GHCN_STATIONS: dict[str, dict[str, Any]] = {
    "mumbai": {
        "station_id": "IN012070800",
        "wmo_id": "43003",
        "name": "BOMBAY/SANTACRUZ",
        "lat": 19.117,
        "lon": 72.85,
        "elevation_m": 14.0,
        "region": "west_coast",
    },
    "delhi": {
        "station_id": "IN022021900",
        "wmo_id": "42182",
        "name": "NEW DELHI/SAFDARJUNG",
        "lat": 28.583,
        "lon": 77.25,
        "elevation_m": 216.0,
        "region": "north_india",
    },
    "kolkata": {
        "station_id": "IN024141500",
        "wmo_id": "42809",
        "name": "CALCUTTA/DUM DUM",
        "lat": 22.65,
        "lon": 88.45,
        "elevation_m": 6.0,
        "region": "east_india",
    },
    "chennai": {
        "station_id": "IN020040900",
        "wmo_id": "43279",
        "name": "MADRAS/MINAMBAKKAM",
        "lat": 13.0,
        "lon": 80.183,
        "elevation_m": 16.0,
        "region": "south_peninsula",
    },
    "bengaluru": {
        "station_id": "IN009010100",
        "wmo_id": "43295",
        "name": "BANGALORE",
        "lat": 12.967,
        "lon": 77.583,
        "elevation_m": 921.0,
        "region": "south_peninsula",
    },
    "hyderabad": {
        "station_id": "IN001080500",
        "wmo_id": "43128",
        "name": "BEGUMPET OBSY",
        "lat": 17.45,
        "lon": 78.47,
        "elevation_m": 527.0,
        "region": "monsoon_core",
    },
    "pune": {
        "station_id": "IN012190100",
        "wmo_id": "43063",
        "name": "POONA",
        "lat": 18.533,
        "lon": 73.85,
        "elevation_m": 559.0,
        "region": "west_coast",
    },
    "ahmedabad": {
        "station_id": "IN005010600",
        "wmo_id": "42647",
        "name": "AHMADABAD",
        "lat": 23.067,
        "lon": 72.633,
        "elevation_m": 55.0,
        "region": "northwest_india",
    },
}

GHCN_VAR_SPECS: dict[str, tuple[str, str, str, float]] = {
    "PRCP": ("tp", "mm", "tenths_of_mm", 0.1),
    "TMAX": ("t2m_max", "degC", "tenths_of_degC", 0.1),
    "TMIN": ("t2m_min", "degC", "tenths_of_degC", 0.1),
    "TAVG": ("t2m", "degC", "tenths_of_degC", 0.1),
}


def classify_ghcn_reporting_interval(
    mflag: str,
    sflag: str,
    variable: str = "t2m",
) -> ObservationReportingInterval:
    """Classify GHCN-Daily reporting interval strictly per NOAA GHCN-Daily readme.txt.

    - SFLAG='2' (SSOD v2, successor to GSOD 'S'): marked SOURCE_INTERVAL_UNVERIFIED
      until official SSOD v2 cutoff documentation is verified for the station/element.
    - SFLAG='S' (GSOD): SYNOPTIC_24H_PERIOD_VERIFIED (2400 UTC per NOAA readme).
    - MFLAG in ('A','B','C','E','F') for PRCP: 6h/12h partial-day totals -> PARTIAL_DAY_ACCUMULATION.
    - SFLAG in ('I','0','1','N'): LOCAL_STANDARD_DAY (08:30 IST = 03:00 UTC for Indian stations).
    """
    m = mflag.strip().upper()
    s = sflag.strip().upper()
    if variable == "tp" and m in ("A", "B", "C", "E", "F"):
        return ObservationReportingInterval.PARTIAL_DAY_ACCUMULATION
    if s == "2":
        return ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED
    if s == "S":
        return ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED
    if s in ("I", "0", "1", "N"):
        return ObservationReportingInterval.LOCAL_STANDARD_DAY
    return ObservationReportingInterval.UNKNOWN_REPORTING_INTERVAL


def parse_ghcn_daily_csv(
    csv_text: str,
    *,
    location_key: str,
    station_meta: dict[str, Any],
    start_date: date,
    end_date: date,
) -> list[dict[str, Any]]:
    """Parse NOAA GHCN-Daily CSV into harmonized TemporalClass.OBSERVATION rows with MFLAG/QFLAG/SFLAG."""
    reader = csv.DictReader(io.StringIO(csv_text))
    rows: list[dict[str, Any]] = []
    today_utc = datetime.now(timezone.utc).date()
    retrieved_at = datetime.now(timezone.utc)

    for rec in reader:
        d_str = (rec.get("DATE") or "").strip()
        if not d_str:
            continue
        try:
            d_obj = date.fromisoformat(d_str)
        except ValueError:
            continue
        if d_obj < start_date or d_obj > end_date:
            continue

        maturity = (
            ObservationMaturityStatus.FINAL.value
            if (today_utc - d_obj).days >= 60
            else ObservationMaturityStatus.PROVISIONAL.value
        )

        for ghcn_col, (var_name, norm_unit, orig_unit, scale) in GHCN_VAR_SPECS.items():
            raw_str = (rec.get(ghcn_col) or "").strip()
            if not raw_str:
                continue
            try:
                orig_val = float(raw_str)
            except ValueError:
                continue

            attr_str = (rec.get(f"{ghcn_col}_ATTRIBUTES") or "").strip()
            parts = attr_str.split(",") if attr_str else []
            mflag = parts[0].strip() if len(parts) > 0 else ""
            qflag = parts[1].strip() if len(parts) > 1 else ""
            sflag = parts[2].strip() if len(parts) > 2 else ""

            rep_interval = classify_ghcn_reporting_interval(mflag, sflag, variable=var_name)
            if rep_interval in (
                ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED,
                ObservationReportingInterval.SYNOPTIC_24H_PERIOD,
            ):
                # NOAA GSOD daily summaries end at 24:00 UTC (represented as 23:59 UTC)
                obs_dt_utc = datetime(d_obj.year, d_obj.month, d_obj.day, 23, 59, tzinfo=timezone.utc)
            elif rep_interval == ObservationReportingInterval.LOCAL_STANDARD_DAY:
                # Indian national 08:30 IST = 03:00 UTC
                obs_dt_utc = datetime(d_obj.year, d_obj.month, d_obj.day, 3, 0, tzinfo=timezone.utc)
            else:
                # SOURCE_INTERVAL_UNVERIFIED / UNKNOWN_REPORTING_INTERVAL: date-only midnight marker
                obs_dt_utc = datetime(d_obj.year, d_obj.month, d_obj.day, 0, 0, tzinfo=timezone.utc)

            if qflag:
                q_enum = QualityFlag.DEGRADED_PROVIDER.value
                norm_val = None
            elif ghcn_col == "PRCP" and mflag.strip().upper() == "H":
                # MFLAG=H on PRCP indicates '0' reported but precipitation occurrence noted (trace/missing ambiguity)
                q_enum = QualityFlag.DEGRADED_PROVIDER.value
                norm_val = None
            elif ghcn_col == "PRCP" and orig_val < 0:
                q_enum = QualityFlag.DEGRADED_PROVIDER.value
                norm_val = None
            else:
                q_enum = QualityFlag.VALID.value
                norm_val = round(orig_val * scale, 2)

            rows.append(
                {
                    "provider_id": "noaa-ncei",
                    "station_id": station_meta["station_id"],
                    "location_key": location_key,
                    "lat": station_meta["lat"],
                    "lon": station_meta["lon"],
                    "elevation_m": station_meta["elevation_m"],
                    "observed_at_utc": obs_dt_utc,
                    "valid_date": d_str,
                    "variable": var_name,
                    "value": norm_val,
                    "unit": norm_unit,
                    "original_value": orig_val,
                    "original_unit": orig_unit,
                    "quality_flag": q_enum,
                    "mflag": mflag,
                    "qflag": qflag,
                    "sflag": sflag,
                    "reporting_interval": rep_interval.value,
                    "maturity_status": maturity,
                    "provider_version": "ghcn-daily-v3",
                    "retrieved_at_utc": retrieved_at,
                    "temporal_class": TemporalClass.OBSERVATION.value,
                    "provenance": {
                        "dataset_id": "noaa-ghcn-daily-india",
                        "station_id": station_meta["station_id"],
                        "wmo_id": station_meta["wmo_id"],
                        "station_name": station_meta["name"],
                        "elevation_m": station_meta["elevation_m"],
                        "mflag": mflag,
                        "qflag": qflag,
                        "sflag": sflag,
                        "reporting_interval": rep_interval.value,
                        "maturity_status": maturity,
                        "ghcn_attributes": attr_str,
                        "license_id": "US-Gov-Public-Domain",
                    },
                }
            )
    return rows


def ingest_ghcn_station_observations(
    *,
    location_key: str,
    start_date: date,
    end_date: date,
    connect_timeout_s: float = 8.0,
    read_timeout_s: float = 15.0,
    max_attempts: int = 2,
    deadline_s: float = 30.0,
) -> dict[str, Any]:
    """Fetch live NOAA GHCN-Daily station CSV with bounded timeouts/retries and persist to Neon."""
    if location_key not in INDIA_GHCN_STATIONS:
        raise ValueError(f"No GHCN-Daily WMO station mapped for location_key={location_key}")
    meta = INDIA_GHCN_STATIONS[location_key]
    sid = meta["station_id"]
    url = f"https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/{sid}.csv"
    t_start = time.monotonic()
    last_exc: Exception | None = None
    raw_bytes: bytes | None = None

    for attempt in range(1, max(1, max_attempts) + 1):
        elapsed = time.monotonic() - t_start
        if elapsed >= deadline_s:
            raise TimeoutError(f"GHCN deadline ({deadline_s}s) exceeded for {sid}")
        try:
            with requests.get(
                url,
                headers={"User-Agent": "MonsoonVerse-Obs/1.0"},
                timeout=(connect_timeout_s, read_timeout_s),
                stream=True,
            ) as resp:
                resp.raise_for_status()
                chunks: list[bytes] = []
                for chunk in resp.iter_content(chunk_size=65536):
                    if time.monotonic() - t_start >= deadline_s:
                        raise TimeoutError(f"GHCN stream deadline ({deadline_s}s) exceeded for {sid}")
                    if chunk:
                        chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                break
        except (requests.Timeout, TimeoutError) as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(min(2.0, 0.75 * (2 ** (attempt - 1))))
                continue
            raise TimeoutError(f"GHCN request timed out for {sid}: {exc}") from exc
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(min(2.0, 0.75 * (2 ** (attempt - 1))))
                continue
            raise RuntimeError(f"GHCN request failed for {sid}: {exc}") from exc

    if raw_bytes is None:
        raise RuntimeError(f"GHCN download failed for {sid}: {last_exc}")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    store = get_runtime_object_store()
    base_key = f"observations/ghcn/{sid}_{start_date.isoformat()}_{end_date.isoformat()}.csv"
    try:
        obj_ref = store.put_bytes(
            base_key,
            raw_bytes,
            content_type="text/csv",
        )
    except StorageError as exc:
        if getattr(exc, "kind", None) != "OBJECT_CONFLICT":
            raise
        # Preserve the original immutable snapshot and archive updated NCEI rolling CSV under content hash
        rev_key = f"observations/ghcn/{sid}_{start_date.isoformat()}_{end_date.isoformat()}_{sha256[:12]}.csv"
        obj_ref = store.put_bytes(
            rev_key,
            raw_bytes,
            content_type="text/csv",
        )
    obj_uri = getattr(obj_ref, "uri", str(obj_ref))
    rows = parse_ghcn_daily_csv(
        raw_bytes.decode("utf-8", errors="replace"),
        location_key=location_key,
        station_meta=meta,
        start_date=start_date,
        end_date=end_date,
    )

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
                            quality_flag = EXCLUDED.quality_flag,
                            mflag = EXCLUDED.mflag,
                            qflag = EXCLUDED.qflag,
                            sflag = EXCLUDED.sflag,
                            reporting_interval = EXCLUDED.reporting_interval,
                            maturity_status = EXCLUDED.maturity_status,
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
        "provider_id": "noaa-ncei",
        "dataset_id": "noaa-ghcn-daily-india",
        "location_key": location_key,
        "station_id": sid,
        "station_name": meta["name"],
        "elevation_m": meta["elevation_m"],
        "start_date": start_date.isoformat(),
        "end_date": end_date.isoformat(),
        "rows_parsed": len(rows),
        "rows_persisted": persisted,
        "object_uri": obj_uri,
        "sha256": sha256,
        "temporal_class": TemporalClass.OBSERVATION.value,
    }
