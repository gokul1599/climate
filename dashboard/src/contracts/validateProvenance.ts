import { ProvenanceMeta, QualityFlag, TEMPORAL_CLASSES, TemporalClass } from '../types/contracts.generated';

const VALID_QUALITY_FLAGS = new Set<QualityFlag>([
  'valid',
  'preliminary',
  'stale',
  'interpolated',
  'missing',
  'unvalidated_proxy',
  'degraded_provider',
]);

const VALID_TEMPORAL_CLASSES = new Set<TemporalClass>(TEMPORAL_CLASSES);

function isIsoWithUtcOrOffset(value: unknown): value is string {
  if (typeof value !== 'string' || !value.trim()) {
    return false;
  }
  return /(Z|[+-]\d{2}:\d{2})$/.test(value.trim()) && !Number.isNaN(Date.parse(value));
}

export function isValidProvenanceMeta(value: unknown): value is ProvenanceMeta {
  if (!value || typeof value !== 'object') {
    return false;
  }
  const obj = value as Record<string, unknown>;
  if (obj.schema_version !== '1.0') return false;
  if (typeof obj.provider_id !== 'string' || !obj.provider_id.trim()) return false;
  if (typeof obj.dataset_id !== 'string' || !obj.dataset_id.trim()) return false;
  if (typeof obj.variable !== 'string' || !obj.variable.trim()) return false;
  if (typeof obj.units !== 'string' || !obj.units.trim()) return false;
  if (typeof obj.spatial_resolution !== 'string' || !obj.spatial_resolution.trim()) return false;
  if (typeof obj.temporal_resolution !== 'string' || !obj.temporal_resolution.trim()) return false;
  if (typeof obj.processing_version !== 'string' || !obj.processing_version.trim()) return false;
  if (typeof obj.license_id !== 'string' || !obj.license_id.trim()) return false;
  if (typeof obj.attribution !== 'string' || !obj.attribution.trim()) return false;

  if (
    typeof obj.temporal_class !== 'string' ||
    !VALID_TEMPORAL_CLASSES.has(obj.temporal_class as TemporalClass)
  ) {
    return false;
  }

  if (!Array.isArray(obj.quality_flags) || obj.quality_flags.length === 0) {
    return false;
  }
  for (const flag of obj.quality_flags) {
    if (typeof flag !== 'string' || !VALID_QUALITY_FLAGS.has(flag as QualityFlag)) {
      return false;
    }
  }

  for (const tsKey of ['reference_time_utc', 'valid_from_utc', 'valid_to_utc', 'ingested_at_utc']) {
    if (obj[tsKey] !== undefined && obj[tsKey] !== null && !isIsoWithUtcOrOffset(obj[tsKey])) {
      return false;
    }
  }

  return true;
}
