-- Migration 006 (DOWN): Rollback Phase 5 Earth Twin, Ocean, AQ, Nowcasting & Exposure Schema

DROP TABLE IF EXISTS exposure_intersection_results;
DROP TABLE IF EXISTS exposure_dataset_registry;
DROP TABLE IF EXISTS fire_detection_events;
DROP TABLE IF EXISTS lightning_events;
DROP TABLE IF EXISTS air_quality_measurements;
DROP TABLE IF EXISTS air_quality_stations;
DROP TABLE IF EXISTS marine_warning_records;
DROP TABLE IF EXISTS ocean_product_metadata;
DROP TABLE IF EXISTS map_layer_registry;
