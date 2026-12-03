-- Migration 004 (DOWN): Rollback Phase 3 Monsoon & Extreme Event Intelligence Schema

DROP TABLE IF EXISTS monsoon_ai_evidence_packages;
DROP TABLE IF EXISTS cyclone_tracks;
DROP TABLE IF EXISTS hazard_event_history;
DROP TABLE IF EXISTS hazard_events;
DROP TABLE IF EXISTS atmospheric_indicators;
DROP TABLE IF EXISTS rainfall_aggregates;
DROP TABLE IF EXISTS rainfall_climatology;
DROP TABLE IF EXISTS monsoon_bulletins;
