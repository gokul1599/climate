-- Stage 2.2B: 30-Year Historical Climatology Pipeline (1991-2020)
-- Additive tables for resumable yearly chunk manifests, WMO-gated monthly aggregates,
-- and 1991-2020 monthly / seasonal / annual climatological normals.

CREATE TABLE IF NOT EXISTS historical_chunk_manifest (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    location_key TEXT NOT NULL,
    chunk_year INTEGER NOT NULL,
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    variables_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    artifact_uri TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    artifact_bytes BIGINT NOT NULL DEFAULT 0,
    sha256_verified BOOLEAN NOT NULL DEFAULT FALSE,
    hourly_rows INTEGER NOT NULL DEFAULT 0,
    daily_rows_persisted INTEGER NOT NULL DEFAULT 0,
    completeness_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL,
    error_message TEXT,
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    verified_at_utc TIMESTAMPTZ,
    UNIQUE (provider_id, dataset_id, location_key, chunk_year)
);

CREATE TABLE IF NOT EXISTS historical_monthly_aggregates (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    year INTEGER NOT NULL,
    month INTEGER NOT NULL,
    variable TEXT NOT NULL,
    unit TEXT NOT NULL,
    aggregation_method TEXT NOT NULL,
    monthly_value DOUBLE PRECISION,
    valid_days INTEGER NOT NULL,
    expected_days INTEGER NOT NULL,
    completeness_pct DOUBLE PRECISION NOT NULL,
    is_complete BOOLEAN NOT NULL,
    qc_flag TEXT NOT NULL,
    computed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, dataset_id, location_key, year, month, variable)
);

CREATE TABLE IF NOT EXISTS historical_climatology_normals (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    baseline_start_year INTEGER NOT NULL DEFAULT 1991,
    baseline_end_year INTEGER NOT NULL DEFAULT 2020,
    period_type TEXT NOT NULL,
    period_code TEXT NOT NULL,
    variable TEXT NOT NULL,
    unit TEXT NOT NULL,
    normal_mean DOUBLE PRECISION,
    normal_std DOUBLE PRECISION,
    normal_min DOUBLE PRECISION,
    normal_max DOUBLE PRECISION,
    normal_p10 DOUBLE PRECISION,
    normal_p50 DOUBLE PRECISION,
    normal_p90 DOUBLE PRECISION,
    valid_years INTEGER NOT NULL,
    expected_years INTEGER NOT NULL DEFAULT 30,
    completeness_pct DOUBLE PRECISION NOT NULL,
    is_valid_normal BOOLEAN NOT NULL,
    qc_flag TEXT NOT NULL,
    wmo_standard TEXT NOT NULL DEFAULT 'WMO_NO_1203_1991_2020',
    computed_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, dataset_id, location_key, baseline_start_year, baseline_end_year, period_type, period_code, variable)
);

CREATE INDEX IF NOT EXISTS idx_hist_chunk_manifest_lookup
    ON historical_chunk_manifest (dataset_id, location_key, chunk_year);

CREATE INDEX IF NOT EXISTS idx_hist_monthly_lookup
    ON historical_monthly_aggregates (dataset_id, location_key, variable, year, month);

CREATE INDEX IF NOT EXISTS idx_hist_normals_lookup
    ON historical_climatology_normals (dataset_id, location_key, period_type, period_code, variable);

DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON
            historical_chunk_manifest,
            historical_monthly_aggregates,
            historical_climatology_normals
        TO monsoonverse_app;
        GRANT USAGE, SELECT ON SEQUENCE
            historical_chunk_manifest_id_seq,
            historical_monthly_aggregates_id_seq,
            historical_climatology_normals_id_seq
        TO monsoonverse_app;
    END IF;
END $$;
