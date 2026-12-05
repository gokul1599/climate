"""Stage 2.2A Historical Climate Research (ERA5 & ERA5-Land) FastAPI Routes."""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, FastAPI, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field

from backend import db
from backend.climate_statistics import (
    compute_anomaly_series,
    compute_climate_trends,
    compute_etccdi_extremes,
)
from backend.era5_research import (
    ERA5_DATASETS,
    compute_climate_anomaly,
    compute_climatological_normal,
    inspect_cds_access,
    run_era5_pilot_ingest,
)
from backend.climatology_pipeline import (
    DATASET_VARIABLE_MATRIX,
    compute_validated_anomaly,
    get_climatology_status_summary,
)
from backend.open_meteo_historical import (
    OPEN_METEO_ATTRIBUTION,
    OPEN_METEO_LICENSE_ID,
    OPEN_METEO_MODELS,
    run_open_meteo_historical_pilot,
)

router = APIRouter(tags=["Stage 2.2A Historical Climate Research"])


class OpenMeteoPilotRequest(BaseModel):
    model: str = Field(default="era5")
    location_keys: list[str] = Field(default_factory=lambda: ["hyderabad", "warangal"])
    start_date: str = Field(default="2020-07-15")
    end_date: str = Field(default="2020-07-17")
    variables: list[str] | None = None


class Era5PilotRequest(BaseModel):
    dataset_id: str = Field(default="reanalysis-era5-single-levels")
    location_key: str = Field(default="hyderabad")
    variables: list[str] | None = None
    year: str = Field(default="2020")
    month: str = Field(default="07")
    days: list[str] | None = None


@router.get("/api/climate-research/datasets")
def list_climate_research_datasets() -> dict[str, Any]:
    persisted_summary: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                persisted_summary = conn.fetch_all(
                    """
                    SELECT provider_id, dataset_id, count(*) AS rows,
                           count(DISTINCT location_key) AS locations,
                           count(DISTINCT variable) AS variables,
                           min(valid_date)::text AS min_date,
                           max(valid_date)::text AS max_date
                    FROM historical_climate_series
                    WHERE provider_id = 'open-meteo'
                    GROUP BY 1, 2 ORDER BY 2
                    """
                )
        except Exception:
            persisted_summary = []
    return {
        "active_provider": "open-meteo",
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license_id": OPEN_METEO_LICENSE_ID,
        "non_commercial_only": True,
        "open_meteo_models": list(OPEN_METEO_MODELS.values()),
        "persisted_open_meteo_summary": persisted_summary,
        "datasets": list(ERA5_DATASETS.values()),
        "cds_access": inspect_cds_access(),
    }


@router.post("/api/climate-research/open-meteo/pilot")
def trigger_open_meteo_pilot(req: OpenMeteoPilotRequest) -> dict[str, Any]:
    return run_open_meteo_historical_pilot(
        model=req.model,
        location_keys=req.location_keys,
        start_date=req.start_date,
        end_date=req.end_date,
        variables=req.variables,
    )


@router.get("/api/climate-research/open-meteo/series")
def get_open_meteo_persisted_series(
    dataset_id: str = Query(default="open-meteo-era5", pattern="^(open-meteo-era5|open-meteo-era5-land)$"),
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
    limit: int = Query(default=100, ge=1, le=500),
) -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                rows = conn.fetch_all(
                    """
                    SELECT provider_id, dataset_id, location_key, lat, lon,
                           valid_date::text AS valid_date, variable, value, unit,
                           temporal_class, provisional_status, quality_flag, job_id
                    FROM historical_climate_series
                    WHERE provider_id = 'open-meteo'
                      AND dataset_id = %s
                      AND location_key = %s
                      AND variable = %s
                    ORDER BY valid_date DESC
                    LIMIT %s
                    """,
                    (dataset_id, location_key, variable, limit),
                )
        except Exception:
            rows = []
    return {
        "provider": "open-meteo",
        "dataset_id": dataset_id,
        "temporal_class": "reanalysis",
        "artifact_type": "API_RESPONSE",
        "product_type": "PROCESSED_REANALYSIS_TIMESERIES",
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license_id": OPEN_METEO_LICENSE_ID,
        "rows": rows,
        "count": len(rows),
    }


