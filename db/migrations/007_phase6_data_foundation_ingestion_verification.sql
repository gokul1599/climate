-- Migration 007 (UP): Phase 6 Climate Data Foundation, Historical Ingestion & Independent Verification
-- Additive, reversible schema. Never alters Phase 2-5 tables destructively.

CREATE TABLE IF NOT EXISTS climate_provider_registry (
    provider_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    products JSONB NOT NULL DEFAULT '[]'::jsonb,
    variables JSONB NOT NULL DEFAULT '[]'::jsonb,
    access_method TEXT NOT NULL,
    auth_required BOOLEAN NOT NULL DEFAULT TRUE,
    license_id TEXT NOT NULL,
    expected_cadence TEXT NOT NULL,
    expected_latency TEXT NOT NULL,
    spatial_resolution TEXT NOT NULL,
    temporal_resolution TEXT NOT NULL,
    data_format TEXT NOT NULL,
    health_status TEXT NOT NULL,
    last_attempted_at_utc TIMESTAMPTZ,
    last_success_at_utc TIMESTAMPTZ,
    last_validated_at_utc TIMESTAMPTZ,
    failure_reason TEXT,
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS historical_ingestion_jobs (
    job_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    variables JSONB NOT NULL DEFAULT '[]'::jsonb,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    bbox JSONB NOT NULL DEFAULT '{}'::jsonb,
    status TEXT NOT NULL, -- QUEUED | RUNNING | COMPLETED | FAILED | ACCESS_REQUIRES_CREDENTIALS
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_category TEXT,
    progress_pct INTEGER NOT NULL DEFAULT 0,
    output_uri TEXT,
    output_sha256 TEXT,
    records_ingested INTEGER NOT NULL DEFAULT 0,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at_utc TIMESTAMPTZ,
    completed_at_utc TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_hist_jobs_created
    ON historical_ingestion_jobs (created_at_utc DESC);

CREATE TABLE IF NOT EXISTS historical_climate_series (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    valid_date DATE NOT NULL,
    variable TEXT NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    temporal_class TEXT NOT NULL,
    provisional_status TEXT NOT NULL DEFAULT 'final',
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    job_id TEXT REFERENCES historical_ingestion_jobs(job_id) ON DELETE SET NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, dataset_id, location_key, valid_date, variable)
);

CREATE INDEX IF NOT EXISTS idx_hist_series_lookup
    ON historical_climate_series (location_key, variable, valid_date ASC);

CREATE TABLE IF NOT EXISTS verification_pair_audit (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    observation_provider TEXT NOT NULL,
    location_key TEXT NOT NULL,
    variable TEXT NOT NULL,
    init_time_utc TIMESTAMPTZ NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    forecast_value DOUBLE PRECISION NOT NULL,
    observed_value DOUBLE PRECISION NOT NULL,
    unit TEXT NOT NULL,
    spatial_distance_km DOUBLE PRECISION NOT NULL,
    matching_method TEXT NOT NULL,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, observation_provider, location_key, variable, init_time_utc, valid_time_utc)
);
