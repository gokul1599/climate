"""Stage 1.5 Closeout Tests: Runtime Store Switching, Storage Failure Modes & Readiness Matrix."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from backend.storage import (
    LocalArtifactObjectStore,
    S3CompatibleObjectStore,
    StorageError,
    check_storage_quota_status,
    load_storage_env,
)
from backend.weather_store import get_runtime_object_store


def test_runtime_object_store_switches_between_local_and_s3(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr("backend.storage.load_storage_env", lambda *a, **kw: None)
    monkeypatch.delenv("MONSOONVERSE_S3_BUCKET", raising=False)
    monkeypatch.delenv("MONSOONVERSE_S3_ENDPOINT", raising=False)
    monkeypatch.delenv("AWS_ENDPOINT_URL_S3", raising=False)
    monkeypatch.delenv("MONSOONVERSE_S3_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.setenv("MONSOONVERSE_LOCAL_OBJECT_STORE", str(tmp_path))

    local_store = get_runtime_object_store()
    assert isinstance(local_store, LocalArtifactObjectStore)

    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "mv-r2-bucket")
    monkeypatch.setenv("AWS_ENDPOINT_URL_S3", "https://acct.storage.c-5.ap-southeast-1.aws.neon.tech")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-secret")

    s3_store = get_runtime_object_store()
    assert isinstance(s3_store, S3CompatibleObjectStore)


def test_partial_storage_config_fails_loudly_without_silent_local_fallback(monkeypatch) -> None:
    monkeypatch.setattr("backend.storage.load_storage_env", lambda *a, **kw: None)
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "monsoonverse-artifacts")
    monkeypatch.delenv("AWS_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("AWS_SECRET_ACCESS_KEY", raising=False)
    monkeypatch.delenv("MONSOONVERSE_S3_ACCESS_KEY_ID", raising=False)
    monkeypatch.delenv("MONSOONVERSE_S3_SECRET_ACCESS_KEY", raising=False)

    with pytest.raises(StorageError, match="MONSOONVERSE_S3_BUCKET"):
        get_runtime_object_store()


def test_load_storage_env_respects_existing_env_and_never_touches_database_url(monkeypatch, tmp_path) -> None:
    env_file = tmp_path / ".env.neon-storage.local"
    env_file.write_text(
        "DATABASE_URL=postgres://should_not_override\n"
        "AWS_ACCESS_KEY_ID=from_file\n"
        "AWS_REGION=ap-southeast-1\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("DATABASE_URL", "postgres://original")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "from_process")
    monkeypatch.delenv("AWS_REGION", raising=False)

    load_storage_env(env_file)
    import os
    assert os.environ["DATABASE_URL"] == "postgres://original"
    assert os.environ["AWS_ACCESS_KEY_ID"] == "from_process"
    assert os.environ["AWS_REGION"] == "ap-southeast-1"


def test_s3_store_failure_handling_missing_creds_permission_denied_and_timeout(monkeypatch) -> None:
    monkeypatch.setattr("backend.storage.load_storage_env", lambda *a, **kw: None)
    monkeypatch.delenv("MONSOONVERSE_S3_BUCKET", raising=False)
    with pytest.raises(StorageError) as exc_info:
        S3CompatibleObjectStore()
    assert "MONSOONVERSE_S3_BUCKET" in str(exc_info.value)

    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "mv-r2-bucket")
    monkeypatch.setenv("MONSOONVERSE_S3_ACCESS_KEY_ID", "test-key")
    monkeypatch.setenv("MONSOONVERSE_S3_SECRET_ACCESS_KEY", "test-secret")
    store = S3CompatibleObjectStore(max_attempts=2)

    fake_client = MagicMock()
    fake_client.head_object.side_effect = Exception("NoSuchKey")
    fake_client.put_object.side_effect = PermissionError("AccessDenied")
    fake_client.get_object.side_effect = TimeoutError("Read timed out")
    monkeypatch.setattr(store, "_client", lambda: fake_client)

    with pytest.raises(PermissionError, match="AccessDenied"):
        store.put_bytes("stage1/test.grib2", b"PAYLOAD")
    assert fake_client.put_object.call_count == 2  # bounded retry, never silent success

    with pytest.raises(TimeoutError, match="Read timed out"):
        store.get_bytes("stage1/test.grib2")
    assert fake_client.get_object.call_count == 2

    assert store.exists("stage1/missing.grib2") is False


def test_neon_boto3_path_style_sigv4_and_quota_guardrails(monkeypatch) -> None:
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "monsoonverse-artifacts")
    monkeypatch.setenv("AWS_ENDPOINT_URL_S3", "https://br-example.storage.c-5.ap-southeast-1.aws.neon.tech")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "nak_test_id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "nsk_test_secret")

    store = S3CompatibleObjectStore()
    assert store.endpoint == "https://br-example.storage.c-5.ap-southeast-1.aws.neon.tech"
    assert store.region == "ap-southeast-1"
    client = store._client()
    assert client.meta.config.signature_version == "s3v4"
    assert client.meta.config.s3 == {"addressing_style": "path"}

    gb = 1024 ** 3
    assert check_storage_quota_status(int(0.04 * gb))["threshold_state"] == "NORMAL"
    assert check_storage_quota_status(int(2.6 * gb))["threshold_state"] == "MONITOR"
    assert check_storage_quota_status(int(3.9 * gb))["threshold_state"] == "WARNING"
    assert check_storage_quota_status(int(4.6 * gb))["threshold_state"] == "STOP_OPTIONAL_ARCHIVAL"
    assert check_storage_quota_status(int(4.8 * gb))["threshold_state"] == "BLOCK_NON_ESSENTIAL_UPLOADS"


def test_s3_put_bytes_rejects_object_conflict_and_preserves_original(monkeypatch) -> None:
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "monsoonverse-artifacts")
    monkeypatch.setenv("AWS_ENDPOINT_URL_S3", "https://br-example.storage.c-5.ap-southeast-1.aws.neon.tech")
    monkeypatch.setenv("AWS_REGION", "ap-southeast-1")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "nak_test_id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "nsk_test_secret")

    store = S3CompatibleObjectStore(max_attempts=1)
    fake_client = MagicMock()
    fake_client.head_object.return_value = {
        "ContentLength": 999,
        "ContentType": "application/octet-stream",
        "Metadata": {"sha256": "0" * 64},
    }
    monkeypatch.setattr(store, "_client", lambda: fake_client)

    with pytest.raises(StorageError, match="different content or checksum"):
        store.put_bytes("validation/stage-1-5/gfs/test.grib2", b"NEW_DIFFERENT_BYTES")
    assert fake_client.put_object.call_count == 0


def test_s3_put_bytes_propagates_head_permission_denied(monkeypatch) -> None:
    monkeypatch.setenv("MONSOONVERSE_S3_BUCKET", "monsoonverse-artifacts")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "nak_test_id")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "nsk_test_secret")

    store = S3CompatibleObjectStore(max_attempts=1)
    fake_client = MagicMock()
    fake_client.head_object.side_effect = PermissionError("AccessDenied")
    monkeypatch.setattr(store, "_client", lambda: fake_client)

    with pytest.raises(PermissionError, match="AccessDenied"):
        store.put_bytes("validation/stage-1-5/gfs/test.grib2", b"PAYLOAD")
    assert fake_client.put_object.call_count == 0