@router.get("/api/climate-research/cds-status")
def get_cds_access_status() -> dict[str, Any]:
    return inspect_cds_access()


@router.post("/api/climate-research/pilot")
def trigger_era5_pilot(req: Era5PilotRequest) -> dict[str, Any]:
    return run_era5_pilot_ingest(
        dataset_id=req.dataset_id,
        location_key=req.location_key,
        variables=req.variables,
        year=req.year,
        month=req.month,
        days=req.days,
    )


@router.get("/api/climate-research/baselines")
def get_climate_research_baselines(
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
    period_label: str = Query(default="1991-2020", pattern="^(1991-2020|1961-1990)$"),
) -> dict[str, Any]:
    # Returns INSUFFICIENT_DATA until 30-year ERA5 backfill is ingested (Stage 2.2B)
    normal = compute_climatological_normal(
        [], period_label=period_label, variable=variable, unit="degC" if variable == "t2m" else "mm"
    )
    return {"location_key": location_key, "temporal_class": "reanalysis", "baseline": normal}


@router.get("/api/climate-research/anomalies")
def get_climate_research_anomalies(
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
    period_label: str = Query(default="1991-2020", pattern="^(1991-2020|1961-1990)$"),
) -> dict[str, Any]:
    anom = compute_climate_anomaly(
        value=None, baseline_mean=None, variable=variable, unit="degC" if variable == "t2m" else "mm", period_label=period_label
    )
    return {"location_key": location_key, "temporal_class": "reanalysis", "anomaly": anom}


class AnomalyComputeRequest(BaseModel):
    dataset_id: str = Field(default="open-meteo-era5")
    location_key: str = Field(default="hyderabad")
    variable: str = Field(default="tp")
    period_type: str = Field(default="seasonal", pattern="^(monthly|seasonal|annual)$")
    period_code: str = Field(default="JJAS")
    observed_value: float


@router.get("/api/climate-research/backfill/status")
def get_backfill_status() -> dict[str, Any]:
    return get_climatology_status_summary()


@router.get("/api/climate-research/climatology")
def get_climatology_normals(
    dataset_id: str = Query(default="open-meteo-era5"),
    location_key: str = Query(default="hyderabad"),
    period_type: str | None = Query(default=None),
    variable: str | None = Query(default=None),
) -> dict[str, Any]:
    clauses = ["provider_id = 'open-meteo'", "dataset_id = %s", "location_key = %s"]
    params: list[Any] = [dataset_id, location_key]
    if period_type:
        clauses.append("period_type = %s")
        params.append(period_type)
    if variable:
        clauses.append("variable = %s")
        params.append(variable)
    with db._acquire_connection() as conn:
        rows = conn.fetch_all(
            f"""
            SELECT dataset_id, location_key, baseline_start_year, baseline_end_year,
                   period_type, period_code, variable, unit,
                   normal_mean, normal_std, normal_min, normal_max,
                   normal_p10, normal_p50, normal_p90,
                   valid_years, expected_years, completeness_pct, is_valid_normal, qc_flag
            FROM historical_climatology_normals
            WHERE {' AND '.join(clauses)}
            ORDER BY variable, period_type, period_code
            """,
            tuple(params),
        )
    return {
        "dataset_id": dataset_id,
        "location_key": location_key,
        "baseline_period": "1991-2020",
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license_id": OPEN_METEO_LICENSE_ID,
        "dataset_variable_matrix": DATASET_VARIABLE_MATRIX.get(dataset_id),
        "normals": [dict(r) for r in rows],
        "count": len(rows),
    }


