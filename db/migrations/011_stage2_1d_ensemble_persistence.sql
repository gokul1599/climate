-- Stage 2.1D: Additive Ensemble Member, Summary, Probability & Verification Lifecycle Persistence
-- Preserves all existing forecast_point_series, forecast_runs, and weather_observations records.

CREATE TABLE IF NOT EXISTS ensemble_member_forecasts (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    model_version TEXT NOT NULL,
    stream TEXT NOT NULL DEFAULT 'enfo',
    forecast_type TEXT NOT NULL DEFAULT 'pf',
    init_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    member_number INTEGER NOT NULL,
    member_type TEXT NOT NULL DEFAULT 'perturbed',
    station_id TEXT NOT NULL,
    location_key TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    grid_lat DOUBLE PRECISION,
    grid_lon DOUBLE PRECISION,
    grid_distance_km DOUBLE PRECISION,
    spatial_method TEXT NOT NULL DEFAULT 'nearest_grid_point',
    variable TEXT NOT NULL,
    source_param TEXT NOT NULL,
    value DOUBLE PRECISION,
    native_value DOUBLE PRECISION,
    native_unit TEXT NOT NULL,
    unit TEXT NOT NULL,
    step_type TEXT NOT NULL,
    accumulation_start_step INTEGER,
    accumulation_end_step INTEGER,
    accumulation_hours INTEGER,
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    artifact_uri TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    decoder_version TEXT NOT NULL DEFAULT 'eccodes-2.45.0',
    processing_version TEXT NOT NULL DEFAULT 'stage2.1d-v1',
    retrieved_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    persisted_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, init_time_utc, lead_hours, station_id, variable, member_number, member_type)
);

CREATE TABLE IF NOT EXISTS ensemble_forecast_summaries (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    stream TEXT NOT NULL DEFAULT 'enfo',
    init_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    location_key TEXT NOT NULL,
    station_id TEXT NOT NULL,
    variable TEXT NOT NULL,
    unit TEXT NOT NULL,
    accumulation_hours INTEGER,
    member_count_expected INTEGER NOT NULL,
    member_count_valid INTEGER NOT NULL,
    missing_member_count INTEGER NOT NULL,
    data_completeness_pct DOUBLE PRECISION NOT NULL,
    status TEXT NOT NULL,
    mean_value DOUBLE PRECISION,
    median_value DOUBLE PRECISION,
    std_dev DOUBLE PRECISION,
    spread DOUBLE PRECISION,
    iqr DOUBLE PRECISION,
    min_value DOUBLE PRECISION,
    max_value DOUBLE PRECISION,
    p10 DOUBLE PRECISION,
    p25 DOUBLE PRECISION,
    p50 DOUBLE PRECISION,
    p75 DOUBLE PRECISION,
    p90 DOUBLE PRECISION,
    quantile_method TEXT NOT NULL DEFAULT 'linear_hyndman_fan_type7',
    std_method TEXT NOT NULL DEFAULT 'sample_ddof_1',
    artifact_uri TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    processing_version TEXT NOT NULL DEFAULT 'stage2.1d-v1',
    persisted_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, variable)
);

CREATE TABLE IF NOT EXISTS ensemble_threshold_probabilities (
    id BIGSERIAL PRIMARY KEY,
    job_id TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    init_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    location_key TEXT NOT NULL,
    station_id TEXT NOT NULL,
    variable TEXT NOT NULL,
    event_id TEXT NOT NULL,
    event_definition TEXT NOT NULL,
    threshold DOUBLE PRECISION NOT NULL,
    unit TEXT NOT NULL,
    accumulation_hours INTEGER,
    probability DOUBLE PRECISION,
    exceeding_members INTEGER NOT NULL DEFAULT 0,
    member_count_expected INTEGER NOT NULL,
    member_count_valid INTEGER NOT NULL,
    status TEXT NOT NULL,
    calculation_method TEXT NOT NULL DEFAULT 'empirical_ensemble_frequency',
    calibration_version TEXT NOT NULL DEFAULT 'uncalibrated_raw_ensemble',
    artifact_uri TEXT NOT NULL,
    artifact_sha256 TEXT NOT NULL,
    processing_version TEXT NOT NULL DEFAULT 'stage2.1d-v1',
    persisted_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, event_id, threshold)
);

CREATE TABLE IF NOT EXISTS ensemble_verification_records (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    model_id TEXT NOT NULL,
    init_time_utc TIMESTAMPTZ NOT NULL,
    lead_hours INTEGER NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    location_key TEXT NOT NULL,
    station_id TEXT NOT NULL,
    variable TEXT NOT NULL,
    event_id TEXT NOT NULL,
    threshold DOUBLE PRECISION,
    unit TEXT NOT NULL,
    lifecycle_state TEXT NOT NULL,
    forecast_probability DOUBLE PRECISION,
    ensemble_mean DOUBLE PRECISION,
    ensemble_spread DOUBLE PRECISION,
    member_count_valid INTEGER NOT NULL DEFAULT 0,
    observed_value DOUBLE PRECISION,
    observed_event INTEGER,
    observation_source TEXT,
    observation_time_utc TIMESTAMPTZ,
    brier_score DOUBLE PRECISION,
    crps DOUBLE PRECISION,
    exclusion_reason TEXT,
    verified_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (provider_id, model_id, init_time_utc, lead_hours, location_key, variable, event_id)
);

CREATE INDEX IF NOT EXISTS idx_ens_members_lookup
    ON ensemble_member_forecasts (model_id, init_time_utc DESC, valid_time_utc, variable, location_key, member_number);

CREATE INDEX IF NOT EXISTS idx_ens_summaries_lookup
    ON ensemble_forecast_summaries (model_id, init_time_utc DESC, valid_time_utc, variable, location_key);

CREATE INDEX IF NOT EXISTS idx_ens_probs_lookup
    ON ensemble_threshold_probabilities (model_id, init_time_utc DESC, valid_time_utc, event_id, location_key);

CREATE INDEX IF NOT EXISTS idx_ens_verif_lookup
    ON ensemble_verification_records (model_id, lifecycle_state, valid_time_utc DESC, variable, location_key);


DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'monsoonverse_app') THEN
        GRANT SELECT, INSERT, UPDATE, DELETE ON
            ensemble_member_forecasts, ensemble_forecast_summaries,
            ensemble_threshold_probabilities, ensemble_verification_records
        TO monsoonverse_app;
        GRANT USAGE, SELECT ON SEQUENCE
            ensemble_member_forecasts_id_seq, ensemble_forecast_summaries_id_seq,
            ensemble_threshold_probabilities_id_seq, ensemble_verification_records_id_seq
        TO monsoonverse_app;
    END IF;
END $$;
