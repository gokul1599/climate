"""Shared catalog loader and bounded HTTP retry helpers for weather provider adapters."""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import requests

from backend.providers.base import ProviderAdapter, ProviderError, ProviderErrorKind

_CATALOG_PATH = Path(__file__).resolve().parent / "catalog.json"


def load_provider_catalog() -> dict[str, dict[str, Any]]:
    raw = json.loads(_CATALOG_PATH.read_text(encoding="utf-8"))
    return dict(raw.get("providers", {}))


def get_provider_config(provider_id: str) -> dict[str, Any]:
    return load_provider_catalog().get(provider_id, {})


def bounded_http_get(
    url: str,
    *,
    provider_id: str,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout_s: float = 12.0,
    max_attempts: int = 3,
    backoff_s: float = 0.6,
) -> requests.Response:
    """Execute bounded GET with retry/backoff and classified errors (never leaks credentials)."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = requests.get(url, params=params, headers=headers, timeout=timeout_s)
            if resp.status_code == 200 or resp.status_code == 206:
                return resp
            if resp.status_code in (429, 500, 502, 503, 504) and attempt < max_attempts:
                time.sleep(min(4.0, backoff_s * (2 ** (attempt - 1))))
                continue
            raise ProviderAdapter.classify_http_error(provider_id, resp.status_code, dict(resp.headers))
        except ProviderError:
            raise
        except requests.Timeout as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(min(4.0, backoff_s * (2 ** (attempt - 1))))
                continue
            raise ProviderError(
                provider_id,
                ProviderErrorKind.TIMEOUT,
                f"Upstream request timed out after {timeout_s}s",
                retryable=True,
            ) from exc
        except requests.RequestException as exc:
            last_exc = exc
            if attempt < max_attempts:
                time.sleep(min(4.0, backoff_s * (2 ** (attempt - 1))))
                continue
            raise ProviderError(
                provider_id,
                ProviderErrorKind.UNAVAILABLE,
                f"Upstream connection error ({type(exc).__name__})",
                retryable=True,
            ) from exc
    raise ProviderError(
        provider_id,
        ProviderErrorKind.UNAVAILABLE,
        f"Upstream request failed ({type(last_exc).__name__ if last_exc else 'unknown'})",
        retryable=True,
    )