@router.get("/api/climate-research/completeness")
def get_climatology_completeness(
    dataset_id: str = Query(default="open-meteo-era5"),
    location_key: str = Query(default="hyderabad"),
) -> dict[str, Any]:
    with db._acquire_connection() as conn:
        chunks = conn.fetch_all(
            """
            SELECT chunk_year, status, sha256_verified, artifact_bytes,
                   hourly_rows, daily_rows_persisted, completeness_pct, artifact_uri
            FROM historical_chunk_manifest
            WHERE provider_id = 'open-meteo' AND dataset_id = %s AND location_key = %s
            ORDER BY chunk_year
            """,
            (dataset_id, location_key),
        )
        monthly_qc = conn.fetch_all(
            """
            SELECT variable,
                   COUNT(*) AS total_months,
                   COUNT(*) FILTER (WHERE is_complete = TRUE) AS complete_months,
                   ROUND(AVG(completeness_pct)::numeric, 2) AS avg_completeness_pct
            FROM historical_monthly_aggregates
            WHERE provider_id = 'open-meteo' AND dataset_id = %s AND location_key = %s
            GROUP BY variable
            ORDER BY variable
            """,
            (dataset_id, location_key),
        )
    return {
        "dataset_id": dataset_id,
        "location_key": location_key,
        "chunks": [dict(r) for r in chunks],
        "monthly_qc": [dict(r) for r in monthly_qc],
    }


@router.post("/api/climate-research/anomalies/compute")
def post_compute_validated_anomaly(req: AnomalyComputeRequest) -> dict[str, Any]:
    return compute_validated_anomaly(
        dataset_id=req.dataset_id,
        location_key=req.location_key,
        variable=req.variable,
        period_type=req.period_type,
        period_code=req.period_code,
        observed_value=req.observed_value,
    )


def _fetch_annual_series_from_db(dataset_id: str, location_key: str, variable: str) -> list[dict[str, Any]]:
    if not db.is_db_configured():
        return []
    try:
        with db._acquire_connection(apply_rls=False) as conn:
            rows = conn.fetch_all(
                """
                SELECT EXTRACT(YEAR FROM valid_date)::int AS year,
                       AVG(value)::float AS value
                FROM historical_climate_series
                WHERE provider_id = 'open-meteo'
                  AND dataset_id = %s
                  AND location_key = %s
                  AND variable = %s
                GROUP BY 1
                ORDER BY 1
                """,
                (dataset_id, location_key, variable),
            )
            return [dict(r) for r in rows]
    except Exception:
        return []


@router.get("/api/climate-research/trends")
def get_climate_trends_endpoint(
    dataset_id: str = Query(default="open-meteo-era5"),
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
) -> dict[str, Any]:
    rows = _fetch_annual_series_from_db(dataset_id, location_key, variable)
    unit = "degC" if variable in ("t2m", "tmax", "tmin") else "mm"
    trend = compute_climate_trends(
        [r["year"] for r in rows],
        [r["value"] for r in rows],
        variable=variable,
        unit=unit,
    )
    return {
        "dataset_id": dataset_id,
        "location_key": location_key,
        "attribution": OPEN_METEO_ATTRIBUTION,
        "license_id": OPEN_METEO_LICENSE_ID,
        "trend": trend,
    }


