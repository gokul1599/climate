-- Migration 003 (DOWN / Rollback): Remove Phase 2 operational weather & trust tables cleanly
DROP TABLE IF EXISTS verification_runs;
DROP TABLE IF EXISTS provider_health_log;
DROP TABLE IF EXISTS weather_warnings;
DROP TABLE IF EXISTS weather_observations;
DROP TABLE IF EXISTS forecast_points;
DROP TABLE IF EXISTS forecast_runs;
DROP TABLE IF EXISTS weather_locations;
