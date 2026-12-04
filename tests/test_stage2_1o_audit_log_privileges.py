"""Stage 2.1O audit-log append-only remediation & CI PostgreSQL security tests."""
from __future__ import annotations

from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MIG_013 = ROOT / "db" / "migrations" / "013_auth_audit_logs_append_only_privileges.sql"
CI_PATH = ROOT / ".github" / "workflows" / "ci.yml"


def test_migration_013_exists_and_is_forward_only():
    assert MIG_013.is_file()
    down_013 = ROOT / "db" / "migrations" / "013_auth_audit_logs_append_only_privileges_down.sql"
    assert not down_013.exists(), "013 must remain forward-only with no insecure down migration"
    sql = MIG_013.read_text(encoding="utf-8")
    assert "REVOKE UPDATE, DELETE, TRUNCATE, REFERENCES, TRIGGER ON TABLE public.auth_audit_logs FROM monsoonverse_app" in sql
    assert "GRANT INSERT, SELECT ON TABLE public.auth_audit_logs TO monsoonverse_app" in sql
    assert "GRANT USAGE, SELECT ON SEQUENCE public.auth_audit_logs_id_seq TO monsoonverse_app" in sql


def test_ci_validates_013_and_effective_audit_log_privileges():
    raw = CI_PATH.read_text(encoding="utf-8")
    assert "013_auth_audit_logs_append_only_privileges.sql" in raw
    assert "has_table_privilege('monsoonverse_app', 'public.auth_audit_logs', 'UPDATE')" in raw
    assert "has_table_privilege('monsoonverse_app', 'public.auth_audit_logs', 'DELETE')" in raw
    assert "SET ROLE monsoonverse_app;" in raw
    assert "WHEN insufficient_privilege THEN" in raw
