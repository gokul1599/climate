# ADR-006: Provider-Abstracted Climate AI Assistant with Typed Read-Only Tools, Mandatory Citations & Authorization Boundaries

- **Status:** Proposed (Phase 7 Execution; Foundations Built Phase 1)
- **Date:** 2026-11-28
- **Related Files:** `dashboard/src/components/ConversationalWeatherExplorer.tsx`, `dashboard/src/utils/locationParser.ts`, `dashboard/src/utils/locationGridMapper.ts`

## Context
MonsoonVerse currently implements a deterministic, zero-network natural-language explorer (`locationParser.ts` recognizing 72 Indian cities + decimal coordinates, mapping them offline to the 32×36 simulation grid). The target platform requires a unified Climate AI Assistant capable of answering complex multi-source questions (model disagreement, monsoon anomalies, crop-stage dry spells, official cyclone warnings) safely, accurately, and without hallucinating numeric meteorological measurements or triggering unauthorized mutations.

## Decision
1. **Two-Tier Grounded Architecture (Preserving Offline Fallback):**
   - Retain the deterministic `locationParser` + `locationGridMapper` engine for zero-latency, offline coordinate & city resolution.
   - Layer an **LLM-abstracted orchestration service** (supporting switchable model providers behind a unified backend client) restricted strictly to **typed, Pydantic-validated domain tools** (`resolve_location`, `get_weather_series`, `get_monsoon_anomaly`, `get_official_warnings`, `get_verification_metrics`, `get_ag_context`, `generate_export_manifest`).
2. **Evidence & Citation Enforcement:**
   - All numeric facts, forecast values, and warning statuses returned to the user must originate verbatim from typed tool payloads (`Citation` records linking provider, dataset version, issue time, and valid time).
   - Missing, stale, or unsupported queries (e.g., plot-level irrigation prescription or unmonitored station extrapolation) trigger programmatic **abstention responses** explaining exact coverage gaps.
3. **Prompt-Injection & Side-Effect Isolation:**
   - External weather bulletins, user documents, and scraped HTML are treated as **untrusted data**, wrapped in strict delimiters, stripped of executable markup, and never granted tool execution privileges.
   - Default tool set is **100% read-only**; any state mutation (creating an alert subscription, modifying saved locations, exporting private user records) requires explicit UI confirmation + RBAC session validation + immutable `audit_logs`.

## Alternatives Considered
- **Unconstrained Chat / Open SQL-Agent:** Rejected due to unacceptable risk of hallucinated meteorological readings, SQL injection/unauthorized deletes, and fabricated emergency guidance.

## Consequences
- **Positive:** Verifiable numeric groundedness, full provider vendor portability, defense-in-depth against prompt injection, offline resilience preserved.
- **Negative:** Requires automated factuality/abstention evaluation harness (`eval`) before Phase 7 launch.
