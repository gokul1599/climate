"""Generate TypeScript definitions and JSON Schema directly from backend/contracts.py."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.contracts import CoverageBounds, ProvenanceMeta, QualityFlag, TemporalClass


def render_typescript() -> str:
    temporal_union = " | ".join(f"'{m.value}'" for m in TemporalClass)
    quality_union = " | ".join(f"'{m.value}'" for m in QualityFlag)
    lines = [
        "/* AUTO-GENERATED FROM backend/contracts.py via scripts/export_contract_types.py — DO NOT EDIT MANUALLY */",
        "",
        f"export type TemporalClass = {temporal_union};",
        "",
        f"export type QualityFlag = {quality_union};",
        "",
        "export interface CoverageBounds {",
        "  region_name: string;",
        "  crs: string;",
        "  lat_min: number;",
        "  lat_max: number;",
        "  lon_min: number;",
        "  lon_max: number;",
        "  [key: string]: unknown;",
        "}",
        "",
        "export interface ProvenanceMeta {",
        "  schema_version: '1.0';",
        "  provider_id: string;",
        "  dataset_id: string;",
        "  variable: string;",
        "  units: string;",
        "  geographic_coverage: CoverageBounds | string;",
        "  spatial_resolution: string;",
        "  temporal_resolution: string;",
        "  temporal_class: TemporalClass;",
        "  reference_time_utc?: string | null;",
        "  valid_from_utc?: string | null;",
        "  valid_to_utc?: string | null;",
        "  ingested_at_utc?: string | null;",
        "  source_timezone?: string | null;",
        "  source_timestamp_raw?: string | null;",
        "  processing_version: string;",
        "  quality_flags: QualityFlag[];",
        "  license_id: string;",
        "  attribution: string;",
        "  source_record_id?: string | null;",
        "  unavailable_fields: string[];",
        "  limitations?: string | null;",
        "  [key: string]: unknown;",
        "}",
        "",
        "export const TEMPORAL_CLASSES: readonly TemporalClass[] = [",
        *[f"  '{m.value}'," for m in TemporalClass],
        "];",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    ts_out = ROOT_DIR / "dashboard" / "src" / "types" / "contracts.generated.ts"
    schema_out = ROOT_DIR / "dashboard" / "src" / "contracts" / "provenance.schema.json"
    schema_out.parent.mkdir(parents=True, exist_ok=True)

    ts_out.write_text(render_typescript(), encoding="utf-8")
    schema_payload = {
        "ProvenanceMeta": ProvenanceMeta.model_json_schema(),
        "CoverageBounds": CoverageBounds.model_json_schema(),
    }
    schema_out.write_text(json.dumps(schema_payload, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {ts_out.relative_to(ROOT_DIR)} and {schema_out.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    main()
