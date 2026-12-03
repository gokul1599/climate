"""Phase 4 Agricultural Meteorology, Crop Calendar, Risk & FAO-56 Irrigation Service.

Implements:
- ICAR-CRIDA reference crop catalogue (Kharif, Rabi, Zaid)
- Honest crop stage determination (CROP_STAGE_UNKNOWN when sowing_date missing)
- FAO-56 Penman-Monteith ET0 & Hargreaves-Samani fallback with missing-input disclosure
- Crop evapotranspiration (ETc = Kc * ET0) & USDA SCS effective rainfall
- Crop-specific weather risk screening from live NOAA GFS point forecasts
- Private Farmer Farm Profile CRUD protected by PostgreSQL RLS (`app.current_user_id`)
"""
from __future__ import annotations

import math
import uuid
from datetime import date, datetime, timezone
from typing import Any

from backend import db
from backend.monsoon_contracts import ScientificClassification
from backend.monsoon_service import get_monsoon_service
from backend.phase4_contracts import CropCalendarEntry, FarmProfileCreate
from backend.providers.imd_agromet_adapter import IMDAgrometAdapter

CROP_CATALOGUE: list[CropCalendarEntry] = [
    CropCalendarEntry(
        crop_id="rice_kharif",
        crop_name="Rice (Paddy — Kharif)",
        season="Kharif",
        region_context="Indo-Gangetic Plains, Eastern & Coastal India (ICAR-CRIDA)",
        sowing_window="Jun 15 – Jul 31",
        harvest_window="Oct 15 – Nov 30",
        typical_duration_days=130,
        kc_ini=1.05,
        kc_mid=1.20,
        kc_end=0.90,
        root_depth_max_m=0.60,
        source_reference="FAO-56 Table 12 & ICAR-CRIDA Kharif Crop Calendar",
        stages=[
            {"name": "Initial / Transplanting", "start_day": 0, "end_day": 30, "kc": 1.05, "heat_thresh_c": 38.0},
            {"name": "Vegetative / Tillering", "start_day": 31, "end_day": 65, "kc": 1.12, "heat_thresh_c": 38.0},
            {"name": "Flowering / Panicle Initiation", "start_day": 66, "end_day": 100, "kc": 1.20, "heat_thresh_c": 35.0},
            {"name": "Ripening / Maturity", "start_day": 101, "end_day": 130, "kc": 0.90, "heat_thresh_c": 38.0},
        ],
    ),
    CropCalendarEntry(
        crop_id="wheat_rabi",
        crop_name="Wheat (Rabi)",
        season="Rabi",
        region_context="North & Central India Plains (ICAR-CRIDA)",
        sowing_window="Nov 01 – Dec 15",
        harvest_window="Mar 20 – Apr 25",
        typical_duration_days=125,
        kc_ini=0.30,
        kc_mid=1.15,
        kc_end=0.40,
        root_depth_max_m=1.20,
        source_reference="FAO-56 Table 12 & ICAR-CRIDA Rabi Crop Calendar",
        stages=[
            {"name": "Crown Root Initiation / Emergence", "start_day": 0, "end_day": 25, "kc": 0.30, "heat_thresh_c": 32.0},
            {"name": "Tillering & Jointing", "start_day": 26, "end_day": 65, "kc": 0.85, "heat_thresh_c": 32.0},
            {"name": "Heading & Grain Filling", "start_day": 66, "end_day": 105, "kc": 1.15, "heat_thresh_c": 30.0},
            {"name": "Maturity / Harvest", "start_day": 106, "end_day": 125, "kc": 0.40, "heat_thresh_c": 35.0},
        ],
    ),
    CropCalendarEntry(
        crop_id="soybean_kharif",
        crop_name="Soybean (Kharif)",
        season="Kharif",
        region_context="Madhya Pradesh, Maharashtra, Rajasthan (ICAR-CRIDA)",
        sowing_window="Jun 20 – Jul 15",
        harvest_window="Oct 01 – Oct 25",
        typical_duration_days=105,
        kc_ini=0.40,
        kc_mid=1.15,
        kc_end=0.50,
        root_depth_max_m=0.90,
        source_reference="FAO-56 Table 12 & ICAR-CRIDA Contingency Plans",
        stages=[
            {"name": "Emergence / Vegetative", "start_day": 0, "end_day": 30, "kc": 0.40, "heat_thresh_c": 36.0},
            {"name": "Flowering & Pod Initiation", "start_day": 31, "end_day": 70, "kc": 1.15, "heat_thresh_c": 35.0},
            {"name": "Seed Fill & Maturity", "start_day": 71, "end_day": 105, "kc": 0.50, "heat_thresh_c": 37.0},
        ],
    ),
    CropCalendarEntry(
        crop_id="cotton_kharif",
        crop_name="Cotton (Kharif)",
        season="Kharif",
        region_context="Gujarat, Maharashtra, Telangana, Punjab (ICAR-CRIDA)",
        sowing_window="May 15 – Jul 15",
        harvest_window="Nov 01 – Jan 15",
        typical_duration_days=165,
        kc_ini=0.35,
        kc_mid=1.18,
        kc_end=0.60,
        root_depth_max_m=1.40,
        source_reference="FAO-56 Table 12 & ICAR-CRIDA",
        stages=[
            {"name": "Seedling / Vegetative", "start_day": 0, "end_day": 45, "kc": 0.35, "heat_thresh_c": 40.0},
            {"name": "Square & Flowering", "start_day": 46, "end_day": 105, "kc": 1.18, "heat_thresh_c": 38.0},
            {"name": "Boll Development & Opening", "start_day": 106, "end_day": 165, "kc": 0.60, "heat_thresh_c": 40.0},
        ],
    ),
]


