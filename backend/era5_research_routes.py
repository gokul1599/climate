"""Stage 2.2A Historical Climate Research (ERA5 & ERA5-Land) FastAPI Routes."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, FastAPI, Query
from pydantic import BaseModel, Field

from backend import db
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


def register_era5_research_routes(app: FastAPI) -> None:
    app.include_router(router)
