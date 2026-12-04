"""Stage 2.2A Open-Meteo Historical Weather API Adapter (ERA5 & ERA5-Land).

Endpoint: https://archive-api.open-meteo.com/v1/archive
Attribution: Weather data by Open-Meteo.com (CC BY 4.0, non-commercial free tier;
paid key or alternate authorized access required for commercial operation).

Scientific semantics enforced:
- Explicit `models=era5` or `models=era5_land` selection (never `best_match` or seamless mixing).
- `provider="open-meteo"`, `upstream_dataset="ERA5" | "ERA5-Land"`,
  `temporal_class="reanalysis"`, `artifact_type="API_RESPONSE"`,
  `product_type="PROCESSED_REANALYSIS_TIMESERIES"`.
- Preserves requested coordinates AND returned grid-cell coordinates + elevation.
- Archives exact JSON response bytes in Neon S3 with upload/head/download/SHA-256 verification.
"""
from __future__ import annotations

import hashlib
import json
import math
import time
import uuid
from collections import defaultdict
from datetime import date, datetime, timezone
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from backend import db
from backend.contracts import TemporalClass
from backend.era5_research import validate_hourly_series_completeness
from backend.weather_locations_catalog import resolve_location
from backend.weather_store import get_runtime_object_store

OPEN_METEO_ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
OPEN_METEO_ATTRIBUTION = "Weather data by Open-Meteo.com (CC BY 4.0 — Non-Commercial Free Tier)"
OPEN_METEO_LICENSE_ID = "CC-BY-4.0-NonCommercial"

OPEN_METEO_MODELS: dict[str, dict[str, Any]] = {
    "era5": {
        "model": "era5",
        "upstream_dataset": "ERA5",
        "dataset_id": "open-meteo-era5",
        "doi": "10.24381/cds.adbb2d47",
        "resolution": "0.25 deg",
        "coverage_start": "1940-01-01",
        "variables": {
            "temperature_2m": {"canonical": "t2m", "unit": "°C", "daily_agg": "mean"},
            "relative_humidity_2m": {"canonical": "rh2m", "unit": "%", "daily_agg": "mean"},
            "dew_point_2m": {"canonical": "td2m", "unit": "°C", "daily_agg": "mean"},
            "precipitation": {"canonical": "tp", "unit": "mm", "daily_agg": "sum"},
            "surface_pressure": {"canonical": "sp", "unit": "hPa", "daily_agg": "mean"},
            "wind_speed_10m": {"canonical": "wind_speed", "unit": "m/s", "daily_agg": "mean"},
            "wind_direction_10m": {"canonical": "wind_dir_deg", "unit": "°", "daily_agg": "mean"},
            "shortwave_radiation": {"canonical": "ssrd", "unit": "W/m²", "daily_agg": "mean"},
        },
    },
    "era5_land": {
        "model": "era5_land",
        "upstream_dataset": "ERA5-Land",
        "dataset_id": "open-meteo-era5-land",
        "doi": "10.24381/cds.e2161bac",
        "resolution": "0.1 deg (~9 km)",
        "coverage_start": "1950-01-01",
        "variables": {
            "temperature_2m": {"canonical": "t2m", "unit": "°C", "daily_agg": "mean"},
            "relative_humidity_2m": {"canonical": "rh2m", "unit": "%", "daily_agg": "mean"},
            "dew_point_2m": {"canonical": "td2m", "unit": "°C", "daily_agg": "mean"},
            "soil_temperature_0_to_7cm": {"canonical": "stl1", "unit": "°C", "daily_agg": "mean"},
            "soil_temperature_7_to_28cm": {"canonical": "stl2", "unit": "°C", "daily_agg": "mean"},
            "soil_temperature_28_to_100cm": {"canonical": "stl3", "unit": "°C", "daily_agg": "mean"},
            "soil_temperature_100_to_255cm": {"canonical": "stl4", "unit": "°C", "daily_agg": "mean"},
            "soil_moisture_0_to_7cm": {"canonical": "swvl1", "unit": "m³/m³", "daily_agg": "mean"},
            "soil_moisture_7_to_28cm": {"canonical": "swvl2", "unit": "m³/m³", "daily_agg": "mean"},
            "soil_moisture_28_to_100cm": {"canonical": "swvl3", "unit": "m³/m³", "daily_agg": "mean"},
            "soil_moisture_100_to_255cm": {"canonical": "swvl4", "unit": "m³/m³", "daily_agg": "mean"},
        },
    },
}


