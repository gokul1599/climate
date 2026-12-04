"""Stage 2.1J security tests: GitHub Actions main-branch guard, secret scoping, and trigger/ref matrix."""
from __future__ import annotations

import re
from pathlib import Path


WORKFLOW_PATH = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "monsoonverse-forecast-ingestion.yml"


def _evaluate_job_guard(event_name: str, ref: str) -> bool:
    """Mirror the exact job-level `if:` condition in monsoonverse-forecast-ingestion.yml."""
    txt = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "if: github.ref == 'refs/heads/main' && (github.event_name == 'schedule' || github.event_name == 'workflow_dispatch')" in txt
    return ref == "refs/heads/main" and event_name in ("schedule", "workflow_dispatch")


def test_workflow_trigger_and_ref_matrix():
    txt = WORKFLOW_PATH.read_text(encoding="utf-8")
    # Pull request triggers must never be present on the secret-bearing ingestion workflow
    assert "pull_request:" not in txt
    assert "pull_request_target:" not in txt

    # Allowed: schedule & workflow_dispatch on refs/heads/main
    assert _evaluate_job_guard("schedule", "refs/heads/main") is True
    assert _evaluate_job_guard("workflow_dispatch", "refs/heads/main") is True

    # Blocked: feature branch, tag, or pull_request
    assert _evaluate_job_guard("workflow_dispatch", "refs/heads/feature/conversational-location-explorer") is False
    assert _evaluate_job_guard("workflow_dispatch", "refs/tags/v2.1.0") is False
    assert _evaluate_job_guard("pull_request", "refs/heads/main") is False
    assert _evaluate_job_guard("pull_request_target", "refs/heads/main") is False


def test_secrets_scoped_only_to_guarded_ingestion_step():
    txt = WORKFLOW_PATH.read_text(encoding="utf-8")
    secret_refs = re.findall(r"\$\{\{\s*secrets\.([A-Z0-9_]+)\s*\}\}", txt)
    assert set(secret_refs) == {
        "DATABASE_URL",
        "MONSOONVERSE_S3_BUCKET",
        "AWS_ENDPOINT_URL_S3",
        "AWS_REGION",
        "AWS_ACCESS_KEY_ID",
        "AWS_SECRET_ACCESS_KEY",
    }
    # Secrets must appear only after the guarded ingestion step header, never at workflow-wide scope
    ingestion_idx = txt.index("id: worker")
    first_secret_idx = txt.index("secrets.")
    assert first_secret_idx > ingestion_idx
    summary_idx = txt.index("name: Publish safe execution summary")
    last_secret_idx = txt.rindex("secrets.")
    assert last_secret_idx < summary_idx
