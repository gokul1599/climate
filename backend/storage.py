"""Object-storage abstraction separating multi-dimensional scientific artifacts from Neon Postgres."""
from __future__ import annotations

import hashlib
import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

MAX_OBJECT_BYTES = 128 * 1024 * 1024  # 128 MB default object cap
ALLOWED_CONTENT_TYPES = frozenset(
    {
        "application/octet-stream",
        "application/json",
        "application/x-netcdf",
        "application/zarr",
        "image/tiff",
        "application/vnd.apache.parquet",
        "text/csv",
    }
)
_SAFE_SEGMENT_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class StorageError(RuntimeError):
    """Classified object-storage failure without exposing credentials."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class ObjectRef:
    uri: str
    key: str
    sha256: str
    byte_size: int
    content_type: str


class ObjectStorageBackend(ABC):
    """Abstract interface for private S3/R2-compatible Zarr/NetCDF/COG/checkpoint storage."""

    @abstractmethod
    def put_bytes(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> ObjectRef:
        raise NotImplementedError

    @abstractmethod
    def get_bytes(self, key: str) -> bytes:
        raise NotImplementedError

    @abstractmethod
    def head(self, key: str) -> ObjectRef:
        raise NotImplementedError

    @abstractmethod
    def delete(self, key: str) -> bool:
        raise NotImplementedError

    @abstractmethod
    def exists(self, key: str) -> bool:
        raise NotImplementedError


def validate_object_key(key: str) -> str:
    clean = key.lstrip("/").replace("\\", "/")
    if not clean or len(clean) > 512:
        raise ValueError(f"Unsafe object key length: {key!r}")
    parts = [p for p in clean.split("/") if p != ""]
    if not parts or any(p in (".", "..") or not _SAFE_SEGMENT_RE.match(p) for p in parts):
        raise ValueError(f"Unsafe object key: {key!r}")
    return "/".join(parts)


def validate_object_payload(data: bytes, content_type: str, max_bytes: int = MAX_OBJECT_BYTES) -> None:
    if not isinstance(data, (bytes, bytearray)):
        raise ValueError("Payload must be bytes")
    if len(data) == 0 or len(data) > max_bytes:
        raise ValueError(f"Payload byte size {len(data)} outside allowed range [1, {max_bytes}]")
    base_ct = content_type.split(";", 1)[0].strip().lower()
    if base_ct not in ALLOWED_CONTENT_TYPES:
        raise ValueError(f"Unsupported object content type: {content_type!r}")


def is_ephemeral_path(path: Path | str) -> bool:
    """Return True if path resides inside an ephemeral temp directory (/tmp, /var/tmp, %TEMP%)."""
    import tempfile

    resolved = Path(path).resolve()
    ephemeral_roots: list[Path] = [Path(tempfile.gettempdir()).resolve()]
    if os.name != "nt":
        ephemeral_roots.extend([Path("/tmp").resolve(), Path("/var/tmp").resolve()])
    for root in ephemeral_roots:
        if resolved == root or root in resolved.parents:
            return True
    return False


def resolve_persistent_object_store_dir() -> Path:
    """Resolve the persistent local object store directory from env or platform defaults.

    Never defaults to /tmp or %TEMP%. Fails loudly if an explicit path is invalid or
    if production mode is pointed at ephemeral storage.
    """
    explicit = (
        os.environ.get("MONSOONVERSE_OBJECT_STORE_DIR")
        or os.environ.get("MONSOONVERSE_LOCAL_OBJECT_STORE")
        or ""
    ).strip()
    is_prod = (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower() == "production"

    if explicit:
        if "\x00" in explicit:
            raise StorageError("INVALID_STORAGE_CONFIG", "MONSOONVERSE_OBJECT_STORE_DIR contains null bytes.")
        candidate = Path(explicit).expanduser().resolve()
        if is_prod and is_ephemeral_path(candidate):
            raise StorageError(
                "EPHEMERAL_STORAGE_FORBIDDEN",
                f"Ephemeral object store path {candidate} is forbidden in production.",
            )
        return candidate

    if os.name == "nt":
        local_app_data = (os.environ.get("LOCALAPPDATA") or "").strip()
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return (base / "MonsoonVerse" / "object_store").resolve()

    prod_default = Path("/var/lib/monsoonverse/object_store")
    if is_prod:
        return prod_default
    if prod_default.parent.exists() and os.access(prod_default.parent, os.W_OK):
        return prod_default
    xdg_data = (os.environ.get("XDG_DATA_HOME") or "").strip()
    base = Path(xdg_data).expanduser() if xdg_data else (Path.home() / ".local" / "share")
    return (base / "monsoonverse" / "object_store").resolve()


class LocalArtifactObjectStore(ObjectStorageBackend):
    """Local filesystem private S3-layout object store for persistent local archival & unit testing."""

    def __init__(self, root_dir: Path | str | None = None, *, max_bytes: int = MAX_OBJECT_BYTES) -> None:
        raw_root = resolve_persistent_object_store_dir() if root_dir is None else Path(root_dir)
        try:
            self.root_dir = raw_root.expanduser().resolve()
            if self.root_dir.exists() and not self.root_dir.is_dir():
                raise StorageError(
                    "PERSISTENT_DIR_UNAVAILABLE",
                    f"Object store path exists and is not a directory: {self.root_dir}",
                )
            self.root_dir.mkdir(parents=True, exist_ok=True)
            if not os.access(self.root_dir, os.W_OK | os.R_OK):
                raise PermissionError(f"Directory is not readable/writable: {self.root_dir}")
        except StorageError:
            raise
        except Exception as exc:
            raise StorageError(
                "PERSISTENT_DIR_UNAVAILABLE",
                f"Cannot initialize persistent object store directory {raw_root}: {exc}",
            ) from exc
        self.max_bytes = max_bytes

    def _resolve_safe(self, key: str) -> Path:
        clean = validate_object_key(key)
        target = Path(os.path.abspath(self.root_dir / clean))
        if not target.is_relative_to(self.root_dir) or target == self.root_dir:
            raise ValueError(f"Path escapes object store root: {key!r}")
        return target

    def put_bytes(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> ObjectRef:
        validate_object_payload(data, content_type, max_bytes=self.max_bytes)
        clean = validate_object_key(key)
        target = self._resolve_safe(clean)
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(data).hexdigest()
        tmp = target.with_suffix(target.suffix + ".part.tmp")
        try:
            tmp.write_bytes(data)
            tmp.replace(target)
        finally:
            if tmp.exists():
                tmp.unlink(missing_ok=True)
        return ObjectRef(
            uri=f"local://{clean}",
            key=clean,
            sha256=digest,
            byte_size=len(data),
            content_type=content_type,
        )

    def get_bytes(self, key: str) -> bytes:
        target = self._resolve_safe(key)
        if not target.is_file():
            raise FileNotFoundError(f"Object not found: {key}")
        return target.read_bytes()

    def head(self, key: str) -> ObjectRef:
        clean = validate_object_key(key)
        target = self._resolve_safe(clean)
        if not target.is_file():
            raise FileNotFoundError(f"Object not found: {key}")
        raw = target.read_bytes()
        return ObjectRef(
            uri=f"local://{clean}",
            key=clean,
            sha256=hashlib.sha256(raw).hexdigest(),
            byte_size=len(raw),
            content_type="application/octet-stream",
        )

    def delete(self, key: str) -> bool:
        target = self._resolve_safe(key)
        if not target.is_file():
            return False
        target.unlink()
        return True

    def exists(self, key: str) -> bool:
        return self._resolve_safe(key).is_file()

    def list_keys(self, prefix: str = "") -> list[str]:
        clean_prefix = prefix.lstrip("/").replace("\\", "/")
        out: list[str] = []
        for p in self.root_dir.rglob("*"):
            if p.is_file():
                rel = p.relative_to(self.root_dir).as_posix()
                if not clean_prefix or rel.startswith(clean_prefix):
                    out.append(rel)
        return sorted(out)


ALLOWED_STORAGE_ENV_KEYS = (
    "MONSOONVERSE_S3_BUCKET",
    "AWS_ENDPOINT_URL_S3",
    "AWS_REGION",
    "AWS_ACCESS_KEY_ID",
    "AWS_SECRET_ACCESS_KEY",
    "MONSOONVERSE_S3_ENDPOINT",
    "MONSOONVERSE_S3_REGION",
    "MONSOONVERSE_S3_ACCESS_KEY_ID",
    "MONSOONVERSE_S3_SECRET_ACCESS_KEY",
    "MONSOONVERSE_S3_RETENTION_DAYS",
)


def load_storage_env(env_file: str | Path | None = None) -> None:
    """Safely load storage-only variables from .env.neon-storage.local without overwriting process env or DB URLs."""
    target = Path(env_file) if env_file else (Path(__file__).resolve().parent.parent / ".env.neon-storage.local")
    if not target.is_file():
        return
    try:
        from dotenv import dotenv_values

        vals = dotenv_values(target)
        for key in ALLOWED_STORAGE_ENV_KEYS:
            val = (vals.get(key) or "").strip()
            if val and not os.environ.get(key):
                os.environ.setdefault(key, val)
    except Exception:
        pass


class S3CompatibleObjectStore(ObjectStorageBackend):
    """Neon Object Storage / S3-compatible durable object store adapter (SigV4 + path-style)."""

    def __init__(self, *, max_attempts: int = 3, retention_days: int = 90, max_bytes: int = 50 * 1024 * 1024) -> None:
        load_storage_env()
        self.bucket = (os.environ.get("MONSOONVERSE_S3_BUCKET") or "").strip()
        self.endpoint = (os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("MONSOONVERSE_S3_ENDPOINT") or "").strip() or None
        self.region = (os.environ.get("AWS_REGION") or os.environ.get("MONSOONVERSE_S3_REGION") or "").strip() or None
        self.access_key = (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("MONSOONVERSE_S3_ACCESS_KEY_ID") or "").strip()
        self.secret_key = (os.environ.get("AWS_SECRET_ACCESS_KEY") or os.environ.get("MONSOONVERSE_S3_SECRET_ACCESS_KEY") or "").strip()
        self.max_attempts = max(1, max_attempts)
        self.retention_days = int(os.environ.get("MONSOONVERSE_S3_RETENTION_DAYS") or retention_days)
        self.max_bytes = max_bytes
        if not (self.bucket and self.access_key and self.secret_key):
            raise StorageError(
                "CREDENTIALS_MISSING",
                "Neon/S3-compatible durable storage requires MONSOONVERSE_S3_BUCKET, AWS_ACCESS_KEY_ID, and AWS_SECRET_ACCESS_KEY.",
            )

    def _client(self):
        import boto3  # type: ignore[import-not-found]
        from botocore.config import Config  # type: ignore[import-not-found]

        return boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            region_name=self.region,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(
                signature_version="s3v4",
                s3={"addressing_style": "path"},
                connect_timeout=10,
                read_timeout=30,
                retries={"max_attempts": 1},
            ),
        )

    def _retry(self, fn):
        import time

        last_exc: Exception | None = None
        for attempt in range(self.max_attempts):
            try:
                return fn()
            except Exception as exc:
                last_exc = exc
                if attempt < self.max_attempts - 1:
                    time.sleep(0.25 * (2 ** attempt))
        assert last_exc is not None
        raise last_exc

    def put_bytes(self, key: str, data: bytes, *, content_type: str = "application/octet-stream") -> ObjectRef:
        validate_object_payload(data, content_type, max_bytes=self.max_bytes)
        clean = validate_object_key(key)
        sha = hashlib.sha256(data).hexdigest()
        # Safe HEAD-then-compare duplicate & conflict protection
        try:
            meta = self._client().head_object(Bucket=self.bucket, Key=clean)
            existing_len = int(meta.get("ContentLength", -1))
            existing_sha = (meta.get("Metadata") or {}).get("sha256", "")
            if existing_len == len(data) and existing_sha == sha:
                return ObjectRef(
                    uri=f"s3://{self.bucket}/{clean}",
                    key=clean,
                    sha256=sha,
                    byte_size=len(data),
                    content_type=meta.get("ContentType", content_type),
                )
            raise StorageError(
                "OBJECT_CONFLICT",
                f"Object {clean} already exists with different content or checksum; original preserved.",
            )
        except StorageError:
            raise
        except Exception as exc:
            err_code = str(getattr(exc, "response", {}).get("Error", {}).get("Code", ""))
            msg = str(exc)
            if err_code in ("404", "NoSuchKey", "NotFound") or "404" in msg or "NotFound" in msg or "NoSuchKey" in msg:
                pass
            else:
                raise
        self._retry(
            lambda: self._client().put_object(
                Bucket=self.bucket,
                Key=clean,
                Body=data,
                ContentType=content_type,
                Metadata={"sha256": sha, "retention_days": str(self.retention_days)},
            )
        )
        return ObjectRef(uri=f"s3://{self.bucket}/{clean}", key=clean, sha256=sha, byte_size=len(data), content_type=content_type)

    def get_bytes(self, key: str) -> bytes:
        clean = validate_object_key(key)
        return self._retry(lambda: self._client().get_object(Bucket=self.bucket, Key=clean)["Body"].read())

    def head(self, key: str) -> ObjectRef:
        clean = validate_object_key(key)
        meta = self._retry(lambda: self._client().head_object(Bucket=self.bucket, Key=clean))
        sha = (meta.get("Metadata") or {}).get("sha256", "")
        return ObjectRef(
            uri=f"s3://{self.bucket}/{clean}",
            key=clean,
            sha256=sha,
            byte_size=int(meta["ContentLength"]),
            content_type=meta.get("ContentType", "application/octet-stream"),
        )

    def list_keys(self, prefix: str = "") -> list[str]:
        clean_prefix = prefix.lstrip("/").replace("\\", "/")
        resp = self._retry(lambda: self._client().list_objects_v2(Bucket=self.bucket, Prefix=clean_prefix))
        return sorted(item["Key"] for item in resp.get("Contents", []))

    def delete(self, key: str) -> bool:
        clean = validate_object_key(key)
        self._retry(lambda: self._client().delete_object(Bucket=self.bucket, Key=clean))
        return True

    def exists(self, key: str) -> bool:
        try:
            self.head(key)
            return True
        except Exception:
            return False


def check_storage_quota_status(used_bytes: int, limit_bytes: int = 5 * 1024 * 1024 * 1024) -> dict[str, object]:
    """Evaluate Neon Free 5 GB Object Storage usage against safety thresholds."""
    pct = (used_bytes / limit_bytes) * 100.0 if limit_bytes > 0 else 100.0
    if pct >= 95.0:
        level = "BLOCK_NON_ESSENTIAL_UPLOADS"
    elif pct >= 90.0:
        level = "STOP_OPTIONAL_ARCHIVAL"
    elif pct >= 75.0:
        level = "WARNING"
    elif pct >= 50.0:
        level = "MONITOR"
    else:
        level = "NORMAL"
    remaining_bytes = max(0, limit_bytes - used_bytes)
    return {
        "used_bytes": used_bytes,
        "limit_bytes": limit_bytes,
        "remaining_bytes": remaining_bytes,
        "remaining_gb": round(remaining_bytes / (1024 ** 3), 3),
        "usage_pct": round(pct, 2),
        "threshold_state": level,
    }


def get_storage_status() -> dict[str, object]:
    load_storage_env()
    bucket = (os.environ.get("MONSOONVERSE_S3_BUCKET") or "").strip()
    endpoint = (os.environ.get("AWS_ENDPOINT_URL_S3") or os.environ.get("MONSOONVERSE_S3_ENDPOINT") or "").strip()
    region = (os.environ.get("AWS_REGION") or os.environ.get("MONSOONVERSE_S3_REGION") or "").strip()
    has_creds = bool(
        (os.environ.get("AWS_ACCESS_KEY_ID") or os.environ.get("MONSOONVERSE_S3_ACCESS_KEY_ID") or "").strip()
        and (os.environ.get("AWS_SECRET_ACCESS_KEY") or os.environ.get("MONSOONVERSE_S3_SECRET_ACCESS_KEY") or "").strip()
    )
    configured = bool(bucket and has_creds)
    partial = any([bool(bucket), bool(endpoint), has_creds]) and not configured
    try:
        resolved_dir = resolve_persistent_object_store_dir()
        persistent_dir_str: str | None = str(resolved_dir)
        local_persistent = not is_ephemeral_path(resolved_dir)
    except StorageError:
        persistent_dir_str = None
        local_persistent = False
    return {
        "s3_configured": configured,
        "durable_production_storage": configured,
        "local_storage_selected": not configured and not partial,
        "local_storage_persistent": local_persistent,
        "persistent_object_store_dir": persistent_dir_str,
        "neon_storage_configured": configured,
        "neon_storage_partial_config": partial,
        "neon_storage_reachable": False,
        "neon_upload_verified": False,
        "neon_download_verified": False,
        "neon_storage_operational": False,
        "recommended_provider": "neon_object_storage",
        "bucket_set": bool(bucket),
        "endpoint_configured": bool(endpoint),
        "region_configured": bool(region),
        "credentials_configured": has_creds,
        "public_access_blocked_default": True,
        "local_emulation_available": True,
        "free_quota_gb": 5.0,
        "retention_days": int(os.environ.get("MONSOONVERSE_S3_RETENTION_DAYS") or 90),
        "presigned_ttl_default_s": 300,
    }
