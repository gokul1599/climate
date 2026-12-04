-- Migration 003 (UP): Phase 2 Operational Weather Intelligence & Forecast Trust Center Schema
-- Compact metadata, deduplicated point snapshots, observations, warnings, health & verification metrics.
-- Gridded GRIB2 / Zarr / NetCDF arrays stay in Object Storage referenced via artifact_uri & artifact_sha256.

CREATE TABLE IF NOT EXISTS weather_locations (
    location_key TEXT PRIMARY KEY,
    canonical_name TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT DEFAULT '',
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    timezone_name TEXT NOT NULL DEFAULT 'Asia/Kolkata',
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS forecast_runs (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_version TEXT NOT NULL DEFAULT '1.0',
    init_time_utc TIMESTAMPTZ NOT NULL,
    cycle_label TEXT NOT NULL,
    spatial_resolution TEXT NOT NULL,
    artifact_uri TEXT,
    artifact_sha256 TEXT,
    status TEXT NOT NULL DEFAULT 'completed',
    ingested_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, model_id, init_time_utc, model_version)
);

CREATE INDEX IF NOT EXISTS idx_forecast_runs_provider_init
    ON forecast_runs (provider_id, model_id, init_time_utc DESC);

CREATE TABLE IF NOT EXISTS forecast_points (
    id BIGSERIAL PRIMARY KEY,
    run_id BIGINT NOT NULL REFERENCES forecast_runs(id) ON DELETE CASCADE,
    location_key TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    variable TEXT NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    original_value DOUBLE PRECISION,
    original_unit TEXT,
    accumulation_hours INTEGER,
    temporal_class TEXT NOT NULL DEFAULT 'forecast',
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (run_id, location_key, valid_time_utc, variable, accumulation_hours)
);

CREATE INDEX IF NOT EXISTS idx_forecast_points_lookup
    ON forecast_points (location_key, variable, valid_time_utc ASC);

CREATE TABLE IF NOT EXISTS weather_observations (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    station_id TEXT NOT NULL,
    location_key TEXT,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    observed_at_utc TIMESTAMPTZ NOT NULL,
    variable TEXT NOT NULL,
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    original_value DOUBLE PRECISION,
    original_unit TEXT,
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    temporal_class TEXT NOT NULL DEFAULT 'observation',
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, station_id, observed_at_utc, variable)
);

CREATE INDEX IF NOT EXISTS idx_weather_observations_loc_time
    ON weather_observations (location_key, variable, observed_at_utc DESC);

CREATE TABLE IF NOT EXISTS weather_warnings (
    id BIGSERIAL PRIMARY KEY,
    warning_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    issuer TEXT NOT NULL,
    severity TEXT NOT NULL,
    kind TEXT NOT NULL,
    region_name TEXT NOT NULL,
    district_name TEXT,
    headline TEXT NOT NULL,
    original_text TEXT NOT NULL,
    issued_at_utc TIMESTAMPTZ NOT NULL,
    valid_from_utc TIMESTAMPTZ NOT NULL,
    valid_to_utc TIMESTAMPTZ NOT NULL,
    source_url TEXT,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, warning_id, issued_at_utc)
);

CREATE INDEX IF NOT EXISTS idx_weather_warnings_district_valid
    ON weather_warnings (district_name, valid_to_utc DESC);

CREATE TABLE IF NOT EXISTS provider_health_log (
    provider_id TEXT PRIMARY KEY,
    state TEXT NOT NULL,
    last_success_at_utc TIMESTAMPTZ,
    last_failure_at_utc TIMESTAMPTZ,
    last_data_at_utc TIMESTAMPTZ,
    latency_ms DOUBLE PRECISION,
    error_category TEXT,
    retry_count INTEGER NOT NULL DEFAULT 0,
    detail TEXT DEFAULT '',
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS verification_runs (
    id BIGSERIAL PRIMARY KEY,
    computed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    observation_provider TEXT,
    location_key TEXT NOT NULL,
    variable TEXT NOT NULL,
    lead_hours INTEGER,
    threshold_mm DOUBLE PRECISION,
    matched_samples INTEGER NOT NULL DEFAULT 0,
    missing_rate DOUBLE PRECISION,
    status TEXT NOT NULL,
    metrics JSONB NOT NULL DEFAULT '{}'::jsonb
);

-- Least-privilege runtime grants to dedicated role monsoonverse_app (NOBYPASSRLS, non-owner)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN
        GRANT SELECT, INSERT, UPDATE ON TABLE
            weather_locations, forecast_runs, forecast_points,
            weather_observations, weather_warnings, provider_health_log, verification_runs
        TO monsoonverse_app;
        GRANT USAGE, SELECT ON SEQUENCE
            forecast_runs_id_seq, forecast_points_id_seq,
            weather_observations_id_seq, weather_warnings_id_seq, verification_runs_id_seq
        TO monsoonverse_app;
        GRANT SELECT, INSERT, UPDATE ON TABLE provider_registry TO monsoonverse_app;
    END IF;
END
$$;
