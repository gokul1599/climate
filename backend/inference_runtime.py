"""Bounded non-blocking execution runtime for CPU-bound PyTorch inference.

Stabilizes FastAPI async request handling in Phase 1 by moving synchronous
PyTorch rollout inference off the event loop via AnyIO worker threads while
enforcing a bounded concurrency limit. Full multi-hour/multi-model jobs belong
in dedicated container workers once workload exceeds ~4 concurrent CPU rollouts.
"""
from __future__ import annotations

import asyncio
import os
import threading
import time
from typing import Any, Callable

import anyio


def _env_int(name: str, default: int, minimum: int = 1, maximum: int = 64) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, min(maximum, int(raw)))
    except ValueError:
        return default


def _env_float(name: str, default: float, minimum: float = 0.5, maximum: float = 300.0) -> float:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        return max(minimum, min(maximum, float(raw)))
    except ValueError:
        return default


class InferenceOverloadedError(RuntimeError):
    """Raised when bounded CPU inference capacity is saturated beyond queue timeout."""


class InferenceTimeoutError(RuntimeError):
    """Raised when a single inference call exceeds the configured execution timeout."""


class InferenceRuntime:
    """Thread-safe bounded concurrency coordinator for synchronous PyTorch inference."""

    def __init__(self, max_concurrent: int | None = None, acquire_timeout_s: float | None = None) -> None:
        self.max_concurrent = max_concurrent or _env_int("MONSOONVERSE_MAX_CONCURRENT_INFERENCE", 4, 1, 32)
        self.acquire_timeout_s = acquire_timeout_s or _env_float("MONSOONVERSE_INFERENCE_ACQUIRE_TIMEOUT_S", 10.0, 0.05, 60.0)
        self.exec_timeout_s = _env_float("MONSOONVERSE_INFERENCE_EXEC_TIMEOUT_S", 30.0, 0.5, 300.0)
        self._sem_lock = threading.Lock()
        self._active = 0
        self._completed = 0
        self._rejected = 0
        self._loop_semaphores: dict[int, asyncio.Semaphore] = {}

    def _get_loop_semaphore(self) -> asyncio.Semaphore:
        loop = asyncio.get_running_loop()
        key = id(loop)
        with self._sem_lock:
            sem = self._loop_semaphores.get(key)
            if sem is None:
                sem = asyncio.Semaphore(self.max_concurrent)
                self._loop_semaphores[key] = sem
            return sem

    async def run_blocking(self, fn: Callable[..., Any], /, *args: Any, **kwargs: Any) -> Any:
        """Execute synchronous CPU inference on a worker thread without blocking the event loop."""
        sem = self._get_loop_semaphore()
        try:
            await asyncio.wait_for(sem.acquire(), timeout=self.acquire_timeout_s)
        except asyncio.TimeoutError as exc:
            with self._sem_lock:
                self._rejected += 1
            raise InferenceOverloadedError(
                "Simulation worker capacity busy; please retry shortly"
            ) from exc

        with self._sem_lock:
            self._active += 1
        try:
            def _invoke() -> Any:
                return fn(*args, **kwargs)

            with anyio.fail_after(self.exec_timeout_s):
                result = await anyio.to_thread.run_sync(_invoke, abandon_on_cancel=False)
            with self._sem_lock:
                self._completed += 1
            return result
        except TimeoutError as exc:
            raise InferenceTimeoutError("Model rollout exceeded CPU execution timeout") from exc
        finally:
            with self._sem_lock:
                self._active = max(0, self._active - 1)
            sem.release()

    def stats(self) -> dict[str, Any]:
        return {
            "mode": "bounded-threadpool",
            "max_concurrent": self.max_concurrent,
            "acquire_timeout_s": self.acquire_timeout_s,
            "exec_timeout_s": self.exec_timeout_s,
            "active": self._active,
            "completed": self._completed,
            "rejected": self._rejected,
            "worker_escalation_threshold": (
                "Move to external Redis + container worker queue (202 Accepted + polling) when "
                "sustained concurrency > 4 requests/sec or ensemble/high-res tasks exceed 2s."
            ),
        }


_DEFAULT_RUNTIME = InferenceRuntime()


def get_inference_runtime() -> InferenceRuntime:
    return _DEFAULT_RUNTIME