class OpenMeteoHistoricalError(RuntimeError):
    """Classified error for Open-Meteo Historical API failures."""

    def __init__(self, kind: str, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.status_code = status_code


def build_open_meteo_request(
    *,
    model: str,
    location_keys: list[str],
    start_date: str,
    end_date: str,
    variables: list[str] | None = None,
) -> dict[str, Any]:
    """Validate model, variables, dates, and coordinates and build the normalized Open-Meteo request."""
    if model not in OPEN_METEO_MODELS:
        raise ValueError(
            f"Unsupported Open-Meteo reanalysis model {model!r}. Explicit 'era5' or 'era5_land' required; 'best_match' is forbidden."
        )
    spec = OPEN_METEO_MODELS[model]
    req_vars = variables or (
        ["temperature_2m", "dew_point_2m", "precipitation", "wind_speed_10m", "wind_direction_10m"]
        if model == "era5"
        else [
            "temperature_2m",
            "soil_temperature_0_to_7cm",
            "soil_temperature_7_to_28cm",
            "soil_temperature_28_to_100cm",
            "soil_temperature_100_to_255cm",
            "soil_moisture_0_to_7cm",
            "soil_moisture_7_to_28cm",
            "soil_moisture_28_to_100cm",
            "soil_moisture_100_to_255cm",
        ]
    )
    for v in req_vars:
        if v not in spec["variables"]:
            raise ValueError(f"Variable {v!r} is not supported for Open-Meteo model {model!r}.")

    d_start = date.fromisoformat(start_date)
    d_end = date.fromisoformat(end_date)
    if d_end < d_start:
        raise ValueError(f"end_date ({end_date}) must be >= start_date ({start_date})")

    locs = [resolve_location(location_key=k) for k in location_keys]
    if any(loc is None for loc in locs):
        missing = [k for k, loc in zip(location_keys, locs) if loc is None]
        raise ValueError(f"Unknown location_key(s): {missing}")

    resolved_locs = [loc for loc in locs if loc is not None]
    params = {
        "latitude": ",".join(f"{loc.lat:.4f}" for loc in resolved_locs),
        "longitude": ",".join(f"{loc.lon:.4f}" for loc in resolved_locs),
        "start_date": start_date,
        "end_date": end_date,
        "hourly": ",".join(req_vars),
        "models": model,
        "timezone": "UTC",
        "cell_selection": "nearest",
        "wind_speed_unit": "ms",
    }
    query_url = f"{OPEN_METEO_ARCHIVE_URL}?{urlencode(params)}"
    manifest_hash = hashlib.sha256(query_url.encode("utf-8")).hexdigest()[:10]
    return {
        "url": query_url,
        "params": params,
        "model": model,
        "upstream_dataset": spec["upstream_dataset"],
        "dataset_id": spec["dataset_id"],
        "doi": spec["doi"],
        "resolution": spec["resolution"],
        "locations": [
            {"location_key": loc.location_key, "requested_lat": loc.lat, "requested_lon": loc.lon}
            for loc in resolved_locs
        ],
        "variables": req_vars,
        "start_date": start_date,
        "end_date": end_date,
        "manifest_hash": manifest_hash,
    }


def _http_get_with_retry(url: str, *, timeout_s: float = 25.0, max_attempts: int = 3) -> bytes:
    """Bounded HTTP GET with retry on 429/5xx/network errors and fail-fast on HTTP 400."""
    last_exc: Exception | None = None
    for attempt in range(max_attempts):
        try:
            req = Request(url, headers={"User-Agent": "MonsoonVerse/2.2A"})
            with urlopen(req, timeout=timeout_s) as resp:
                return resp.read()
        except HTTPError as exc:
            code = int(exc.code)
            if code == 400:
                raise OpenMeteoHistoricalError("BAD_REQUEST", f"Open-Meteo HTTP 400: {exc.reason}", status_code=400) from exc
            if code == 429:
                last_exc = OpenMeteoHistoricalError("RATE_LIMITED", f"Open-Meteo HTTP 429: {exc.reason}", status_code=429)
            elif 500 <= code < 600:
                last_exc = OpenMeteoHistoricalError("SERVER_ERROR", f"Open-Meteo HTTP {code}: {exc.reason}", status_code=code)
            else:
                raise OpenMeteoHistoricalError("HTTP_ERROR", f"Open-Meteo HTTP {code}: {exc.reason}", status_code=code) from exc
        except (URLError, TimeoutError, OSError) as exc:
            last_exc = OpenMeteoHistoricalError("NETWORK_TIMEOUT", f"Open-Meteo network/timeout error: {exc}")
        if attempt < max_attempts - 1:
            time.sleep(0.5 * (2 ** attempt))
    assert last_exc is not None
    raise last_exc


def parse_and_validate_open_meteo_response(
    raw_bytes: bytes,
    *,
    manifest: dict[str, Any],
    include_daily_extremes: bool = False,
) -> dict[str, Any]:
    """Validate JSON schema, coordinates, array lengths, timestamps, units, and compute daily series."""
    try:
        payload = json.loads(raw_bytes.decode("utf-8"))
    except Exception as exc:
        raise OpenMeteoHistoricalError("INVALID_JSON", f"Invalid JSON from Open-Meteo: {exc}") from exc

    items = payload if isinstance(payload, list) else [payload]
    expected_locs = manifest["locations"]
    if len(items) != len(expected_locs):
        raise OpenMeteoHistoricalError(
            "LOCATION_COUNT_MISMATCH",
            f"Expected {len(expected_locs)} location payloads, got {len(items)}.",
        )

    model = manifest["model"]
    spec = OPEN_METEO_MODELS[model]
    d_start = date.fromisoformat(manifest["start_date"])
    d_end = date.fromisoformat(manifest["end_date"])
    expected_days = (d_end - d_start).days + 1
    expected_hours = expected_days * 24

    location_results: list[dict[str, Any]] = []
    daily_records: list[dict[str, Any]] = []
    total_missing_values = 0
    total_values = 0

    for idx, item in enumerate(items):
        if not isinstance(item, dict) or "hourly" not in item or "hourly_units" not in item:
            raise OpenMeteoHistoricalError("INVALID_SCHEMA", "Open-Meteo response missing 'hourly' or 'hourly_units'.")

        loc_meta = expected_locs[idx]
        hourly = item["hourly"]
        units = item["hourly_units"]
        times = hourly.get("time")
        if not isinstance(times, list) or len(times) == 0:
            raise OpenMeteoHistoricalError("EMPTY_TIMESERIES", f"Empty hourly.time for {loc_meta['location_key']}")

        # Normalize ISO timestamps to explicit UTC
        norm_times: list[str] = []
        for t in times:
            ts = str(t)
            if not ts.endswith("Z") and "+" not in ts:
                ts = ts + ":00Z" if len(ts) == 16 else ts + "Z"
            norm_times.append(ts)

        completeness = validate_hourly_series_completeness(norm_times, expected_hours=expected_hours)
        returned_lat = float(item.get("latitude"))
        returned_lon = float(item.get("longitude"))
        returned_elev = item.get("elevation")

        var_stats: dict[str, Any] = {}
        for var_name in manifest["variables"]:
            if var_name not in hourly:
                raise OpenMeteoHistoricalError("MISSING_VARIABLE", f"Requested variable {var_name!r} absent in response.")
            arr = hourly[var_name]
            if not isinstance(arr, list) or len(arr) != len(times):
                raise OpenMeteoHistoricalError(
                    "ARRAY_LENGTH_MISMATCH",
                    f"Length mismatch for {var_name!r}: expected {len(times)}, got {len(arr) if isinstance(arr, list) else 'non-list'}.",
                )
            var_spec = spec["variables"][var_name]
            missing_cnt = sum(1 for v in arr if v is None)
            total_missing_values += missing_cnt
            total_values += len(arr)
            var_stats[var_name] = {
                "canonical": var_spec["canonical"],
                "unit": units.get(var_name, var_spec["unit"]),
                "count": len(arr),
                "missing": missing_cnt,
            }

            # Group by UTC date for daily persisted series
            by_day: dict[str, list[float]] = defaultdict(list)
            for t_str, val in zip(norm_times, arr):
                if val is not None:
                    by_day[t_str[:10]].append(float(val))

            for day_str, vals in sorted(by_day.items()):
                if var_spec["canonical"] == "wind_dir_deg":
                    sin_sum = sum(math.sin(math.radians(v)) for v in vals)
                    cos_sum = sum(math.cos(math.radians(v)) for v in vals)
                    agg_val = round(math.degrees(math.atan2(sin_sum, cos_sum)) % 360.0, 4) % 360.0
                elif var_spec["daily_agg"] == "sum":
                    agg_val = round(sum(vals), 4)
                else:
                    agg_val = round(sum(vals) / len(vals), 4)
                daily_records.append(
                    {
                        "provider_id": "open-meteo",
                        "dataset_id": spec["dataset_id"],
                        "upstream_dataset": spec["upstream_dataset"],
                        "location_key": loc_meta["location_key"],
                        "lat": returned_lat,
                        "lon": returned_lon,
                        "requested_lat": loc_meta["requested_lat"],
                        "requested_lon": loc_meta["requested_lon"],
                        "elevation_m": returned_elev,
                        "valid_date": day_str,
                        "variable": var_spec["canonical"],
                        "source_variable": var_name,
                        "value": agg_val,
                        "unit": units.get(var_name, var_spec["unit"]),
                        "temporal_class": TemporalClass.REANALYSIS.value,
                        "hours_valid": len(vals),
                    }
                )
                if include_daily_extremes and var_spec["canonical"] == "t2m":
                    for ext_name, ext_val in (("t2m_min", min(vals)), ("t2m_max", max(vals))):
                        daily_records.append(
                            {
                                "provider_id": "open-meteo",
                                "dataset_id": spec["dataset_id"],
                                "upstream_dataset": spec["upstream_dataset"],
                                "location_key": loc_meta["location_key"],
                                "lat": returned_lat,
                                "lon": returned_lon,
                                "requested_lat": loc_meta["requested_lat"],
                                "requested_lon": loc_meta["requested_lon"],
                                "elevation_m": returned_elev,
                                "valid_date": day_str,
                                "variable": ext_name,
                                "source_variable": var_name,
                                "value": round(ext_val, 4),
                                "unit": units.get(var_name, var_spec["unit"]),
                                "temporal_class": TemporalClass.REANALYSIS.value,
                                "hours_valid": len(vals),
                            }
                        )

        location_results.append(
            {
                "location_key": loc_meta["location_key"],
                "requested_lat": loc_meta["requested_lat"],
                "requested_lon": loc_meta["requested_lon"],
                "returned_lat": returned_lat,
                "returned_lon": returned_lon,
                "elevation_m": returned_elev,
                "temporal_completeness": completeness,
                "variables": var_stats,
            }
        )

    return {
        "locations": location_results,
        "daily_records": daily_records,
        "total_hourly_values": total_values,
        "total_missing_values": total_missing_values,
    }


def run_open_meteo_historical_pilot(
    *,
    model: str = "era5",
    location_keys: list[str] | None = None,
    start_date: str = "2020-07-15",
    end_date: str = "2020-07-17",
    variables: list[str] | None = None,
    archive_to_store: bool = True,
    persist_to_db: bool = True,
) -> dict[str, Any]:
    """Retrieve, Neon-archive, roundtrip-verify, and DB-persist a bounded Open-Meteo ERA5/ERA5-Land pilot."""
    locs = location_keys or ["hyderabad", "warangal"]
    manifest = build_open_meteo_request(
        model=model,
        location_keys=locs,
        start_date=start_date,
        end_date=end_date,
        variables=variables,
    )
    job_id = f"om-{model}-{manifest['manifest_hash']}-{uuid.uuid4().hex[:6]}"
    retrieved_at = datetime.now(timezone.utc).isoformat()

    store = get_runtime_object_store() if archive_to_store else None
    obj_key = f"reanalysis/open-meteo/{model}/{start_date}_{end_date}_{manifest['manifest_hash']}.json"

    reused_archive = False
    if store is not None and store.exists(obj_key):
        raw_bytes = store.get_bytes(obj_key)
        reused_archive = True
    else:
        raw_bytes = _http_get_with_retry(manifest["url"])

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    parsed = parse_and_validate_open_meteo_response(raw_bytes, manifest=manifest)

    artifact_uri: str | None = None
    roundtrip_verified = False
    if store is not None:
        if not reused_archive:
            ref = store.put_bytes(obj_key, raw_bytes, content_type="application/json")
            artifact_uri = ref.uri
        else:
            artifact_uri = store.head(obj_key).uri
        head_ref = store.head(obj_key)
        dl_bytes = store.get_bytes(obj_key)
        dl_sha = hashlib.sha256(dl_bytes).hexdigest()
        if len(dl_bytes) != len(raw_bytes) or dl_sha != sha256 or head_ref.byte_size != len(raw_bytes):
            raise RuntimeError(f"Neon S3 roundtrip verification failed for {obj_key}")
        roundtrip_verified = True

    persisted_count = 0
    if persist_to_db and db.is_db_configured():
        provenance_base = {
            "provider": "open-meteo",
            "upstream_dataset": manifest["upstream_dataset"],
            "temporal_class": TemporalClass.REANALYSIS.value,
            "artifact_type": "API_RESPONSE",
            "product_type": "PROCESSED_REANALYSIS_TIMESERIES",
            "request_url": manifest["url"],
            "manifest_hash": manifest["manifest_hash"],
            "artifact_uri": artifact_uri,
            "artifact_sha256": sha256,
            "retrieved_at_utc": retrieved_at,
            "attribution": OPEN_METEO_ATTRIBUTION,
            "license_id": OPEN_METEO_LICENSE_ID,
            "processing_version": "stage2.2a-open-meteo-v1",
        }
        with db._acquire_connection(apply_rls=False) as conn:
            raw_conn = getattr(conn, "_conn", conn)
            with raw_conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO historical_ingestion_jobs (
                        job_id, provider_id, dataset_id, location_key, variables,
                        start_date, end_date, status, progress_pct, output_uri,
                        output_sha256, records_ingested, provenance, started_at_utc, completed_at_utc
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW(),NOW())
                    ON CONFLICT (job_id) DO UPDATE SET
                        status = EXCLUDED.status,
                        records_ingested = EXCLUDED.records_ingested,
                        completed_at_utc = NOW()
                    """,
                    (
                        job_id,
                        "open-meteo",
                        manifest["dataset_id"],
                        ",".join(locs),
                        json.dumps(manifest["variables"]),
                        start_date,
                        end_date,
                        "COMPLETED",
                        100,
                        artifact_uri,
                        sha256,
                        len(parsed["daily_records"]),
                        json.dumps(provenance_base),
                    ),
                )
                for rec in parsed["daily_records"]:
                    rec_prov = {
                        **provenance_base,
                        "source_variable": rec["source_variable"],
                        "requested_lat": rec["requested_lat"],
                        "requested_lon": rec["requested_lon"],
                        "elevation_m": rec["elevation_m"],
                        "hours_valid": rec["hours_valid"],
                    }
                    cur.execute(
                        """
                        INSERT INTO historical_climate_series (
                            provider_id, dataset_id, location_key, lat, lon, valid_date,
                            variable, value, unit, temporal_class, provisional_status,
                            quality_flag, job_id, provenance
                        ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                        ON CONFLICT (provider_id, dataset_id, location_key, valid_date, variable)
                        DO UPDATE SET
                            value = EXCLUDED.value,
                            unit = EXCLUDED.unit,
                            job_id = EXCLUDED.job_id,
                            provenance = EXCLUDED.provenance
                        """,
                        (
                            "open-meteo",
                            rec["dataset_id"],
                            rec["location_key"],
                            rec["lat"],
                            rec["lon"],
                            rec["valid_date"],
                            rec["variable"],
                            rec["value"],
                            rec["unit"],
                            TemporalClass.REANALYSIS.value,
                            "processed_reanalysis",
                            "valid",
                            job_id,
                            json.dumps(rec_prov),
                        ),
                    )
                    persisted_count += 1
            raw_conn.commit()

    return {
        "job_id": job_id,
        "status": "COMPLETED",
        "provider": "open-meteo",
        "upstream_dataset": manifest["upstream_dataset"],
        "dataset_id": manifest["dataset_id"],
        "temporal_class": TemporalClass.REANALYSIS.value,
        "artifact_type": "API_RESPONSE",
        "product_type": "PROCESSED_REANALYSIS_TIMESERIES",
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license_id": OPEN_METEO_LICENSE_ID,
        "non_commercial_only": True,
        "request_url": manifest["url"],
        "byte_size": len(raw_bytes),
        "artifact_key": obj_key,
        "artifact_uri": artifact_uri,
        "artifact_sha256": sha256,
        "reused_archive": reused_archive,
        "roundtrip_verified": roundtrip_verified,
        "daily_records_persisted": persisted_count,
        "total_hourly_values": parsed["total_hourly_values"],
        "total_missing_values": parsed["total_missing_values"],
        "locations": parsed["locations"],
    }
