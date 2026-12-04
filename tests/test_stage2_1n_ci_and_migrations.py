"""Stage 2.1N CI supply-chain hardening & migration inventory tests."""
from __future__ import annotations

import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CI_PATH = ROOT / ".github" / "workflows" / "ci.yml"
MIG_DIR = ROOT / "db" / "migrations"

_USES_RE = re.compile(r"^\s*(?:-\s*)?uses:\s*([^\s#]+)", re.MULTILINE)
_SHA_PIN_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")


def test_ci_workflow_actions_are_sha_pinned_and_least_privilege():
    raw = CI_PATH.read_text(encoding="utf-8")
    assert "permissions:\n  contents: read" in raw
    assert "\n  pull_request:" in raw
    assert "\n  push:" in raw
    assert "name: Backend & Contract Verification" in raw
    assert "name: Frontend Typecheck, Unit Tests & Production Build" in raw
    assert "name: Database Migration Validation" in raw

    uses_list = _USES_RE.findall(raw)
    assert len(uses_list) >= 5
    for uses in uses_list:
        assert _SHA_PIN_RE.match(uses), f"Action not 40-char SHA pinned: {uses}"


def test_ci_migration_job_uses_ephemeral_pg18_without_neon_secrets():
    raw = CI_PATH.read_text(encoding="utf-8")
    assert "image: postgres:18" in raw
    assert "secrets." not in raw
    assert "neon.tech" not in raw.lower()
    assert "ON_ERROR_STOP=1" in raw
    assert "011_stage2_1d_ensemble_persistence.sql" in raw
    assert "012_stage2_2b_climatology_pipeline.sql" in raw
    assert "*_down.sql" in raw


def test_migration_inventory_counts_match_23_files():
    all_sql = sorted(p.name for p in MIG_DIR.glob("*.sql"))
    up_sql = [n for n in all_sql if not n.endswith("_down.sql")]
    down_sql = [n for n in all_sql if n.endswith("_down.sql")]
    assert len(all_sql) == 23
    assert len(up_sql) == 13
    assert len(down_sql) == 10
