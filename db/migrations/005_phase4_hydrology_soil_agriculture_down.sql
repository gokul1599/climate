-- Migration 005 (DOWN): Rollback Phase 4 Hydrology, Soil Moisture & Agriculture Schema

DROP TABLE IF EXISTS farmer_farm_profiles;
DROP TABLE IF EXISTS agromet_advisories;
DROP TABLE IF EXISTS soil_moisture_samples;
DROP TABLE IF EXISTS hydro_reservoir_observations;
DROP TABLE IF EXISTS hydro_reservoirs;
DROP TABLE IF EXISTS hydro_observations;
DROP TABLE IF EXISTS hydro_stations;
