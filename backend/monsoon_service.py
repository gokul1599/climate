"""Phase 3 Monsoon Intelligence & Extreme Event Intelligence Service.

Connects Phase 2 ingested forecast/observation stores to Phase 3 scientific engines
while strictly enforcing ScientificClassification, provenance, and non-fabrication gates.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from backend.contracts import QualityFlag, TemporalClass
from backend.extreme_events import (
    UnifiedHazardEngine,
    build_model_rainfall_signal_event,
    classify_imd_24h_rainfall,
    classify_imd_coldwave,
    classify_imd_heatwave,
    compute_spi_gamma,
    sort_cyclone_track_chronologically,
)
from backend.monsoon_contracts import (
    HazardCategory,
    ScientificClassification,
    ScientificEvidencePackage,
)
from backend.monsoon_science import (
    aggregate_selected_city_sample_mean,
    assess_active_break_spells,
    build_unconfigured_imd_onset_withdrawal_bulletins,
    compute_ivt_from_pressure_levels,
    compute_rainfall_anomaly,
    compute_specific_humidity_kg_kg,
    compute_vapor_pressure_hpa,
    make_monsoon_provenance,
)
from backend.providers.imd_adapter import IMDOfficialAdapter
from backend.weather_locations_catalog import list_core_locations
from backend.weather_store import get_memory_store, hydrate_location_from_db

INDIA_MACRO_REGIONS: dict[str, tuple[str, set[str]]] = {
    "west_coast": ("West Coast & Konkan", {"Maharashtra", "Goa", "Kerala", "Karnataka"}),
    "northwest": ("Northwest & Plains", {"Delhi", "Rajasthan", "Punjab", "Haryana", "Uttar Pradesh", "Chandigarh"}),
    "central": ("Central Monsoon Core", {"Madhya Pradesh", "Chhattisgarh", "Gujarat"}),
    "east_northeast": ("East & Northeast India", {"West Bengal", "Bihar", "Jharkhand", "Odisha", "Assam", "Sikkim"}),
    "south_peninsula": ("South Peninsula & Islands", {"Tamil Nadu", "Telangana", "Andhra Pradesh", "Puducherry", "Andaman & Nicobar Islands"}),
    "himalayan": ("Western Himalayas & Ladakh", {"Jammu & Kashmir", "Himachal Pradesh", "Uttarakhand", "Ladakh"}),
}

COASTAL_CITY_KEYS = {"mumbai", "chennai", "kochi", "thiruvananthapuram", "visakhapatnam", "panaji", "port_blair", "puducherry"}
HILL_CITY_KEYS = {"shimla", "srinagar", "leh", "dehradun", "gangtok"}


class MonsoonAndHazardService:
    """Orchestrates Phase 3 Monsoon Intelligence and Extreme Event Intelligence."""

    def __init__(self) -> None:
        self._store = get_memory_store()
        self._imd = IMDOfficialAdapter()
        self._hazard_engine = UnifiedHazardEngine()

    def _get_location_forecast_steps(self, location_key: str) -> tuple[list[dict[str, Any]], str]:
        """Read latest forecast points from store for a location, grouping by valid_time_utc."""
        pts = [p for p in self._store.points if p.location_key == location_key]
        if not pts:
            hydrate_location_from_db(location_key)
            pts = [p for p in self._store.points if p.location_key == location_key]
        noaa_pts = [p for p in pts if p.provider_id == "noaa-gfs"]
        rows = noaa_pts or pts
        if not rows:
            return [], "noaa-gfs"
        provider = str(rows[0].provider_id or "noaa-gfs")
        by_valid: dict[str, dict[str, Any]] = {}
        for r in rows:
            vt_key = r.valid_time_utc.isoformat() if isinstance(r.valid_time_utc, datetime) else str(r.valid_time_utc)
            step = by_valid.setdefault(
                vt_key,
                {
                    "valid_time_utc": vt_key,
                    "lead_hours": int(r.lead_hours or 0),
                },
            )
            var = str(r.variable or "")
            if r.value is not None:
                step[var] = float(r.value)
        ordered = sorted(by_valid.values(), key=lambda x: x["valid_time_utc"])
        return ordered, provider

    def _compute_location_rain_summary(self, location_key: str) -> dict[str, Any]:
        steps, provider = self._get_location_forecast_steps(location_key)
        if not steps:
            return {
                "has_data": False,
                "provider_id": provider,
                "max_24h_mm": None,
                "total_horizon_mm": None,
                "tmax_c": None,
                "tmin_c": None,
                "latest_t2m_c": None,
                "latest_rh_pct": None,
                "latest_msl_hpa": None,
                "latest_wind_ms": None,
                "latest_valid_utc": None,
            }
        # Estimate 24h accumulated rainfall from step rates (3h/6h/12h intervals)
        step_accums: list[tuple[str, float]] = []
        temps: list[float] = []
        total_mm = 0.0
        for i, st in enumerate(steps):
            if "t2m" in st:
                temps.append(st["t2m"])
            rate = float(st.get("tp", 0.0) or 0.0)
            dt_h = 6.0
            if i > 0:
                dt_h = max(1.0, min(24.0, float(st["lead_hours"] - steps[i - 1]["lead_hours"])))
            mm = max(0.0, rate * dt_h)
            total_mm += mm
            step_accums.append((st["valid_time_utc"], mm))

        # Rolling 24h window max (approx 4x6h or 24h steps)
        max_24h = 0.0
        for i in range(len(step_accums)):
            h0 = steps[i]["lead_hours"]
            win_sum = sum(
                step_accums[j][1]
                for j in range(i, len(steps))
                if 0 <= (steps[j]["lead_hours"] - h0) < 24
            )
            max_24h = max(max_24h, win_sum)

        first = steps[0]
        return {
            "has_data": True,
            "provider_id": provider,
            "max_24h_mm": round(max_24h, 2),
            "total_horizon_mm": round(total_mm, 2),
            "tmax_c": round(max(temps), 2) if temps else None,
            "tmin_c": round(min(temps), 2) if temps else None,
            "latest_t2m_c": first.get("t2m"),
            "latest_rh_pct": first.get("rh"),
            "latest_msl_hpa": first.get("msl"),
            "latest_wind_ms": first.get("wind_speed"),
            "latest_valid_utc": first.get("valid_time_utc"),
        }

    def get_onset_and_withdrawal(self) -> dict[str, Any]:
        bulletins = build_unconfigured_imd_onset_withdrawal_bulletins()
        return {
            "imd_configured": self._imd.has_credentials(),
            "bulletins": [b.model_dump(mode="json") for b in bulletins],
            "scientific_note": (
                "Official southwest monsoon onset and withdrawal dates are declared exclusively by IMD. "
                "MonsoonVerse never fabricates official onset/withdrawal dates from simple rainfall thresholds."
            ),
        }

    def get_rainfall_distribution(self, period_kind: str = "forecast_horizon") -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        locations = list_core_locations()
        period_start = now_utc.strftime("%Y-%m-%d")
        period_end = (now_utc + timedelta(days=5)).strftime("%Y-%m-%d")

        regional_records: list[dict[str, Any]] = []
        all_samples: list[dict[str, Any]] = []

        for reg_key, (reg_name, states) in INDIA_MACRO_REGIONS.items():
            reg_locs = [loc for loc in locations if loc.state in states]
            reg_samples: list[dict[str, Any]] = []
            for loc in reg_locs:
                summary = self._compute_location_rain_summary(loc.location_key)
                if summary["has_data"] and summary["total_horizon_mm"] is not None:
                    sample = {"lat": loc.lat, "precip_mm": summary["total_horizon_mm"]}
                    reg_samples.append(sample)
                    all_samples.append(sample)

            rec = aggregate_selected_city_sample_mean(
                reg_samples,
                region_key=reg_key,
                region_name=reg_name,
                region_type="selected_city_sample",
                period_kind=period_kind,
                period_start=period_start,
                period_end=period_end,
                expected_samples=max(1, len(reg_locs)),
                temporal_accumulation_rule="5-day NWP forecast rate integration (mm)",
                classification=ScientificClassification.MODEL_FORECAST
                if reg_samples
                else ScientificClassification.INSUFFICIENT_DATA,
                source_name="NOAA GFS 0.25° Point Forecast Sample (No IMD Observed Gauge Feed)",
                provider_id="noaa-gfs",
                temporal_class=TemporalClass.FORECAST,
            )
            regional_records.append(rec.model_dump(mode="json"))

        national_rec = aggregate_selected_city_sample_mean(
            all_samples,
            region_key="india",
            region_name="All-India Selected Reference Cities",
            region_type="selected_city_sample",
            period_kind=period_kind,
            period_start=period_start,
            period_end=period_end,
            expected_samples=len(locations),
            temporal_accumulation_rule="5-day NWP forecast rate integration (mm)",
            classification=ScientificClassification.MODEL_FORECAST
            if all_samples
            else ScientificClassification.INSUFFICIENT_DATA,
            source_name="NOAA GFS 0.25° Point Forecast Sample (No IMD Observed Gauge Feed)",
            provider_id="noaa-gfs",
            temporal_class=TemporalClass.FORECAST,
        )

        return {
            "data_evidence_class": "LIVE_POINT_FORECAST" if all_samples else "INSUFFICIENT_DATA",
            "aggregation_label": "SELECTED_CITY_SAMPLE_MEAN",
            "national": national_rec.model_dump(mode="json"),
            "regions": regional_records,
            "scientific_note": (
                "Regional values are unweighted SELECTED_CITY_SAMPLE_MEAN across 26 reference city points extracted "
                "from 0.25° NOAA GFS forecasts. They do NOT represent complete district/state gridded rainfall coverage."
            ),
        }

    def get_rainfall_anomalies(self) -> dict[str, Any]:
        dist = self.get_rainfall_distribution()
        anomalies = []
        for reg in dist["regions"]:
            anom = compute_rainfall_anomaly(
                region_key=reg["region_key"],
                region_name=reg["region_name"],
                region_type=reg["region_type"],
                calendar_interval=f"{reg['period_start']}..{reg['period_end']}",
                observed_or_forecast_mm=reg["area_weighted_mm"],
                climatology_normal_mm=None,
                climatology_std_mm=None,
                sample_years=0,
                baseline_period=None,
                historical_dataset=None,
                sample_coverage_pct=100.0 - float(reg["missing_coverage_pct"]),
                provider_id="monsoonverse-climatology",
                temporal_class=TemporalClass.REANALYSIS,
            )
            anomalies.append(anom.model_dump(mode="json"))
        return {
            "anomalies": anomalies,
            "status": "INSUFFICIENT_DATA",
            "reason": (
                "Verified multi-decade IMD/ERA5 historical rainfall climatology normals (1971–2020 / 1991–2020) "
                "are not yet ingested in rainfall_climatology; departures are not fabricated."
            ),
        }

    def get_active_break_analysis(self) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        in_july_aug = now_utc.month in (7, 8)
        assessment = assess_active_break_spells(None, is_peak_monsoon_july_august=in_july_aug)
        return assessment.model_dump(mode="json")

    def get_moisture_and_circulation(self, location_key: str = "mumbai") -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        summary = self._compute_location_rain_summary(location_key)
        ivt_record = compute_ivt_from_pressure_levels(
            [],
            region_key=location_key,
            valid_time_utc=now_utc,
            provider_id="noaa-gfs",
            temporal_class=TemporalClass.FORECAST,
        )

        surface_indicators: list[dict[str, Any]] = []
        if summary["has_data"] and summary["latest_t2m_c"] is not None and summary["latest_rh_pct"] is not None:
            t2m = float(summary["latest_t2m_c"])
            rh = float(summary["latest_rh_pct"])
            msl = float(summary["latest_msl_hpa"] or 1013.25)
            e_hpa = compute_vapor_pressure_hpa(t2m, rh)
            q_kg_kg = compute_specific_humidity_kg_kg(e_hpa, msl)
            surface_indicators.append(
                {
                    "indicator_id": "surface_specific_humidity",
                    "indicator_name": "2m Specific Humidity (q_2m)",
                    "value": round(q_kg_kg * 1000.0, 2),
                    "unit": "g/kg",
                    "classification": ScientificClassification.DERIVED_INDICATOR.value,
                    "methodology": "Magnus-Tetens saturation vapor pressure scaled by RH, converted via q = 0.62198*e/(p - 0.37802*e)",
                    "note": "Surface moisture proxy only — NOT vertically integrated moisture transport (IVT).",
                }
            )
        if summary["has_data"] and summary["latest_wind_ms"] is not None:
            surface_indicators.append(
                {
                    "indicator_id": "wind_10m",
                    "indicator_name": "10m Surface Wind Speed",
                    "value": round(float(summary["latest_wind_ms"]), 2),
                    "unit": "m/s",
                    "classification": ScientificClassification.MODEL_FORECAST.value,
                    "methodology": "Direct NWP 10m wind magnitude from NOAA GFS 0.25°.",
                    "note": "Surface wind only; 850 hPa Low-Level Jet (LLJ) requires pressure-level winds.",
                }
            )

        return {
            "location_key": location_key,
            "ivt": ivt_record.model_dump(mode="json"),
            "surface_indicators": surface_indicators,
            "scientific_note": (
                "Vertically resolved IVT requires >= 3 pressure levels of specific humidity and (u, v) winds. "
                "Surface-only fields are labeled explicitly and never substituted for IVT."
            ),
        }

    def get_monsoon_overview(self, location_key: str = "mumbai") -> dict[str, Any]:
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "onset_withdrawal": self.get_onset_and_withdrawal(),
            "rainfall_distribution": self.get_rainfall_distribution(),
            "rainfall_anomalies": self.get_rainfall_anomalies(),
            "active_break": self.get_active_break_analysis(),
            "moisture_circulation": self.get_moisture_and_circulation(location_key),
        }

    def get_extreme_events_summary(self) -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        locations = list_core_locations()
        self._hazard_engine.expire_stale_events(now_utc)

        heatwave_rows: list[dict[str, Any]] = []
        coldwave_rows: list[dict[str, Any]] = []
        heavy_rain_rows: list[dict[str, Any]] = []

        for loc in locations:
            summary = self._compute_location_rain_summary(loc.location_key)
            if not summary["has_data"]:
                continue

            if summary["max_24h_mm"] is not None:
                rain_cat = classify_imd_24h_rainfall(summary["max_24h_mm"])
                heavy_rain_rows.append(
                    {
                        "location_key": loc.location_key,
                        "canonical_name": loc.canonical_name,
                        "state": loc.state,
                        "max_24h_mm": summary["max_24h_mm"],
                        "category": rain_cat,
                        "classification": ScientificClassification.EXPERIMENTAL_RISK.value
                        if rain_cat in ("HEAVY", "VERY_HEAVY", "EXTREMELY_HEAVY")
                        else ScientificClassification.MODEL_FORECAST.value,
                    }
                )
                ev = build_model_rainfall_signal_event(
                    location_key=loc.location_key,
                    location_name=loc.canonical_name,
                    region_name=loc.state,
                    rain_24h_mm=summary["max_24h_mm"],
                    valid_from_utc=now_utc,
                    valid_to_utc=now_utc + timedelta(hours=24),
                    issue_time_utc=now_utc,
                    provider_id=summary["provider_id"],
                )
                if ev is not None:
                    self._hazard_engine.upsert_event(ev)

            station_cat = (
                "coastal"
                if loc.location_key in COASTAL_CITY_KEYS
                else ("hills" if loc.location_key in HILL_CITY_KEYS else "plains")
            )
            if summary["tmax_c"] is not None:
                hw = classify_imd_heatwave(summary["tmax_c"], None, terrain_type=station_cat)
                heatwave_rows.append(
                    {
                        "location_key": loc.location_key,
                        "canonical_name": loc.canonical_name,
                        "state": loc.state,
                        "station_category": station_cat,
                        "forecast_tmax_c": summary["tmax_c"],
                        "category": hw["category"],
                        "basis": hw["basis"],
                        "classification": ScientificClassification.MODEL_FORECAST.value,
                    }
                )

            if summary["tmin_c"] is not None:
                cw = classify_imd_coldwave(summary["tmin_c"], None, terrain_type=station_cat)
                coldwave_rows.append(
                    {
                        "location_key": loc.location_key,
                        "canonical_name": loc.canonical_name,
                        "state": loc.state,
                        "station_category": station_cat,
                        "forecast_tmin_c": summary["tmin_c"],
                        "category": cw["category"],
                        "basis": cw["basis"],
                        "classification": ScientificClassification.MODEL_FORECAST.value,
                    }
                )

        drought_spi = compute_spi_gamma([], 0.0, accumulation_months=1)
        events = [e.model_dump(mode="json") for e in self._hazard_engine.list_events()]

        return {
            "generated_at_utc": now_utc.isoformat(),
            "official_warnings_status": {
                "imd_configured": self._imd.has_credentials(),
                "official_warnings": [],
                "status_message": (
                    "IMD portal credentials & static IP whitelist not configured; "
                    "zero official warnings fabricated."
                ),
            },
            "unified_events": events,
            "cyclones": {
                "active_cyclones": [],
                "classification": ScientificClassification.INSUFFICIENT_DATA.value,
                "status_message": (
                    "Official IMD cyclone bulletins unconfigured; no active cyclone track or cone fabricated."
                ),
            },
            "extreme_rainfall": sorted(heavy_rain_rows, key=lambda r: r["max_24h_mm"], reverse=True)[:12],
            "heatwave": sorted(heatwave_rows, key=lambda r: r["forecast_tmax_c"], reverse=True)[:10],
            "coldwave": sorted(coldwave_rows, key=lambda r: r["forecast_tmin_c"])[:10],
            "drought": {
                "spi_1m": drought_spi,
                "classification": ScientificClassification.INSUFFICIENT_DATA.value,
                "soil_moisture_status": "NOT_INGESTED (no soil moisture invented)",
            },
            "disclaimer": (
                "Experimental model-derived hazard signals are strictly separated from official IMD warnings. "
                "MonsoonVerse does not replace IMD or NDMA/SDMA authorities."
            ),
        }

    def build_evidence_package(self, region_key: str = "west_coast") -> dict[str, Any]:
        now_utc = datetime.now(timezone.utc)
        dist = self.get_rainfall_distribution()
        reg = next((r for r in dist["regions"] if r["region_key"] == region_key), dist["national"])
        circ = self.get_moisture_and_circulation("mumbai")

        pkg = ScientificEvidencePackage(
            package_id=f"evpkg-{region_key}-{now_utc.strftime('%Y%m%d%H')}",
            topic="Regional Monsoon & Rainfall Assessment",
            region_key=region_key,
            generated_at_utc=now_utc,
            is_officially_declared=False,
            classification=ScientificClassification.MODEL_FORECAST,
            findings=[
                {
                    "statement": f"5-day area-weighted forecast rainfall for {reg['region_name']}: {reg['area_weighted_mm']} mm",
                    "valid_samples": reg["valid_samples"],
                    "expected_samples": reg["expected_samples"],
                    "missing_coverage_pct": reg["missing_coverage_pct"],
                }
            ],
            supporting_sources=["NOAA / NCEP GFS 0.25° Open Data"],
            circulation_indicators=circ["surface_indicators"],
            missing_data_disclosures=[
                "IMD official onset/withdrawal & district gauge observations (credentials unconfigured)",
                "30-year rainfall climatology normals (anomalies & SPI gated)",
                "Pressure-level (q, u, v) fields for vertically resolved IVT",
            ],
            uncertainty_assessment="Forecast-only assessment; unverified against IMD station observations (0/20 pairs).",
            disclaimer="Structured evidence package for scientific transparency; not an official warning.",
        )
        return pkg.model_dump(mode="json")


_monsoon_service: MonsoonAndHazardService | None = None


def get_monsoon_service() -> MonsoonAndHazardService:
    global _monsoon_service
    if _monsoon_service is None:
        _monsoon_service = MonsoonAndHazardService()
    return _monsoon_service
