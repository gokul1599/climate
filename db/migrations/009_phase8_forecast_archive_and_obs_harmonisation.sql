-- Phase 8: Operational Forecast Archival, Observation Harmonisation & Automated Verification
-- Strictly additive to Phases 2-7; reuses forecast_runs, weather_observations, and verification_experiments.

ALTER TABLE weather_observations
    ADD COLUMN IF NOT EXISTS mflag TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS qflag TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS sflag TEXT DEFAULT '',
    ADD COLUMN IF NOT EXISTS reporting_interval TEXT DEFAULT 'UNKNOWN_REPORTING_INTERVAL',
    ADD COLUMN IF NOT EXISTS maturity_status TEXT DEFAULT 'PROVISIONAL',
    ADD COLUMN IF NOT EXISTS provider_version TEXT DEFAULT 'ghcn-daily-v3',
    ADD COLUMN IF NOT EXISTS retrieved_at_utc TIMESTAMPTZ DEFAULT NOW();

CREATE TABLE IF NOT EXISTS forecast_point_series (
    id BIGSERIAL PRIMARY KEY,
    run_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    cycle_label TEXT NOT NULL,
    init_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    valid_interval_start_utc TIMESTAMPTZ,
    valid_interval_end_utc TIMESTAMPTZ,
    accumulation_hours INTEGER,
    temporal_aggregation TEXT NOT NULL DEFAULT 'instantaneous',
    station_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    station_lat DOUBLE PRECISION NOT NULL,
    station_lon DOUBLE PRECISION NOT NULL,
    grid_lat DOUBLE PRECISION NOT NULL,
    grid_lon DOUBLE PRECISION NOT NULL,
    grid_distance_km DOUBLE PRECISION NOT NULL,
    spatial_method TEXT NOT NULL,
    variable TEXT NOT NULL,
    source_param TEXT NOT NULL,
    value DOUBLE PRECISION,
    native_value DOUBLE PRECISION,
    native_unit TEXT NOT NULL,
    unit TEXT NOT NULL,
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    ingested_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable)
);

CREATE TABLE IF NOT EXISTS forecast_ingestion_jobs (
    job_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    init_time_utc TIMESTAMPTZ NOT NULL,
    cycle_label TEXT NOT NULL,
    status TEXT NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    error_category TEXT,
    error_detail TEXT,
    steps_requested INTEGER NOT NULL DEFAULT 0,
    steps_completed INTEGER NOT NULL DEFAULT 0,
    points_persisted INTEGER NOT NULL DEFAULT 0,
    artifact_uri TEXT,
    artifact_sha256 TEXT,
    started_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at_utc TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS observation_revisions (
    revision_id TEXT PRIMARY KEY,
    provider_id TEXT NOT NULL,
    station_id TEXT NOT NULL,
    observed_at_utc TIMESTAMPTZ NOT NULL,
    variable TEXT NOT NULL,
    previous_value DOUBLE PRECISION,
    new_value DOUBLE PRECISION,
    mflag TEXT DEFAULT '',
    qflag TEXT DEFAULT '',
    sflag TEXT DEFAULT '',
    reporting_interval TEXT NOT NULL,
    maturity_status TEXT NOT NULL,
    provider_version TEXT NOT NULL,
    recorded_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_fcst_point_loc_var_valid
    ON forecast_point_series (location_key, variable, valid_time_utc DESC);

CREATE INDEX IF NOT EXISTS idx_fcst_point_model_init_lead
    ON forecast_point_series (model_id, init_time_utc DESC, lead_hours);

CREATE INDEX IF NOT EXISTS idx_fcst_jobs_provider_init
    ON forecast_ingestion_jobs (provider_id, init_time_utc DESC);
