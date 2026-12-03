"""CPCB National AQI & OpenAQ v3 Air Quality Adapters + Official Indian CPCB AQI Calculator.

Implements the official CPCB Indian National AQI:
- 8 criteria pollutants (PM2.5, PM10, NO2, SO2, NH3, Pb: 24h; CO, O3: 8h)
- Piecewise linear sub-index: I_i = ((I_hi - I_lo) / (B_hi - B_lo)) * (C_i - B_lo) + I_lo
- Final AQI = max(I_1 ... I_n)
- Completeness rules: >= 3 valid pollutants AND at least one of PM2.5 or PM10;
  24h averages require >= 16 valid hours. Never substitutes US AQI.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.phase5_contracts import AirQualityMeasurementRecord

# Official CPCB Indian National AQI breakpoints: (B_lo, B_hi, I_lo, I_hi, category)
CPCB_BREAKPOINTS: dict[str, list[tuple[float, float, int, int, str]]] = {
    "pm25": [
        (0.0, 30.0, 0, 50, "Good"),
        (30.0, 60.0, 51, 100, "Satisfactory"),
        (60.0, 90.0, 101, 200, "Moderately Polluted"),
        (90.0, 120.0, 201, 300, "Poor"),
        (120.0, 250.0, 301, 400, "Very Poor"),
        (250.0, 500.0, 401, 500, "Severe"),
    ],
    "pm10": [
        (0.0, 50.0, 0, 50, "Good"),
        (50.0, 100.0, 51, 100, "Satisfactory"),
        (100.0, 250.0, 101, 200, "Moderately Polluted"),
        (250.0, 350.0, 201, 300, "Poor"),
        (350.0, 430.0, 301, 400, "Very Poor"),
        (430.0, 1000.0, 401, 500, "Severe"),
    ],
    "no2": [
        (0.0, 40.0, 0, 50, "Good"),
        (40.0, 80.0, 51, 100, "Satisfactory"),
        (80.0, 180.0, 101, 200, "Moderately Polluted"),
        (180.0, 280.0, 201, 300, "Poor"),
        (280.0, 400.0, 301, 400, "Very Poor"),
        (400.0, 1000.0, 401, 500, "Severe"),
    ],
    "so2": [
        (0.0, 40.0, 0, 50, "Good"),
        (40.0, 80.0, 51, 100, "Satisfactory"),
        (80.0, 380.0, 101, 200, "Moderately Polluted"),
        (380.0, 800.0, 201, 300, "Poor"),
        (800.0, 1600.0, 301, 400, "Very Poor"),
        (1600.0, 3200.0, 401, 500, "Severe"),
    ],
    "co": [
        (0.0, 1.0, 0, 50, "Good"),
        (1.0, 2.0, 51, 100, "Satisfactory"),
        (2.0, 10.0, 101, 200, "Moderately Polluted"),
        (10.0, 17.0, 201, 300, "Poor"),
        (17.0, 34.0, 301, 400, "Very Poor"),
        (34.0, 100.0, 401, 500, "Severe"),
    ],
    "o3": [
        (0.0, 50.0, 0, 50, "Good"),
        (50.0, 100.0, 51, 100, "Satisfactory"),
        (100.0, 168.0, 101, 200, "Moderately Polluted"),
        (168.0, 208.0, 201, 300, "Poor"),
        (208.0, 748.0, 301, 400, "Very Poor"),
        (748.0, 1500.0, 401, 500, "Severe"),
    ],
    "nh3": [
        (0.0, 200.0, 0, 50, "Good"),
        (200.0, 400.0, 51, 100, "Satisfactory"),
        (400.0, 800.0, 101, 200, "Moderately Polluted"),
        (800.0, 1200.0, 201, 300, "Poor"),
        (1200.0, 1800.0, 301, 400, "Very Poor"),
        (1800.0, 3600.0, 401, 500, "Severe"),
    ],
}


def compute_cpcb_subindex(pollutant: str, concentration: float) -> int | None:
    p = pollutant.lower()
    table = CPCB_BREAKPOINTS.get(p)
    if table is None or concentration < 0.0:
        return None
    for b_lo, b_hi, i_lo, i_hi, _ in table:
        if b_lo <= concentration <= b_hi:
            val = ((i_hi - i_lo) / (b_hi - b_lo)) * (concentration - b_lo) + i_lo
            return int(round(val))
    return 500


def compute_cpcb_aqi(
    pollutant_averages: dict[str, float],
    *,
    valid_hours_by_pollutant: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Compute official Indian CPCB National AQI with >=3 pollutants & PM2.5/PM10 completeness."""
    valid_subindices: dict[str, int] = {}
    rejected: dict[str, str] = {}
    for pol, conc in pollutant_averages.items():
        p = pol.lower()
        if p not in CPCB_BREAKPOINTS:
            continue
        if valid_hours_by_pollutant and p in valid_hours_by_pollutant:
            req_h = 6 if p in ("co", "o3") else 16
            if valid_hours_by_pollutant[p] < req_h:
                rejected[p] = f"Insufficient hourly completeness ({valid_hours_by_pollutant[p]}/{req_h}h)"
                continue
        if conc is None or conc < 0.0:
            rejected[p] = "Invalid negative or missing concentration"
            continue
        sub = compute_cpcb_subindex(p, float(conc))
        if sub is not None:
            valid_subindices[p] = sub

    has_pm = ("pm25" in valid_subindices) or ("pm10" in valid_subindices)
    if len(valid_subindices) < 3 or not has_pm:
        return {
            "status": "INSUFFICIENT_DATA",
            "aqi": None,
            "category": None,
            "prominent_pollutant": None,
            "method": "MONSOONVERSE_CALCULATED_CPCB_METHOD",
            "sub_indices": valid_subindices,
            "rejected": rejected,
            "reason": "CPCB AQI requires >= 3 valid pollutants including at least one of PM2.5 or PM10.",
        }

    prominent = max(valid_subindices, key=lambda k: valid_subindices[k])
    aqi_val = valid_subindices[prominent]
    cat = (
        "Good" if aqi_val <= 50 else
        "Satisfactory" if aqi_val <= 100 else
        "Moderately Polluted" if aqi_val <= 200 else
        "Poor" if aqi_val <= 300 else
        "Very Poor" if aqi_val <= 400 else
        "Severe"
    )
    return {
        "status": "CALCULATED",
        "aqi": aqi_val,
        "category": cat,
        "prominent_pollutant": prominent,
        "method": "MONSOONVERSE_CALCULATED_CPCB_METHOD",
        "sub_indices": valid_subindices,
        "rejected": rejected,
        "reason": None,
    }


