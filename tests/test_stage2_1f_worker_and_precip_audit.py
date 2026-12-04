"""Stage 2.1F unit tests: WMO FM-12 SYNOP classifications, metadata-driven 24h tp reconstruction, and honest host readiness."""
from datetime import datetime, timezone

from backend.forecast_matcher import match_24h_precipitation_records, reconstruct_24h_tp_interval
from backend.providers.wmo_synop_precip_adapter import decode_wmo_r24_mm, decode_wmo_rrr_mm, parse_wmo_synop_24h_precip
from backend.worker_scheduler import get_operational_health


def test_wmo_code_table_3590_and_r24_classifications():
    assert decode_wmo_rrr_mm("000") == (0.0, "VALID_ZERO_PRECIPITATION")
    assert decode_wmo_rrr_mm("990") == (0.0, "TRACE_PRECIPITATION")
    assert decode_wmo_rrr_mm("991") == (0.1, "SYNOPTIC_24H_PERIOD_VERIFIED")
    assert decode_wmo_rrr_mm("004") == (4.0, "SYNOPTIC_24H_PERIOD_VERIFIED")
    assert decode_wmo_rrr_mm("///") == (None, "MISSING_PRECIPITATION")
    assert decode_wmo_rrr_mm("XYZ") == (None, "INVALID_CODE_GROUP")

    assert decode_wmo_r24_mm("0000") == (0.0, "VALID_ZERO_PRECIPITATION")
    assert decode_wmo_r24_mm("9999") == (0.0, "TRACE_PRECIPITATION")
    assert decode_wmo_r24_mm("0125") == (12.5, "SYNOPTIC_24H_PERIOD_VERIFIED")
    assert decode_wmo_r24_mm("////") == (None, "MISSING_PRECIPITATION")


def test_parse_wmo_synop_distinguishes_zero_trace_measurable_and_r24():
    raw = "\n".join(
        [
            "42182,2026,12,03,03,00,AAXX 03034 42182 31993 10000 10130 20126 40225 71140 81030 333 10256 20108 59011 81360 555 10128=",
            "43128,2026,11,28,03,00,AAXX 28034 43128 21596 49901 10222 20210 39581 40193 70522 83530 333 10292 20210 58005 6990/ 83620 555 10024=",
            "43279,2026,12,02,03,00,AAXX 02034 43279 21597 50000 10270 20247 30154 40172 70252 85800 333 10302 20260 58002 6991/ 85620 555 00001 10555=",
            "43003,2026,12,01,03,00,AAXX 01034 43003 11995 20000 10250 20210 333 70145=",
            "42647,2026,12,01,03,00,AAXX 01034 42647 21995 00000 10200 20100 333 60051=",
        ]
    )
    rows = parse_wmo_synop_24h_precip(raw)
    by_station = {r["station_id"]: r for r in rows}

    assert by_station["42182"]["value"] == 0.0
    assert by_station["42182"]["quality_flag"] == "valid"
    assert by_station["42182"]["provenance"]["precip_classification"] == "VALID_ZERO_PRECIPITATION"

    assert by_station["43128"]["value"] == 0.0
    assert by_station["43128"]["quality_flag"] == "preliminary"
    assert by_station["43128"]["provenance"]["precip_classification"] == "TRACE_PRECIPITATION"

    assert by_station["43279"]["value"] == 0.1
    assert by_station["43279"]["quality_flag"] == "valid"
    assert by_station["43279"]["provenance"]["precip_classification"] == "SYNOPTIC_24H_PERIOD_VERIFIED"

    assert by_station["43003"]["value"] == 14.5
    assert by_station["43003"]["provenance"]["code_group_used"] == "70145"
    assert by_station["43003"]["provenance"]["precip_classification"] == "SYNOPTIC_24H_PERIOD_VERIFIED"

    assert by_station["42647"]["value"] is None
    assert by_station["42647"]["quality_flag"] == "missing"
    assert by_station["42647"]["provenance"]["precip_classification"] == "UNKNOWN_OBSERVATION_INTERVAL"


