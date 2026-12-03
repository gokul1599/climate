"""Central Water Commission (CWC) / National Water Data Portal (NWDP) Adapter.

Official sources:
- https://nwdp.nwic.gov.in/ (National Water Informatics Centre, Ministry of Jal Shakti)
- https://data.gov.in/ (OGD India CWC Telemetry & Reservoir resources)

Strictly separates river_level_m (stage), discharge_m3_s (cumecs), and reservoir_storage_bcm.
Never fabricates telemetry or official danger levels when credentials/live feeds are absent.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification
from backend.phase4_contracts import (
    HydrologicalStation,
    ReservoirRecord,
    RiverDischargeRecord,
    RiverLevelRecord,
)


def _hydro_provenance(
    *,
    provider_id: str,
    dataset_id: str,
    variable: str,
    units: str,
    temporal_resolution: str,
    temporal_class: TemporalClass = TemporalClass.OBSERVATION,
    quality_flags: list[QualityFlag] | None = None,
    limitations: str | None = None,
    reference_time_utc: datetime | None = None,
) -> ProvenanceMeta:
    now_utc = datetime.now(timezone.utc)
    return ProvenanceMeta(
        schema_version="1.0",
        provider_id=provider_id,
        dataset_id=dataset_id,
        variable=variable,
        units=units,
        geographic_coverage=INDIA_DOMAIN_BOUNDS,
        spatial_resolution="station",
        temporal_resolution=temporal_resolution,
        temporal_class=temporal_class,
        reference_time_utc=reference_time_utc or now_utc,
        valid_from_utc=reference_time_utc or now_utc,
        ingested_at_utc=now_utc,
        processing_version="phase4-hydro-1.0",
        quality_flags=quality_flags or [QualityFlag.VALID],
        license_id="NDSAP-India",
        attribution="Central Water Commission (CWC) / National Water Informatics Centre (NWIC)",
        limitations=limitations,
    )


class CWCNWDPAdapter:
    """Typed CWC / NWDP hydrology adapter with explicit credential & unit discipline."""

    provider_id = "cwc-nwdp"

    def has_credentials(self) -> bool:
        return bool(os.getenv("DATA_GOV_IN_API_KEY", "").strip() or os.getenv("NWDP_API_KEY", "").strip())

    def parse_river_level_records(
        self,
        rows: list[dict[str, Any]],
        stations_by_id: dict[str, HydrologicalStation],
    ) -> list[RiverLevelRecord]:
        """Normalize CWC hourly river water-level telemetry (never conflated with discharge)."""
        records: list[RiverLevelRecord] = []
        for r in rows:
            sid = str(r.get("station_id") or "")
            st = stations_by_id.get(sid)
            if st is None:
                continue
            obs_dt = datetime.fromisoformat(str(r["observed_at_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            lvl = float(r["water_level_m"]) if r.get("water_level_m") is not None else None
            danger = st.official_danger_level_m
            above_danger = (lvl >= danger) if (lvl is not None and danger is not None) else None
            records.append(
                RiverLevelRecord(
                    station_id=st.station_id,
                    station_name=st.station_name,
                    river=st.river,
                    major_basin=st.major_basin,
                    observed_at_utc=obs_dt,
                    water_level_m=lvl,
                    unit="m",
                    datum_name=st.datum_name,
                    gauge_zero_m_msl=st.gauge_zero_m_msl,
                    official_danger_level_m=danger,
                    above_danger_level=above_danger,
                    rate_of_change_m_per_hr=float(r["rate_of_change_m_per_hr"]) if r.get("rate_of_change_m_per_hr") is not None else None,
                    observation_frequency="hourly_telemetry",
                    quality_flag=QualityFlag.VALID if lvl is not None else QualityFlag.MISSING,
                    classification=ScientificClassification.OBSERVED if lvl is not None else ScientificClassification.INSUFFICIENT_DATA,
                    provider_id=self.provider_id,
                    provenance=_hydro_provenance(
                        provider_id=self.provider_id,
                        dataset_id="cwc-river-level-hourly",
                        variable="river_level_m",
                        units="m",
                        temporal_resolution="1h",
                        reference_time_utc=obs_dt,
                    ),
                )
            )
        return sorted(records, key=lambda x: x.observed_at_utc, reverse=True)

    def parse_discharge_records(
        self,
        rows: list[dict[str, Any]],
        stations_by_id: dict[str, HydrologicalStation],
    ) -> list[RiverDischargeRecord]:
        """Normalize CWC river discharge telemetry (m3/s)."""
        records: list[RiverDischargeRecord] = []
        for r in rows:
            sid = str(r.get("station_id") or "")
            st = stations_by_id.get(sid)
            if st is None:
                continue
            obs_dt = datetime.fromisoformat(str(r["observed_at_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            q_val = float(r["discharge_m3_s"]) if r.get("discharge_m3_s") is not None else None
            records.append(
                RiverDischargeRecord(
                    station_id=st.station_id,
                    station_name=st.station_name,
                    river=st.river,
                    major_basin=st.major_basin,
                    observed_at_utc=obs_dt,
                    discharge_m3_s=q_val,
                    unit="m3/s",
                    measurement_method=r.get("measurement_method"),
                    quality_flag=QualityFlag.VALID if q_val is not None else QualityFlag.MISSING,
                    classification=ScientificClassification.OBSERVED if q_val is not None else ScientificClassification.INSUFFICIENT_DATA,
                    provider_id=self.provider_id,
                    provenance=_hydro_provenance(
                        provider_id=self.provider_id,
                        dataset_id="cwc-river-discharge-hourly",
                        variable="discharge_m3_s",
                        units="m3/s",
                        temporal_resolution="1h",
                        reference_time_utc=obs_dt,
                    ),
                )
            )
        return sorted(records, key=lambda x: x.observed_at_utc, reverse=True)

    def parse_reservoir_records(self, rows: list[dict[str, Any]]) -> list[ReservoirRecord]:
        """Normalize CWC daily manual reservoir storage & level records (never labeled real-time)."""
        records: list[ReservoirRecord] = []
        for r in rows:
            obs_dt = datetime.fromisoformat(str(r["observed_at_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            storage = float(r["live_storage_bcm"]) if r.get("live_storage_bcm") is not None else None
            cap = float(r["full_capacity_bcm"]) if r.get("full_capacity_bcm") is not None else None
            pct = round((storage / cap) * 100.0, 2) if (storage is not None and cap is not None and cap > 0.0) else None
            records.append(
                ReservoirRecord(
                    reservoir_id=str(r["reservoir_id"]),
                    reservoir_name=str(r["reservoir_name"]),
                    river_basin=str(r["river_basin"]),
                    state=str(r["state"]),
                    lat=float(r["lat"]),
                    lon=float(r["lon"]),
                    observed_at_utc=obs_dt,
                    water_level_m=float(r["water_level_m"]) if r.get("water_level_m") is not None else None,
                    live_storage_bcm=storage,
                    full_capacity_bcm=cap,
                    pct_of_capacity=pct,
                    collection_method="manual_daily",
                    classification=ScientificClassification.OBSERVED,
                    provider_id=self.provider_id,
                    provenance=_hydro_provenance(
                        provider_id=self.provider_id,
                        dataset_id="cwc-reservoir-daily",
                        variable="live_storage_bcm",
                        units="1",
                        temporal_resolution="24h",
                        limitations="Manual daily reservoir observation; not real-time hourly telemetry.",
                        reference_time_utc=obs_dt,
                    ),
                )
            )
        return sorted(records, key=lambda x: x.observed_at_utc, reverse=True)
