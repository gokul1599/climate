"""IMD Agricultural Meteorology Division (Agromet / AAS) Adapter.

Official resources:
- https://imdagrimet.gov.in/
- https://api.imd.gov.in/public/api_reference.html

Preserves verbatim official advisory text, regional language, institution attribution,
and district/block validity without rewriting official recommendations.
"""
from __future__ import annotations

import os
from datetime import datetime, timezone
from typing import Any

from backend.contracts import INDIA_DOMAIN_BOUNDS, ProvenanceMeta, QualityFlag, TemporalClass
from backend.monsoon_contracts import ScientificClassification
from backend.phase4_contracts import AgrometAdvisoryRecord


class IMDAgrometAdapter:
    """Typed IMD Agromet Advisory Service (AAS) adapter."""

    provider_id = "imd-agromet"

    def has_credentials(self) -> bool:
        return bool(os.getenv("IMD_API_KEY", "").strip() and os.getenv("IMD_JWT_TOKEN", "").strip())

    def parse_advisories(self, rows: list[dict[str, Any]]) -> list[AgrometAdvisoryRecord]:
        now_utc = datetime.now(timezone.utc)
        out: list[AgrometAdvisoryRecord] = []
        for r in rows:
            issued = datetime.fromisoformat(str(r["issued_at_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            v_from = datetime.fromisoformat(str(r["valid_from_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            v_to = datetime.fromisoformat(str(r["valid_to_utc"]).replace("Z", "+00:00")).astimezone(timezone.utc)
            out.append(
                AgrometAdvisoryRecord(
                    advisory_id=str(r["advisory_id"]),
                    classification=ScientificClassification.OFFICIAL_SOURCE,
                    is_official_imd=True,
                    institution=str(r.get("institution") or "IMD Agromet Advisory Service (AAS)"),
                    issued_at_utc=issued,
                    valid_from_utc=v_from,
                    valid_to_utc=v_to,
                    state=str(r["state"]),
                    district=str(r["district"]),
                    block=r.get("block"),
                    crop=r.get("crop"),
                    language=str(r.get("language") or "en"),
                    original_text=str(r["original_text"]),
                    recommendations=list(r.get("recommendations") or []),
                    source_url=r.get("source_url") or "https://imdagrimet.gov.in/",
                    provenance=ProvenanceMeta(
                        schema_version="1.0",
                        provider_id=self.provider_id,
                        dataset_id="imd-aas-bulletin",
                        variable="agromet_advisory",
                        units="index",
                        geographic_coverage=INDIA_DOMAIN_BOUNDS,
                        spatial_resolution="district",
                        temporal_resolution="bi-weekly",
                        temporal_class=TemporalClass.FORECAST,
                        reference_time_utc=issued,
                        valid_from_utc=v_from,
                        valid_to_utc=v_to,
                        ingested_at_utc=now_utc,
                        processing_version="phase4-agromet-1.0",
                        quality_flags=[QualityFlag.VALID],
                        license_id="IMD-Portal-Terms",
                        attribution="India Meteorological Department (IMD) Agromet Advisory Service",
                    ),
                )
            )
        return sorted(out, key=lambda x: x.issued_at_utc, reverse=True)