@router.get("/api/climate-research/extremes")
def get_climate_extremes_endpoint(
    dataset_id: str = Query(default="open-meteo-era5"),
    location_key: str = Query(default="hyderabad"),
    start_date: str = Query(default="2020-01-01"),
    end_date: str = Query(default="2020-12-31"),
) -> dict[str, Any]:
    daily_map: dict[str, dict[str, Any]] = {}
    if db.is_db_configured():
        try:
            with db._acquire_connection(apply_rls=False) as conn:
                rows = conn.fetch_all(
                    """
                    SELECT valid_date::text AS valid_date, variable, value
                    FROM historical_climate_series
                    WHERE provider_id = 'open-meteo'
                      AND dataset_id = %s
                      AND location_key = %s
                      AND variable IN ('tmax', 'tmin', 'tp')
                      AND valid_date BETWEEN %s AND %s
                    ORDER BY valid_date
                    """,
                    (dataset_id, location_key, start_date, end_date),
                )
                for r in rows:
                    vd = str(r["valid_date"])[:10]
                    daily_map.setdefault(vd, {"valid_date": vd})[str(r["variable"])] = r["value"]
        except Exception:
            daily_map = {}
    res = compute_etccdi_extremes(list(daily_map.values()))
    return {
        "dataset_id": dataset_id,
        "location_key": location_key,
        "attribution": OPEN_METEO_ATTRIBUTION,
        "extremes": res,
    }


@router.get("/api/climate-research/compare-era5-land")
def compare_era5_vs_era5_land(
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
) -> dict[str, Any]:
    era5_rows = {r["year"]: r["value"] for r in _fetch_annual_series_from_db("open-meteo-era5", location_key, variable)}
    land_rows = {r["year"]: r["value"] for r in _fetch_annual_series_from_db("open-meteo-era5-land", location_key, variable)}
    common_years = sorted(set(era5_rows) & set(land_rows))
    pairs = [
        {
            "year": yr,
            "era5_0p25": round(float(era5_rows[yr]), 3),
            "era5_land_0p1": round(float(land_rows[yr]), 3),
            "diff_land_minus_era5": round(float(land_rows[yr]) - float(era5_rows[yr]), 3),
        }
        for yr in common_years
    ]
    return {
        "location_key": location_key,
        "variable": variable,
        "status": "AVAILABLE" if pairs else "NO_OVERLAPPING_REANALYSIS_DATA",
        "overlap_years": len(pairs),
        "comparison": pairs,
        "note": "Reanalysis datasets represent gridded physical model-assimilated estimates, not direct station ground truth.",
    }


@router.get("/api/climate-research/export")
def export_climate_research(
    dataset_id: str = Query(default="open-meteo-era5"),
    location_key: str = Query(default="hyderabad"),
    variable: str = Query(default="t2m"),
    fmt: str = Query(default="csv", pattern="^(csv|json)$"),
) -> Response:
    safe_ds = re.sub(r"[^A-Za-z0-9_.-]", "_", dataset_id)
    safe_loc = re.sub(r"[^A-Za-z0-9_.-]", "_", location_key)
    safe_var = re.sub(r"[^A-Za-z0-9_.-]", "_", variable)
    rows = _fetch_annual_series_from_db(dataset_id, location_key, variable)
    anoms = compute_anomaly_series(rows, variable=variable, unit="degC" if variable in ("t2m", "tmax", "tmin") else "mm")
    if fmt == "json":
        import json

        payload = {
            "dataset_id": dataset_id,
            "location_key": location_key,
            "variable": variable,
            "attribution": OPEN_METEO_ATTRIBUTION,
            "license_id": OPEN_METEO_LICENSE_ID,
            "anomalies": anoms,
        }
        return Response(
            content=json.dumps(payload, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{safe_ds}_{safe_loc}_{safe_var}.json"'},
        )
    lines = ["year,value,baseline_mean,anomaly,standardized_z,historical_percentile,dataset_id,location_key,variable"]
    for s in anoms.get("series", []):
        lines.append(
            f"{s['year']},{s['value']},{s['baseline_mean']},{s['anomaly']},{s.get('standardized_z','')},{s['historical_percentile']},{dataset_id},{location_key},{variable}"
        )
    return Response(
        content="\n".join(lines),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{safe_ds}_{safe_loc}_{safe_var}.csv"'},
    )


def register_era5_research_routes(app: FastAPI) -> None:
    app.include_router(router)
