import { describe, expect, it } from 'vitest';
import provenanceSchema from '../contracts/provenance.schema.json';
import { isValidProvenanceMeta } from '../contracts/validateProvenance';
import { TEMPORAL_CLASSES } from '../types/climate';

describe('Canonical ProvenanceMeta Contracts', () => {
  it('matches the Python-exported JSON schema temporal classes', () => {
    const schemaEnum = provenanceSchema.ProvenanceMeta.$defs.TemporalClass.enum;
    expect(TEMPORAL_CLASSES).toEqual(schemaEnum);
    expect(TEMPORAL_CLASSES).toHaveLength(6);
  });

  it('accepts valid UTC provenance envelopes and rejects naive timestamps', () => {
    const valid = {
      schema_version: '1.0',
      provider_id: 'monsoonverse-local',
      dataset_id: 'era5-sample-windows',
      variable: 'tp',
      units: 'mm/day',
      geographic_coverage: {
        region_name: 'India',
        crs: 'EPSG:4326',
        lat_min: 6.0,
        lat_max: 38.0,
        lon_min: 68.0,
        lon_max: 98.0,
      },
      spatial_resolution: '1.0 deg',
      temporal_resolution: 'daily',
      temporal_class: 'scenario',
      reference_time_utc: '2026-11-28T00:00:00Z',
      processing_version: 'local_resnet_v4',
      quality_flags: ['unvalidated_proxy'],
      license_id: 'Research-Eval',
      attribution: 'MonsoonVerse LocalResNet-v4',
      unavailable_fields: ['real_time_obs'],
    };

    expect(isValidProvenanceMeta(valid)).toBe(true);
    expect(
      isValidProvenanceMeta({
        ...valid,
        reference_time_utc: '2026-11-28T00:00:00',
      }),
    ).toBe(false);
    expect(
      isValidProvenanceMeta({
        ...valid,
        temporal_class: 'future_magic',
      }),
    ).toBe(false);
  });
});