def determine_crop_stage(crop_id: str, sowing_date_str: str | None, reference_date: date | None = None) -> dict[str, Any]:
    """Determine crop growth stage ONLY when farmer sowing_date is provided."""
    crop = next((c for c in CROP_CATALOGUE if c.crop_id == crop_id), None)
    if crop is None:
        return {"status": "CROP_STAGE_UNKNOWN", "stage_name": "CROP_STAGE_UNKNOWN", "kc": None, "days_after_sowing": None, "reason": "Unknown crop_id"}
    if not sowing_date_str:
        return {
            "status": "CROP_STAGE_UNKNOWN",
            "stage_name": "CROP_STAGE_UNKNOWN",
            "kc": None,
            "days_after_sowing": None,
            "reason": "Sowing date not provided; district calendar cannot substitute for farmer-specific sowing date.",
        }
    sow_dt = date.fromisoformat(sowing_date_str)
    ref = reference_date or datetime.now(timezone.utc).date()
    das = (ref - sow_dt).days
    if das < 0:
        return {"status": "PRE_SOWING", "stage_name": "Pre-Sowing", "kc": None, "days_after_sowing": das, "reason": "Sowing date is in the future."}
    for st in crop.stages:
        if st["start_day"] <= das <= st["end_day"]:
            return {"status": "ESTIMATED_FROM_SOWING_DATE", "stage_name": st["name"], "kc": st["kc"], "days_after_sowing": das, "heat_thresh_c": st["heat_thresh_c"], "reason": None}
    return {"status": "POST_HARVEST_WINDOW", "stage_name": "Post-Maturity / Harvested", "kc": crop.kc_end, "days_after_sowing": das, "reason": f"Days after sowing ({das}) exceeds typical {crop.typical_duration_days}d duration."}


def compute_et0_penman_monteith(
    *,
    tmean_c: float,
    tmax_c: float,
    tmin_c: float,
    rh_mean_pct: float,
    u2_ms: float,
    rn_mj_m2_day: float,
    pressure_kpa: float = 101.3,
) -> float:
    """FAO-56 Penman-Monteith daily reference evapotranspiration ET0 (mm/day)."""
    es_max = 0.6108 * math.exp((17.27 * tmax_c) / (tmax_c + 237.3))
    es_min = 0.6108 * math.exp((17.27 * tmin_c) / (tmin_c + 237.3))
    es = 0.5 * (es_max + es_min)
    ea = (max(0.0, min(100.0, rh_mean_pct)) / 100.0) * es
    delta = (4098.0 * (0.6108 * math.exp((17.27 * tmean_c) / (tmean_c + 237.3)))) / ((tmean_c + 237.3) ** 2)
    gamma = 0.000665 * pressure_kpa
    u2 = max(0.1, float(u2_ms))
    num = 0.408 * delta * rn_mj_m2_day + gamma * (900.0 / (tmean_c + 273.0)) * u2 * max(0.0, es - ea)
    den = delta + gamma * (1.0 + 0.34 * u2)
    return round(max(0.0, num / den), 3)


def compute_et0_hargreaves(
    *,
    tmean_c: float,
    tmax_c: float,
    tmin_c: float,
    ra_mj_m2_day: float = 25.0,
) -> float:
    """FAO-56 Hargreaves-Samani ET0 (mm/day) fallback when radiation/wind are unavailable."""
    d_t = max(0.0, float(tmax_c) - float(tmin_c))
    et0 = 0.0023 * (float(tmean_c) + 17.8) * math.sqrt(d_t) * (0.408 * float(ra_mj_m2_day))
    return round(max(0.0, et0), 3)


def compute_effective_rainfall_usda_scs(precip_mm: float) -> float:
    """USDA SCS effective rainfall approximation (mm) for non-negative daily/period rainfall."""
    p = max(0.0, float(precip_mm))
    if p <= 250.0:
        return round((p * (125.0 - 0.2 * p)) / 125.0, 2)
    return round(125.0 + 0.1 * p, 2)