class CPCBAndOpenAQAdapter:
    def has_cpcb_credentials(self) -> bool:
        return bool(os.getenv("DATA_GOV_IN_API_KEY", "").strip())

    def has_openaq_credentials(self) -> bool:
        return bool(os.getenv("OPENAQ_API_KEY", "").strip())

    def parse_measurements(self, rows: list[dict[str, Any]], *, provider_id: str) -> list[AirQualityMeasurementRecord]:
        now_utc = datetime.now(timezone.utc)
        out: list[AirQualityMeasurementRecord] = []
        for r in rows:
            obs_dt = datetime.fromisoformat(str(r["observed_at_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            val = float(r["value"]) if r.get("value") is not None else None
            # Flag extreme physical sensor spikes without silently deleting raw reading
            outlier = bool(val is not None and (val < 0.0 or val > 2000.0))
            out.append(
                AirQualityMeasurementRecord(
                    provider_id=provider_id,
                    station_id=str(r["station_id"]),
                    station_name=str(r["station_name"]),
                    city=str(r["city"]),
                    state=str(r["state"]),
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    observed_at_utc=obs_dt,
                    averaging_interval_hours=int(r.get("averaging_interval_hours", 24)),
                    pollutant=str(r["pollutant"]).lower(),
                    value=val if (val is not None and val >= 0.0) else None,
                    unit=str(r.get("unit") or "ug/m3"),
                    quality_flag=QualityFlag.PRELIMINARY if outlier else QualityFlag.VALID,
                    is_outlier_flagged=outlier,
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id=provider_id,
                        dataset_id=f"{provider_id}-aq",
                        variable=str(r["pollutant"]).lower(),
                        units="ug/m3",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="station",
                        temporal_resolution=f"{int(r.get('averaging_interval_hours', 24))}h",
                        temporal_class=TemporalClass.OBSERVATION,
                        reference_time_utc=obs_dt,
                        valid_from_utc=obs_dt,
                        ingested_at_utc=now_utc,
                        processing_version="phase5-aq-1.0",
                        quality_flags=[QualityFlag.PRELIMINARY if outlier else QualityFlag.VALID],
                        license_id="NDSAP-India" if provider_id == "cpcb-india" else "OpenAQ-Heterogeneous",
                        attribution=provider_id,
                    ),
                )
            )
        return out
