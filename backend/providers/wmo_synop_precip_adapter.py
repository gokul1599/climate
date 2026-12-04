"""Stage 2.1E Live WMO FM-12 SYNOP 24-Hour Precipitation Observation Adapter (Ogimet GTS Feed).

Retrieves official WMO/IMD 03:00 UTC (08:30 IST) surface synoptic (AAXX) messages
for India's 8 mapped WMO/GSN stations, decodes Code Table 1819 (i_R) and Code Table 3590
(6RRRt_R) with exact 24-hour accumulation interval [D-1 03:00Z, D 03:00Z], archives raw
SYNOP bulletins in Neon S3, and persists TemporalClass.OBSERVATION rows to Neon PostgreSQL.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from datetime import datetime, timedelta, timezone
from typing import Any

import requests

from backend import db
from backend.contracts import QualityFlag, TemporalClass
from backend.phase8_contracts import ObservationMaturityStatus, ObservationReportingInterval
from backend.providers.ghcn_observation_adapter import INDIA_GHCN_STATIONS
from backend.weather_store import get_runtime_object_store

OGIMET_GETSYNOP_URL = "https://www.ogimet.com/cgi-bin/getsynop"

# Map WMO 5-digit block-station IDs to MonsoonVerse location_keys
WMO_ID_TO_STATION: dict[str, dict[str, Any]] = {
    str(meta["wmo_id"]): {"location_key": loc_key, **meta}
    for loc_key, meta in INDIA_GHCN_STATIONS.items()
    if meta.get("wmo_id")
}


def decode_wmo_rrr_mm(rrr: str) -> tuple[float | None, str]:
    """Decode WMO Code Table 3590 RRR precipitation amount into (mm, classification)."""
    if not rrr or len(rrr) != 3:
        return None, "INVALID_CODE_GROUP"
    if rrr == "///":
        return None, "MISSING_PRECIPITATION"
    if not rrr.isdigit():
        return None, "INVALID_CODE_GROUP"
    val = int(rrr)
    if val == 0:
        return 0.0, "VALID_ZERO_PRECIPITATION"
    if val == 990:
        return 0.0, "TRACE_PRECIPITATION"
    if 1 <= val <= 989:
        return float(val), "SYNOPTIC_24H_PERIOD_VERIFIED"
    if 991 <= val <= 999:
        return round((val - 990) * 0.1, 1), "SYNOPTIC_24H_PERIOD_VERIFIED"
    return None, "INVALID_CODE_GROUP"


def decode_wmo_r24_mm(r24: str) -> tuple[float | None, str]:
    """Decode WMO FM-12 Section 3 7R24R24R24R24 (tenths of mm) into (mm, classification)."""
    if not r24 or len(r24) != 4:
        return None, "INVALID_CODE_GROUP"
    if r24 == "////":
        return None, "MISSING_PRECIPITATION"
    if not r24.isdigit():
        return None, "INVALID_CODE_GROUP"
    val = int(r24)
    if val == 0:
        return 0.0, "VALID_ZERO_PRECIPITATION"
    if val == 9999:
        return 0.0, "TRACE_PRECIPITATION"
    return round(val * 0.1, 1), "SYNOPTIC_24H_PERIOD_VERIFIED"


def parse_wmo_synop_24h_precip(raw_text: str) -> list[dict[str, Any]]:
    """Parse 03:00 UTC (08:30 IST) WMO AAXX SYNOP lines into 24-hour precipitation observations."""
    rows: list[dict[str, Any]] = []
    now_utc = datetime.now(timezone.utc)

    for line in raw_text.splitlines():
        line = line.strip()
        if not line or "AAXX" not in line or "NIL=" in line:
            continue
        parts = line.split(",", 6)
        if len(parts) < 7:
            continue
        wmo_id, yyyy, mm, dd, hh, mn, msg = parts
        st = WMO_ID_TO_STATION.get(wmo_id.strip())
        if not st:
            continue
        if hh.strip() != "03" or mn.strip() != "00":
            # Only 03:00 UTC (08:30 IST) represents the standard IMD/WMO 24h accumulation day
            continue
        try:
            obs_end_utc = datetime(int(yyyy), int(mm), int(dd), 3, 0, tzinfo=timezone.utc)
        except ValueError:
            continue
        obs_start_utc = obs_end_utc - timedelta(hours=24)

        tokens = msg.rstrip("=").split()
        try:
            st_idx = tokens.index(wmo_id.strip())
        except ValueError:
            continue
        if st_idx + 1 >= len(tokens):
            continue
        ir_group = tokens[st_idx + 1]
        if len(ir_group) < 1 or not ir_group[0].isdigit():
            continue
        i_r = ir_group[0]

        precip_mm: float | None = None
        q_flag = QualityFlag.VALID.value
        rep_interval = ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value
        t_r_code: str | None = None
        precip_class = "SYNOPTIC_24H_PERIOD_VERIFIED"
        code_group_used: str | None = None

        post_station = tokens[st_idx + 2 :]
        sec3_tokens: list[str] = []
        if "333" in post_station:
            sec3_idx = post_station.index("333")
            sec3_tokens = post_station[sec3_idx + 1 :]
            if "555" in sec3_tokens:
                sec3_tokens = sec3_tokens[: sec3_tokens.index("555")]
        sec1_tokens = post_station[: post_station.index("333")] if "333" in post_station else post_station

        # Check WMO FM-12 Section 3 7R24R24R24R24 group first if present (explicit 24h precipitation)
        grp7_sec3 = next((t for t in sec3_tokens if len(t) == 5 and t.startswith("7") and (t[1:].isdigit() or t[1:] == "////")), None)
        coding_convention = "OBSERVATION_INTERVAL_UNVERIFIED"

        if grp7_sec3 is not None:
            code_group_used = grp7_sec3
            precip_mm, precip_class = decode_wmo_r24_mm(grp7_sec3[1:5])
            coding_convention = "STANDARD_7R24" if precip_class not in ("MISSING_PRECIPITATION", "INVALID_CODE_GROUP") else "OBSERVATION_INTERVAL_UNVERIFIED"
            if precip_class in ("MISSING_PRECIPITATION", "INVALID_CODE_GROUP"):
                q_flag = QualityFlag.MISSING.value
                rep_interval = ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
            elif precip_class == "TRACE_PRECIPITATION":
                q_flag = QualityFlag.PRELIMINARY.value
        elif i_r == "3":
            # WMO Code Table 1819: i_R = 3 -> precipitation omitted because no precipitation occurred (0.0 mm)
            precip_mm = 0.0
            precip_class = "VALID_ZERO_PRECIPITATION"
            code_group_used = f"iR={i_r}"
            coding_convention = "INDIA_REGION_II_IR3_ZERO_0300UTC"
        elif i_r in ("1", "2"):
            search_tokens = sec3_tokens if i_r == "2" else sec1_tokens
            grp6 = next((t for t in search_tokens if len(t) == 5 and t.startswith("6")), None)
            if grp6 is None:
                q_flag = QualityFlag.MISSING.value
                rep_interval = ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
                precip_class = "MISSING_PRECIPITATION"
            else:
                code_group_used = grp6
                t_r_code = grp6[4]
                if t_r_code in ("4", "/"):
                    # t_R = 4 (24h) or '/' (WMO Vol II Region II India national coding: precipitation since 03:00 UTC)
                    precip_mm, precip_class = decode_wmo_rrr_mm(grp6[1:4])
                    if precip_class in ("MISSING_PRECIPITATION", "INVALID_CODE_GROUP"):
                        q_flag = QualityFlag.MISSING.value
                        rep_interval = ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
                    else:
                        coding_convention = "STANDARD_6RRR4" if t_r_code == "4" else "INDIA_REGION_II_6RRR_SINCE_0300"
                        if precip_class == "TRACE_PRECIPITATION":
                            q_flag = QualityFlag.PRELIMINARY.value
                else:
                    # e.g. t_R = 1 (6h), 2 (12h), 3 (18h) -> not a 24h accumulation
                    q_flag = QualityFlag.MISSING.value
                    rep_interval = ObservationReportingInterval.PARTIAL_DAY_ACCUMULATION.value
                    precip_class = "UNKNOWN_OBSERVATION_INTERVAL"
        elif i_r in ("0", "4"):
            # i_R = 0 (Sec 1 & 3 both have 6RRRt_R, or not available) / i_R = 4 (omitted, not available)
            q_flag = QualityFlag.MISSING.value
            rep_interval = ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
            precip_class = "MISSING_PRECIPITATION"
        else:
            q_flag = QualityFlag.MISSING.value
            rep_interval = ObservationReportingInterval.SOURCE_INTERVAL_UNVERIFIED.value
            precip_class = "INVALID_CODE_GROUP"

        rows.append(
            {
                "provider_id": "wmo-synop-ogimet",
                "station_id": wmo_id.strip(),
                "location_key": st["location_key"],
                "lat": float(st["lat"]),
                "lon": float(st["lon"]),
                "observed_at_utc": obs_end_utc,
                "variable": "tp",
                "value": precip_mm,
                "unit": "mm",
                "original_value": precip_mm,
                "original_unit": "mm",
                "quality_flag": q_flag,
                "mflag": "",
                "qflag": "",
                "sflag": "S",
                "reporting_interval": rep_interval,
                "maturity_status": ObservationMaturityStatus.FINAL.value,
                "provider_version": "wmo-fm12-synop-v1",
                "retrieved_at_utc": now_utc,
                "temporal_class": TemporalClass.OBSERVATION.value,
                "provenance": {
                    "dataset_id": "wmo-synop-24h-india",
                    "wmo_id": wmo_id.strip(),
                    "station_name": st["name"],
                    "i_r": i_r,
                    "t_r": t_r_code,
                    "code_group_used": code_group_used,
                    "coding_convention": coding_convention,
                    "station_country": "IN",
                    "yyggiw": tokens[st_idx - 1] if st_idx >= 1 else None,
                    "precip_classification": precip_class,
                    "trace_upper_bound_mm": 0.05 if precip_class == "TRACE_PRECIPITATION" else None,
                    "interval_start_utc": obs_start_utc.isoformat(),
                    "interval_end_utc": obs_end_utc.isoformat(),
                    "station_reporting_timezone": "IST (UTC+05:30)",
                    "raw_synop": line,
                    "license_id": "WMO-Resolution-40",
                    "ogimet_terms_checked": True,
                    "redistribution_policy": "WMO Resolution 40 (Essential Data); Ogimet non-commercial GTS relay",
                },
            }
        )
    return rows


def ingest_wmo_synop_24h_precip(
    *,
    days_back: int = 7,
    wmo_ids: list[str] | None = None,
    persist: bool = True,
) -> dict[str, Any]:
    """Fetch 03:00 UTC WMO SYNOP 24h precipitation bulletins for Indian stations and persist to Neon."""
    end_dt = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    begin_dt = end_dt - timedelta(days=days_back)
    begin_str = begin_dt.strftime("%Y%m%d%H%M")
    end_str = end_dt.strftime("%Y%m%d%H%M")

    target_ids = wmo_ids or sorted(WMO_ID_TO_STATION.keys())
    all_raw: list[str] = []
    all_rows: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []

    t_deadline = time.monotonic() + 45.0
    for wid in target_ids:
        if time.monotonic() >= t_deadline:
            errors.append({"wmo_id": wid, "error": "TimeoutError: WMO SYNOP provider deadline (45s) exceeded"})
            continue
        url = f"{OGIMET_GETSYNOP_URL}?block={wid}&begin={begin_str}&end={end_str}"
        last_exc: Exception | None = None
        for attempt in range(1, 3):
            try:
                resp = requests.get(
                    url,
                    headers={"User-Agent": "MonsoonVerse-LinuxWorker/1.0"},
                    timeout=(8.0, 15.0),
                )
                resp.raise_for_status()
                txt = resp.text
                all_raw.append(txt)
                all_rows.extend(parse_wmo_synop_24h_precip(txt))
                last_exc = None
                break
            except Exception as exc:
                last_exc = exc
                if attempt < 2:
                    time.sleep(0.75)
        if last_exc is not None:
            errors.append({"wmo_id": wid, "error": f"{type(last_exc).__name__}: {last_exc}"})

    combined_bytes = "\n".join(all_raw).encode("utf-8")
    sha256 = hashlib.sha256(combined_bytes).hexdigest()
    obj_key = f"observations/wmo_synop/india_03z_{end_dt.strftime('%Y%m%dT%H%MZ')}.csv"
    store = get_runtime_object_store()
    ref = store.put_bytes(obj_key, combined_bytes, content_type="text/csv")

    persisted = 0
    if persist and all_rows and db.is_db_configured():
        with db._acquire_connection(apply_rls=False) as conn:
            raw = getattr(conn, "_conn", conn)
            with raw.cursor() as cur:
                for row in all_rows:
                    cur.execute(
                        """
                        INSERT INTO weather_observations (
                            provider_id, station_id, location_key, lat, lon, observed_at_utc,
                            variable, value, unit, original_value, original_unit,
                            quality_flag, mflag, qflag, sflag, reporting_interval, maturity_status,
                            provider_version, retrieved_at_utc, temporal_class, provenance
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, station_id, observed_at_utc, variable)
                        DO UPDATE SET
                            value = EXCLUDED.value,
                            quality_flag = EXCLUDED.quality_flag,
                            reporting_interval = EXCLUDED.reporting_interval,
                            maturity_status = EXCLUDED.maturity_status,
                            retrieved_at_utc = EXCLUDED.retrieved_at_utc,
                            provenance = EXCLUDED.provenance
                        """,
                        (
                            row["provider_id"], row["station_id"], row["location_key"],
                            row["lat"], row["lon"], row["observed_at_utc"],
                            row["variable"], row["value"], row["unit"],
                            row["original_value"], row["original_unit"],
                            row["quality_flag"], row["mflag"], row["qflag"], row["sflag"],
                            row["reporting_interval"], row["maturity_status"],
                            row["provider_version"], row["retrieved_at_utc"],
                            row["temporal_class"], json.dumps(row["provenance"]),
                        ),
                    )
                    persisted += 1
            raw.commit()

    valid_cnt = sum(1 for r in all_rows if r["quality_flag"] == QualityFlag.VALID.value and r["value"] is not None)
    return {
        "status": "COMPLETED" if all_rows else ("FAILED" if errors else "EMPTY"),
        "provider_id": "wmo-synop-ogimet",
        "reporting_interval": ObservationReportingInterval.SYNOPTIC_24H_PERIOD_VERIFIED.value,
        "stations_queried": len(target_ids),
        "rows_parsed": len(all_rows),
        "valid_24h_rows": valid_cnt,
        "rows_persisted": persisted,
        "object_uri": ref.uri,
        "sha256": sha256,
        "errors": errors,
    }