def compute_irrigation_water_balance(
    *,
    et0_mm_day: float | None,
    kc: float | None,
    forecast_rain_mm: float | None,
    horizon_days: int = 5,
    soil_available_water_mm: float | None = None,
) -> dict[str, Any]:
    """Compute explainable FAO-56 crop water balance; never prescribes exact volume without soil hydraulics."""
    missing: list[str] = []
    if et0_mm_day is None:
        missing.append("et0_mm_day")
    if kc is None:
        missing.append("crop_stage_kc (provide sowing_date)")
    if soil_available_water_mm is None:
        missing.append("root_zone_soil_available_water_mm (field_capacity, wilting_point, SMAP/ERA5-Land)")

    if et0_mm_day is None or kc is None:
        return {
            "status": "INSUFFICIENT_DATA",
            "etc_mm_day": None,
            "etc_horizon_mm": None,
            "effective_rainfall_mm": compute_effective_rainfall_usda_scs(forecast_rain_mm) if forecast_rain_mm is not None else None,
            "climatic_water_deficit_mm": None,
            "exact_irrigation_prescription_mm": None,
            "missing_inputs": missing,
            "advisory_note": "Cannot compute stage-specific ETc without ET0 and verified crop growth-stage Kc.",
        }

    etc_day = round(float(et0_mm_day) * float(kc), 2)
    etc_total = round(etc_day * max(1, int(horizon_days)), 2)
    peff = compute_effective_rainfall_usda_scs(forecast_rain_mm or 0.0)
    deficit = round(max(0.0, etc_total - peff), 2)

    return {
        "status": "INFORMATIONAL_ESTIMATE_ONLY" if soil_available_water_mm is None else "WATER_BALANCE_COMPUTED",
        "et0_mm_day": round(float(et0_mm_day), 2),
        "kc": round(float(kc), 2),
        "etc_mm_day": etc_day,
        "etc_horizon_mm": etc_total,
        "effective_rainfall_mm": peff,
        "climatic_water_deficit_mm": deficit,
        "exact_irrigation_prescription_mm": None if soil_available_water_mm is None else max(0.0, round(deficit - soil_available_water_mm, 2)),
        "missing_inputs": missing,
        "advisory_note": (
            "Informational atmospheric water balance only (ETc - P_eff). Exact irrigation volume is NOT prescribed "
            "because local soil hydraulic parameters & root-zone soil moisture are missing."
            if soil_available_water_mm is None
            else "Advisory water-balance estimate; verify local soil moisture and canal/borewell schedule before irrigating."
        ),
    }


