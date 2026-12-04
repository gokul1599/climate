"""Distributed Redis-backed rate limiting with fail-safe bounded local fallback.

Never fails open with unlimited requests on expensive write or CPU simulation endpoints.
When REDIS_URL is unconfigured or Redis experiences an outage, enforces a strict
in-process sliding fixed-window limiter and signals `local-degraded` visibility.
"""
from __future__ import annotations

import math
import os
import threading
import time
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException, Request, Response


def _env_int(name: str, default: int, minimum: int = 1, maximum: int = 100000) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, min(maximum, int(raw)))
    except ValueError:
        return default


@dataclass(frozen=True)
class RateLimitResult:
    allowed: bool
    limit: int
    remaining: int
    reset_after_s: int
    backend: str  # "redis" | "local-degraded" | "local-dev" | "disabled" | "unavailable"
    service_unavailable: bool = False


class RateLimiter:
    """Rate limiter supporting Redis counters and bounded local fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: dict[str, tuple[int, float]] = {}
        self._redis_client: Any = None
        self._redis_url_cached: str | None = None

    def _get_redis_client(self) -> Any | None:
        url = (os.environ.get("REDIS_URL") or "").strip()
        if not url:
            return None
        if self._redis_client is not None and self._redis_url_cached == url:
            return self._redis_client
        try:
            import redis
        except ImportError:
            return None
        self._redis_client = redis.Redis.from_url(url, socket_connect_timeout=1.5, socket_timeout=1.5)
        self._redis_url_cached = url
        return self._redis_client

    def reset_local(self) -> None:
        with self._lock:
            self._buckets.clear()

    def policy_for(self, tier: str) -> tuple[int, int]:
        if tier == "simulate":
            return _env_int("MONSOONVERSE_RATE_LIMIT_SIMULATE", 20), 60
        if tier == "write":
            return _env_int("MONSOONVERSE_RATE_LIMIT_WRITE", 30), 60
        return _env_int("MONSOONVERSE_RATE_LIMIT_READ", 120), 60

    def _prod_fallback_for_tier(self, bucket_key: str, tier: str, limit: int, window_s: int) -> RateLimitResult:
        allow_local = (os.environ.get("MONSOONVERSE_RATE_LIMIT_PROD_ALLOW_LOCAL") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        # Sensitive/expensive tiers fail closed with 503 when distributed Redis is unavailable in production
        if tier in ("simulate", "write") and not allow_local:
            return RateLimitResult(
                allowed=False,
                limit=limit,
                remaining=0,
                reset_after_s=30,
                backend="unavailable",
                service_unavailable=True,
            )
        # Read-only tier applies a stricter per-process fallback (25% cap)
        read_cap = max(1, limit // 4)
        return self._check_local(bucket_key, read_cap, window_s, "local-degraded")

    def check(self, key: str, tier: str) -> RateLimitResult:
        mode = (os.environ.get("MONSOONVERSE_RATE_LIMIT_MODE") or "").strip().lower()
        env = (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower()
        limit, window_s = self.policy_for(tier)
        if mode == "disabled" and env != "production":
            return RateLimitResult(True, limit, limit, window_s, "disabled")

        client = self._get_redis_client()
        if client is not None:
            try:
                now = int(time.time())
                bucket_slot = now // window_s
                rkey = f"mv:rl:{tier}:{key}:{bucket_slot}"
                pipe = client.pipeline()
                pipe.incr(rkey, 1)
                pipe.expire(rkey, window_s + 2)
                count, _ = pipe.execute()
                count_int = int(count)
                reset_s = max(1, (bucket_slot + 1) * window_s - now)
                remaining = max(0, limit - count_int)
                return RateLimitResult(count_int <= limit, limit, remaining, reset_s, "redis")
            except Exception:
                if env == "production":
                    return self._prod_fallback_for_tier(f"degraded:{tier}:{key}", tier, limit, window_s)
                return self._check_local(f"degraded:{tier}:{key}", limit, window_s, "local-degraded")

        if env == "production":
            return self._prod_fallback_for_tier(f"degraded:{tier}:{key}", tier, limit, window_s)
        return self._check_local(f"{tier}:{key}", limit, window_s, "local-dev")

    def _check_local(self, bucket_key: str, limit: int, window_s: int, backend_label: str) -> RateLimitResult:
        now = time.monotonic()
        with self._lock:
            # Prune stale keys periodically to bound memory growth
            if len(self._buckets) > 4096:
                expired = [k for k, (_, exp) in self._buckets.items() if exp <= now]
                for k in expired:
                    self._buckets.pop(k, None)

            entry = self._buckets.get(bucket_key)
            if entry is None or entry[1] <= now:
                reset_at = now + window_s
                self._buckets[bucket_key] = (1, reset_at)
                return RateLimitResult(True, limit, max(0, limit - 1), window_s, backend_label)

            count, reset_at = entry
            new_count = count + 1
            self._buckets[bucket_key] = (new_count, reset_at)
            reset_s = max(1, int(math.ceil(reset_at - now)))
            remaining = max(0, limit - new_count)
            return RateLimitResult(new_count <= limit, limit, remaining, reset_s, backend_label)

    def status(self) -> dict[str, Any]:
        redis_configured = bool((os.environ.get("REDIS_URL") or "").strip())
        env = (os.environ.get("MONSOONVERSE_ENV") or "development").strip().lower()
        return {
            "redis_configured": redis_configured,
            "mode": "redis" if redis_configured else ("local-degraded" if env == "production" else "local-dev"),
            "simulate_per_min": self.policy_for("simulate")[0],
            "write_per_min": self.policy_for("write")[0],
            "read_per_min": self.policy_for("read")[0],
        }


_DEFAULT_LIMITER = RateLimiter()


def get_rate_limiter() -> RateLimiter:
    return _DEFAULT_LIMITER


def enforce_rate_limit(
    request: Request,
    response: Response | None,
    *,
    tier: str,
    principal_id: str | None = None,
) -> RateLimitResult:
    if principal_id and principal_id != "anonymous-local":
        subject = f"user:{principal_id}"
    else:
        host = request.client.host if request.client and request.client.host else "unknown"
        subject = f"ip:{host}"

    res = _DEFAULT_LIMITER.check(subject, tier)
    headers = {
        "X-RateLimit-Limit": str(res.limit),
        "X-RateLimit-Remaining": str(res.remaining),
        "X-RateLimit-Reset": str(res.reset_after_s),
    }
    if response is not None:
        for k, v in headers.items():
            response.headers[k] = v

    if res.service_unavailable:
        retry_hdrs = {**headers, "Retry-After": str(res.reset_after_s)}
        raise HTTPException(
            status_code=503,
            detail="Request throttling safeguard temporarily unavailable; please retry shortly",
            headers=retry_hdrs,
        )

    if not res.allowed:
        headers["Retry-After"] = str(res.reset_after_s)
        raise HTTPException(
            status_code=429,
            detail=f"Rate limit exceeded; retry after {res.reset_after_s}s",
            headers=headers,
        )
    return res
