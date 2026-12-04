"""Stage 1.3 Closeout Tests: Cluster-Limited CI Audit, Lead-Mixing Warning & Storage Timeout/Dedup."""
from __future__ import annotations

from backend.forecast_matcher import match_instant_synop_records
from backend.phase8_contracts import ObservationReportingInterval


def test_cluster_limited_ci_and_lead_mixing_warning() -> None:
    fcst_rows = []
    obs_rows = []
    cities = ["mumbai", "delhi", "chennai", "kolkata", "bengaluru", "hyderabad"]
    hours = [
        "2026-11-28T06:00:00+00:00",
        "2026-11-28T12:00:00+00:00",
        "2026-11-29T00:00:00+00:00",
        "2026-11-29T06:00:00+00:00",
    ]
    for idx, city in enumerate(cities):
        for h_idx, h_iso in enumerate(hours):
            fcst_rows.append(
                {
                    "run_id": f"gfs-run-{h_idx % 2}",
                    "provider_id": "noaa-gfs",
                    "model_id": "noaa-gfs-0p25",
                    "cycle_label": "00z",
                    "lead_hours": (h_idx % 4) * 6,
                    "valid_time_utc": h_iso,
                    "location_key": city,
                    "station_id": f"ST_{city}",
                    "grid_distance_km": 10.0,
                    "variable": "t2m",
                    "value": 25.0 + idx * 0.2,
                    "unit": "degC",
                }
            )
            obs_rows.append(
                {
                    "location_key": city,
                    "station_id": f"ICAO_{city}",
                    "observed_at_utc": h_iso,
                    "variable": "t2m",
                    "value": 24.5 + idx * 0.2,
                    "unit": "degC",
                    "quality_flag": "valid",
                    "temporal_class": "observation",
                    "reporting_interval": ObservationReportingInterval.UTC_INSTANT_SYNOP.value,
                    "maturity_status": "PROVISIONAL",
                }
            )

    res = match_instant_synop_records(fcst_rows, obs_rows, model_id="noaa-gfs-0p25", variable="t2m", lead_hours=None, primary_cycle="00z")
    assert res["matched_samples"] == 24
    assert "lead_mixing_warning" in res
    assert res["confidence_intervals"]["reliability"] == "EXPLORATORY_CLUSTER_LIMITED"
    assert res["confidence_intervals"]["effective_clusters"]["valid_timestamps"] == 4
    assert res["confidence_intervals"]["effective_clusters"]["runs"] == 2
