-- Migration 005 (UP): Phase 4 Hydrology, Soil Moisture & Agricultural Intelligence Schema
-- Includes strict PostgreSQL RLS isolation on private farmer_farm_profiles.

CREATE TABLE IF NOT EXISTS hydro_stations (
    station_id TEXT PRIMARY KEY,
    station_name TEXT NOT NULL,
    river TEXT NOT NULL,
    tributary TEXT,
    sub_basin TEXT,
    major_basin TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    agency TEXT NOT NULL DEFAULT 'CWC',
    datum_name TEXT,
    gauge_zero_m_msl DOUBLE PRECISION,
    official_danger_level_m DOUBLE PRECISION,
    official_warning_level_m DOUBLE PRECISION,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS hydro_observations (
    id BIGSERIAL PRIMARY KEY,
    station_id TEXT NOT NULL REFERENCES hydro_stations(station_id) ON DELETE CASCADE,
    observed_at_utc TIMESTAMPTZ NOT NULL,
    variable TEXT NOT NULL, -- river_level_m | discharge_m3_s
    value DOUBLE PRECISION,
    unit TEXT NOT NULL,
    collection_method TEXT NOT NULL,
    quality_flag TEXT NOT NULL DEFAULT 'valid',
    classification TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (station_id, observed_at_utc, variable, provider_id)
);

CREATE TABLE IF NOT EXISTS hydro_reservoirs (
    reservoir_id TEXT PRIMARY KEY,
    reservoir_name TEXT NOT NULL,
    river_basin TEXT NOT NULL,
    state TEXT NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    full_capacity_bcm DOUBLE PRECISION,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS hydro_reservoir_observations (
    id BIGSERIAL PRIMARY KEY,
    reservoir_id TEXT NOT NULL REFERENCES hydro_reservoirs(reservoir_id) ON DELETE CASCADE,
    observed_at_utc TIMESTAMPTZ NOT NULL,
    water_level_m DOUBLE PRECISION,
    live_storage_bcm DOUBLE PRECISION,
    pct_of_capacity DOUBLE PRECISION,
    collection_method TEXT NOT NULL DEFAULT 'manual_daily',
    classification TEXT NOT NULL,
    provider_id TEXT NOT NULL,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (reservoir_id, observed_at_utc, provider_id)
);

CREATE TABLE IF NOT EXISTS soil_moisture_samples (
    id BIGSERIAL PRIMARY KEY,
    provider_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    product_type TEXT NOT NULL,
    temporal_class TEXT NOT NULL,
    valid_time_utc TIMESTAMPTZ NOT NULL,
    lat DOUBLE PRECISION NOT NULL,
    lon DOUBLE PRECISION NOT NULL,
    depth_interval_cm TEXT NOT NULL,
    is_root_zone BOOLEAN NOT NULL DEFAULT FALSE,
    volumetric_water_m3_m3 DOUBLE PRECISION,
    retrieval_qual_flag INTEGER,
    surface_flags JSONB NOT NULL DEFAULT '[]'::jsonb,
    quality_acceptable BOOLEAN NOT NULL DEFAULT TRUE,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (provider_id, product_id, valid_time_utc, lat, lon, depth_interval_cm)
);

CREATE TABLE IF NOT EXISTS agromet_advisories (
    id BIGSERIAL PRIMARY KEY,
    advisory_id TEXT NOT NULL,
    classification TEXT NOT NULL,
    is_official_imd BOOLEAN NOT NULL DEFAULT FALSE,
    institution TEXT NOT NULL,
    issued_at_utc TIMESTAMPTZ NOT NULL,
    valid_from_utc TIMESTAMPTZ NOT NULL,
    valid_to_utc TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL,
    district TEXT NOT NULL,
    block TEXT,
    crop TEXT,
    language TEXT NOT NULL DEFAULT 'en',
    original_text TEXT NOT NULL,
    recommendations JSONB NOT NULL DEFAULT '[]'::jsonb,
    provenance JSONB NOT NULL DEFAULT '{}'::jsonb,
    UNIQUE (advisory_id, issued_at_utc, state, district)
);

CREATE TABLE IF NOT EXISTS farmer_farm_profiles (
    profile_id TEXT PRIMARY KEY,
    owner_user_id TEXT NOT NULL,
    farm_alias TEXT NOT NULL,
    state TEXT NOT NULL,
    district TEXT NOT NULL,
    block TEXT,
    crop_id TEXT NOT NULL,
    variety TEXT,
    sowing_date DATE,
    cultivation_method TEXT NOT NULL DEFAULT 'rainfed',
    irrigation_type TEXT NOT NULL DEFAULT 'none',
    area_hectares DOUBLE PRECISION,
    consent_given BOOLEAN NOT NULL DEFAULT FALSE,
    consent_recorded_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at_utc TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE farmer_farm_profiles ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS farmer_profiles_owner_isolation ON farmer_farm_profiles;
CREATE POLICY farmer_profiles_owner_isolation
    ON farmer_farm_profiles
    USING (owner_user_id = current_setting('app.current_user_id', true))
    WITH CHECK (owner_user_id = current_setting('app.current_user_id', true));