class AgricultureService:
    """Orchestrates Phase 4 Agricultural Intelligence & Irrigation Decision Support."""

    def __init__(self) -> None:
        self._agromet = IMDAgrometAdapter()
        self._mem_profiles: dict[str, dict[str, Any]] = {}

    def get_overview(
        self,
        *,
        location_key: str = "mumbai",
        crop_id: str = "wheat_rabi",
        sowing_date: str | None = None,
    ) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        monsoon = get_monsoon_service()
        summary = monsoon._compute_location_rain_summary(location_key)
        stage_info = determine_crop_stage(crop_id, sowing_date)

        # Compute ET0 (Hargreaves-Samani fallback using live GFS Tmax/Tmin when available)
        et0_val: float | None = None
        et0_method = "UNAVAILABLE"
        if summary["has_data"] and summary["tmax_c"] is not None and summary["tmin_c"] is not None:
            tmean = 0.5 * (float(summary["tmax_c"]) + float(summary["tmin_c"]))
            et0_val = compute_et0_hargreaves(
                tmean_c=tmean,
                tmax_c=float(summary["tmax_c"]),
                tmin_c=float(summary["tmin_c"]),
                ra_mj_m2_day=24.0,
            )
            et0_method = "FAO-56 Hargreaves-Samani (Rn & u2 radiation sensors unavailable; uses GFS Tmax/Tmin)"

        water_balance = compute_irrigation_water_balance(
            et0_mm_day=et0_val,
            kc=stage_info.get("kc"),
            forecast_rain_mm=summary.get("total_horizon_mm"),
            horizon_days=5,
            soil_available_water_mm=None,
        )

        # Crop-weather exposure screening
        crop = next((c for c in CROP_CATALOGUE if c.crop_id == crop_id), CROP_CATALOGUE[0])
        risks: list[dict[str, Any]] = []
        if summary["has_data"]:
            heat_thresh = float(stage_info.get("heat_thresh_c") or 35.0)
            if summary["tmax_c"] is not None and float(summary["tmax_c"]) >= heat_thresh:
                risks.append(
                    {
                        "risk_type": "HEAT_STRESS",
                        "severity": "MODERATE",
                        "classification": ScientificClassification.EXPERIMENTAL_RISK.value,
                        "detail": f"Forecast Tmax {summary['tmax_c']}°C >= stage threshold {heat_thresh}°C.",
                    }
                )
            if summary["max_24h_mm"] is not None and float(summary["max_24h_mm"]) >= 64.5:
                risks.append(
                    {
                        "risk_type": "EXCESS_RAINFALL_WATERLOGGING",
                        "severity": "HIGH",
                        "classification": ScientificClassification.EXPERIMENTAL_RISK.value,
                        "detail": f"Forecast 24h peak rain {summary['max_24h_mm']} mm >= 64.5 mm.",
                    }
                )

        return {
            "generated_at_utc": now_utc.isoformat(),
            "location_key": location_key,
            "crop_catalogue": [c.model_dump(mode="json") for c in CROP_CATALOGUE],
            "selected_crop": crop.model_dump(mode="json"),
            "crop_stage": stage_info,
            "agromet_advisories": {
                "imd_configured": self._agromet.has_credentials(),
                "official_advisories": [],
                "status_message": (
                    "IMD Agromet Advisory API credentials not configured; zero official IMD advisories fabricated."
                ),
            },
            "weather_context": {
                "data_evidence_class": "LIVE_POINT_FORECAST" if summary["has_data"] else "INSUFFICIENT_DATA",
                "forecast_rain_5d_mm": summary.get("total_horizon_mm"),
                "forecast_tmax_c": summary.get("tmax_c"),
                "forecast_tmin_c": summary.get("tmin_c"),
            },
            "crop_risks": risks,
            "irrigation": {
                "et0_method": et0_method,
                **water_balance,
            },
        }

    def create_farm_profile(self, owner_user_id: str, payload: FarmProfileCreate) -> dict[str, Any]:
        pid = f"farm-{uuid.uuid4().hex[:12]}"
        rec = {
            "profile_id": pid,
            "owner_user_id": owner_user_id,
            **payload.model_dump(),
            "created_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        if db.is_db_configured():
            try:
                with db._acquire_connection(apply_rls=True, user_id=owner_user_id) as conn:
                    raw = getattr(conn, "_conn", conn)
                    with raw.cursor() as cur:
                        cur.execute(
                            """
                            INSERT INTO farmer_farm_profiles (
                                profile_id, owner_user_id, farm_alias, state, district, block,
                                crop_id, variety, sowing_date, cultivation_method, irrigation_type,
                                area_hectares, consent_given
                            ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                            """,
                            (
                                pid,
                                owner_user_id,
                                payload.farm_alias,
                                payload.state,
                                payload.district,
                                payload.block,
                                payload.crop_id,
                                payload.variety,
                                payload.sowing_date,
                                payload.cultivation_method,
                                payload.irrigation_type,
                                payload.area_hectares,
                                payload.consent_given,
                            ),
                        )
                    raw.commit()
            except Exception:
                self._mem_profiles[pid] = rec
        else:
            self._mem_profiles[pid] = rec
        return rec

    def list_farm_profiles(self, owner_user_id: str) -> list[dict[str, Any]]:
        if db.is_db_configured():
            try:
                with db._acquire_connection(apply_rls=True, user_id=owner_user_id) as conn:
                    raw = getattr(conn, "_conn", conn)
                    with raw.cursor() as cur:
                        cur.execute(
                            """
                            SELECT profile_id, farm_alias, state, district, block, crop_id, variety,
                                   sowing_date::text, cultivation_method, irrigation_type, area_hectares, created_at_utc
                            FROM farmer_farm_profiles
                            ORDER BY created_at_utc DESC
                            """
                        )
                        cols = [d[0] for d in cur.description]
                        return [dict(zip(cols, row)) for row in cur.fetchall()]
            except Exception:
                pass
        return [p for p in self._mem_profiles.values() if p.get("owner_user_id") == owner_user_id]

    def delete_farm_profile(self, owner_user_id: str, profile_id: str) -> bool:
        if db.is_db_configured():
            try:
                with db._acquire_connection(apply_rls=True, user_id=owner_user_id) as conn:
                    raw = getattr(conn, "_conn", conn)
                    with raw.cursor() as cur:
                        cur.execute("DELETE FROM farmer_farm_profiles WHERE profile_id = %s", (profile_id,))
                        deleted = cur.rowcount > 0
                    raw.commit()
                    return deleted
            except Exception:
                pass
        rec = self._mem_profiles.get(profile_id)
        if rec and rec.get("owner_user_id") == owner_user_id:
            del self._mem_profiles[profile_id]
            return True
        return False


_agri_service: AgricultureService | None = None


def get_agriculture_service() -> AgricultureService:
    global _agri_service
    if _agri_service is None:
        _agri_service = AgricultureService()
    return _agri_service
