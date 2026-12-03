-- Phase 7: India Observation Intelligence, Gridded Artifact Metadata & Verification Experiments
-- Additive to Phase 6 (007); reuses weather_observations, historical_ingestion_jobs, verification_pair_audit.

CREATE TABLE IF NOT EXISTS observation_dataset_catalogue (
    dataset_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    product_name TEXT NOT NULL,
    variables JSONB NOT NULL DEFAULT '[]'::jsonb,
    temporal_coverage TEXT NOT NULL,
    spatial_coverage TEXT NOT NULL,
    spatial_resolution TEXT NOT NULL,
    native_units TEXT NOT NULL,
    time_convention TEXT NOT NULL,
    access_method TEXT NOT NULL,
    credentials_required BOOLEAN NOT NULL DEFAULT FALSE,
    license_id TEXT NOT NULL,
    redistribution_permitted BOOLEAN NOT NULL DEFAULT FALSE,
    citation TEXT,
    availability_status TEXT NOT NULL,
    suitability TEXT NOT NULL,
    last_checked_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS observation_gridded_artifacts (
    artifact_id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    year_label TEXT NOT NULL,
    object_uri TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    grid_lon_count INTEGER NOT NULL,
    grid_lat_count INTEGER NOT NULL,
    lon_min DOUBLE PRECISION NOT NULL,
    lon_max DOUBLE PRECISION NOT NULL,
    lat_min DOUBLE PRECISION NOT NULL,
    lat_max DOUBLE PRECISION NOT NULL,
    time_steps INTEGER NOT NULL,
    missing_count INTEGER NOT NULL DEFAULT 0,
    negative_count INTEGER NOT NULL DEFAULT 0,
    extreme_count INTEGER NOT NULL DEFAULT 0,
    qc_passed BOOLEAN NOT NULL DEFAULT TRUE,
    processing_version TEXT NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS verification_experiments (
    experiment_id TEXT PRIMARY KEY,
    model_id TEXT NOT NULL,
    forecast_source TEXT NOT NULL,
    observation_source TEXT NOT NULL,
    observation_dataset_id TEXT NOT NULL,
    matching_pathway TEXT NOT NULL,
    split_type TEXT NOT NULL,
    region_key TEXT NOT NULL,
    variable TEXT NOT NULL,
    lead_hours INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    status TEXT NOT NULL,
    matched_samples INTEGER NOT NULL DEFAULT 0,
    min_required_samples INTEGER NOT NULL DEFAULT 20,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb,
    baseline_comparison JSONB NOT NULL DEFAULT '{}'::jsonb,
    confidence_intervals JSONB NOT NULL DEFAULT '{}'::jsonb,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_obs_gridded_dataset_year
    ON observation_gridded_artifacts (dataset_id, year_label);

CREATE INDEX IF NOT EXISTS idx_verif_exp_model_region_lead
    ON verification_experiments (model_id, region_key, variable, lead_hours, created_at_utc DESC);