def test_reconstruct_24h_tp_interval_cumulative_and_contiguous_and_rejections():
    init_dt = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
    t_start = datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc)
    t_end = datetime(2026, 12, 2, 3, 0, tzinfo=timezone.utc)

    # 1. Cumulative difference (GFS or ECMWF 0-27 minus 0-3)
    cum_rows = [
        {"lead_hours": 3, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-01T03:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 1.25},
        {"lead_hours": 27, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-02T03:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 6.25},
    ]
    res1 = reconstruct_24h_tp_interval(cum_rows, init_dt, t_start, t_end)
    assert res1["ok"] is True
    assert res1["value_mm"] == 5.0
    assert res1["method"] == "cumulative_difference"

    # 2. Contiguous non-overlapping segments [3->6, 6->12, 12->18, 18->24, 24->27]
    seg_rows = [
        {"lead_hours": 6, "valid_interval_start_utc": "2026-12-01T03:00:00+00:00", "valid_interval_end_utc": "2026-12-01T06:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 1.0},
        {"lead_hours": 12, "valid_interval_start_utc": "2026-12-01T06:00:00+00:00", "valid_interval_end_utc": "2026-12-01T12:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 2.0},
        {"lead_hours": 18, "valid_interval_start_utc": "2026-12-01T12:00:00+00:00", "valid_interval_end_utc": "2026-12-01T18:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 0.5},
        {"lead_hours": 24, "valid_interval_start_utc": "2026-12-01T18:00:00+00:00", "valid_interval_end_utc": "2026-12-02T00:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 0.5},
        {"lead_hours": 27, "valid_interval_start_utc": "2026-12-02T00:00:00+00:00", "valid_interval_end_utc": "2026-12-02T03:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 1.0},
    ]
    res2 = reconstruct_24h_tp_interval(seg_rows, init_dt, t_start, t_end)
    assert res2["ok"] is True
    assert res2["value_mm"] == 5.0
    assert res2["method"] == "contiguous_segment_stitch"

    # 3. Missing segment -> ACCUMULATION_WINDOW_INCOMPLETE
    res_gap = reconstruct_24h_tp_interval(seg_rows[:-1], init_dt, t_start, t_end)
    assert res_gap["ok"] is False
    assert res_gap["reason"] == "ACCUMULATION_WINDOW_INCOMPLETE"

    # 4. Negative derived precipitation -> NEGATIVE_DERIVED_PRECIPITATION
    neg_rows = [
        {"lead_hours": 3, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-01T03:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 2.0},
        {"lead_hours": 27, "valid_interval_start_utc": "2026-12-01T00:00:00+00:00", "valid_interval_end_utc": "2026-12-02T03:00:00+00:00", "temporal_aggregation": "accumulation", "unit": "mm", "value": 1.5},
    ]
    res_neg = reconstruct_24h_tp_interval(neg_rows, init_dt, t_start, t_end)
    assert res_neg["ok"] is False
    assert res_neg["reason"] == "NEGATIVE_DERIVED_PRECIPITATION"


def test_match_24h_precipitation_excludes_trace():
    fc = [
        {
            "model_id": "noaa-gfs-0p25",
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 3,
            "valid_interval_start_utc": "2026-12-01T00:00:00+00:00",
            "valid_interval_end_utc": "2026-12-01T03:00:00+00:00",
            "temporal_aggregation": "accumulation",
            "location_key": "chennai",
            "station_id": "43279",
            "grid_distance_km": 10.0,
            "variable": "tp",
            "value": 0.5,
            "unit": "mm",
        },
        {
            "model_id": "noaa-gfs-0p25",
            "init_time_utc": "2026-12-01T00:00:00+00:00",
            "lead_hours": 27,
            "valid_interval_start_utc": "2026-12-01T00:00:00+00:00",
            "valid_interval_end_utc": "2026-12-02T03:00:00+00:00",
            "temporal_aggregation": "accumulation",
            "location_key": "chennai",
            "station_id": "43279",
            "grid_distance_km": 10.0,
            "variable": "tp",
            "value": 5.5,
            "unit": "mm",
        },
    ]
    ob_trace = [
        {
            "provider_id": "wmo-synop-ogimet",
            "station_id": "43279",
            "location_key": "chennai",
            "observed_at_utc": "2026-12-02T03:00:00+00:00",
            "variable": "tp",
            "value": 0.0,
            "unit": "mm",
            "quality_flag": "preliminary",
            "reporting_interval": "SYNOPTIC_24H_PERIOD_VERIFIED",
            "provenance": {"precip_classification": "TRACE_PRECIPITATION"},
        }
    ]
    res = match_24h_precipitation_records(fc, ob_trace, model_id="noaa-gfs-0p25")
    assert res["matched_samples"] == 0
    assert res["rejected_breakdown"].get("TRACE_PRECIPITATION_EXCLUDED") == 1


def test_operational_health_reports_host_not_provisioned():
    health = get_operational_health()
    rs = health["capability_matrix"]["readiness_summary"]
    assert rs["host_provisioning_state"] == "HOST_NOT_PROVISIONED"
    assert rs["production_deployment_ready"] is False
