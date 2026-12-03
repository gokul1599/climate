-- Migration 007 (DOWN): Rollback Phase 6 Climate Data Foundation Schema
-- Provided for documentation and manual rollback only; never executed automatically.

DROP TABLE IF EXISTS verification_pair_audit;
DROP TABLE IF EXISTS historical_climate_series;
DROP TABLE IF EXISTS historical_ingestion_jobs;
DROP TABLE IF EXISTS climate_provider_registry;
