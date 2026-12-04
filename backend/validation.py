"""Request and output validation for the MonsoonVerse API."""
from __future__ import annotations

import base64
import math
from typing import Any

import numpy as np


EXPECTED_INIT_SHAPE = (3, 6, 32, 36)
EXPECTED_PERT_SHAPE = (6, 32, 36)
MAX_STEPS = 14
MAX_SIMULATE_BODY_BYTES = 20 * 1024 * 1024


def decode_array(x: Any, expect_shape: tuple[int, ...] | None = None) -> np.ndarray:
    """Decode nested JSON lists or {'b64', 'shape'} dict into float32 numpy array."""
    if isinstance(x, dict):
        if "b64" not in x or "shape" not in x:
            raise ValueError("Array object must contain 'b64' and 'shape'")
        shape = tuple(int(s) for s in x["shape"])
        if any(s < 0 or s > 100000 for s in shape) or int(np.prod(shape)) > 20_000_000:
            raise ValueError("Array shape too large")
        raw = base64.b64decode(x["b64"], validate=True)
        if len(raw) != int(np.prod(shape)) * 4:
            raise ValueError("b64 byte length does not match shape")
        arr = np.frombuffer(raw, dtype="<f4").reshape(shape).astype(np.float32)
    else:
        arr = np.asarray(x, dtype=np.float32)

    if expect_shape is not None and arr.shape != expect_shape:
        raise ValueError(f"Expected shape {expect_shape}, got {arr.shape}")
    if not np.isfinite(arr).all():
        raise ValueError("Input array contains NaN or Inf")
    return arr


def validate_simulate_request(body: dict[str, Any]) -> tuple[np.ndarray, list[float], int, np.ndarray | None]:
    """Validate /simulate JSON payload and return (init_states, doy_sincos, steps, perturbation)."""
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object")
    if "init_states" not in body:
        raise ValueError("Missing 'init_states'")
    if "doy_sincos" not in body:
        raise ValueError("Missing 'doy_sincos'")
    if "steps" not in body:
        raise ValueError("Missing 'steps'")

    init_states = decode_array(body["init_states"], EXPECTED_INIT_SHAPE)
    tp_min = float(np.min(init_states[:, 1]))
    if tp_min < -1e-3:
        raise ValueError("'init_states' precipitation channel (tp) cannot be negative")
    if tp_min < 0.0:
        init_states = init_states.copy()
        init_states[:, 1] = np.maximum(init_states[:, 1], 0.0)
    doy_raw = body["doy_sincos"]
    if not isinstance(doy_raw, (list, tuple)) or len(doy_raw) != 2:
        raise ValueError("'doy_sincos' must be 2 finite floats")
    if any(isinstance(v, bool) for v in doy_raw):
        raise ValueError("'doy_sincos' must be 2 finite floats")
    try:
        doy = [float(v) for v in doy_raw]
    except (TypeError, ValueError) as exc:
        raise ValueError("'doy_sincos' must be 2 finite floats") from exc
    if not all(np.isfinite(doy)):
        raise ValueError("'doy_sincos' must be 2 finite floats")

    steps_raw = body["steps"]
    if isinstance(steps_raw, bool) or not isinstance(steps_raw, int):
        raise ValueError(f"'steps' must be an integer between 1 and {MAX_STEPS}")
    steps = int(steps_raw)
    if steps < 1 or steps > MAX_STEPS:
        raise ValueError(f"'steps' must be between 1 and {MAX_STEPS}, got {steps}")

    pert_raw = body.get("perturbation")
    pert = None if pert_raw is None else decode_array(pert_raw, EXPECTED_PERT_SHAPE)
    return init_states, doy, steps, pert


def _ensure_finite_json(value: Any, path: str, depth: int = 0) -> None:
    if depth > 12:
        raise ValueError(f"'{path}' nesting exceeds maximum depth")
    if value is None or isinstance(value, (bool, str)):
        return
    if isinstance(value, (int, float)):
        if not math.isfinite(float(value)):
            raise ValueError(f"'{path}' contains non-finite number")
        return
    if isinstance(value, list):
        if len(value) > 1000:
            raise ValueError(f"'{path}' list length exceeds 1000 items")
        for idx, item in enumerate(value):
            _ensure_finite_json(item, f"{path}[{idx}]", depth + 1)
        return
    if isinstance(value, dict):
        if len(value) > 100:
            raise ValueError(f"'{path}' object has too many keys")
        for k, v in value.items():
            if not isinstance(k, str):
                raise ValueError(f"'{path}' keys must be strings")
            _ensure_finite_json(v, f"{path}.{k}", depth + 1)
        return
    raise ValueError(f"'{path}' contains unsupported JSON type {type(value).__name__}")


def validate_save_simulation_payload(body: Any) -> dict[str, Any]:
    """Validate POST /api/simulations JSON payload before persisting to PostgreSQL."""
    if not isinstance(body, dict):
        raise ValueError("Request body must be a JSON object")

    for req_key in ("scenario", "window_id", "window_label", "doy_sincos", "steps", "inference_ms", "regional_summary"):
        if req_key not in body:
            raise ValueError(f"Missing required field '{req_key}'")

    scenario = body["scenario"]
    if not isinstance(scenario, str) or not scenario.strip() or len(scenario.strip()) > 128:
        raise ValueError("'scenario' must be a non-empty string (<= 128 chars)")

    window_id = body["window_id"]
    if isinstance(window_id, bool) or not isinstance(window_id, int) or window_id < 0:
        raise ValueError("'window_id' must be a non-negative integer")

    window_label = body["window_label"]
    if not isinstance(window_label, str) or not window_label.strip() or len(window_label.strip()) > 128:
        raise ValueError("'window_label' must be a non-empty string (<= 128 chars)")

    doy_raw = body["doy_sincos"]
    if not isinstance(doy_raw, (list, tuple)) or len(doy_raw) != 2 or any(isinstance(v, bool) for v in doy_raw):
        raise ValueError("'doy_sincos' must be a 2-element list of finite numbers")
    try:
        doy = [float(v) for v in doy_raw]
    except (TypeError, ValueError) as exc:
        raise ValueError("'doy_sincos' values must be numeric") from exc
    if not all(math.isfinite(v) for v in doy):
        raise ValueError("'doy_sincos' values must be finite")

    steps = body["steps"]
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1 or steps > MAX_STEPS:
        raise ValueError(f"'steps' must be an integer between 1 and {MAX_STEPS}")

    inf_ms_raw = body["inference_ms"]
    if isinstance(inf_ms_raw, bool) or not isinstance(inf_ms_raw, (int, float)):
        raise ValueError("'inference_ms' must be a finite non-negative number")
    inference_ms = float(inf_ms_raw)
    if not math.isfinite(inference_ms) or inference_ms < 0.0:
        raise ValueError("'inference_ms' must be finite and >= 0")

    regional_summary = body["regional_summary"]
    if not isinstance(regional_summary, list) or len(regional_summary) > 32:
        raise ValueError("'regional_summary' must be a list of at most 32 objects")
    for idx, item in enumerate(regional_summary):
        if not isinstance(item, dict):
            raise ValueError(f"'regional_summary[{idx}]' must be a JSON object")
        _ensure_finite_json(item, f"regional_summary[{idx}]")

    anomalies = body.get("anomalies")
    if anomalies is not None:
        if not isinstance(anomalies, list):
            raise ValueError("'anomalies' must be a list when provided")
        _ensure_finite_json(anomalies, "anomalies")

    configuration = body.get("configuration")
    if configuration is not None:
        if not isinstance(configuration, dict):
            raise ValueError("'configuration' must be a JSON object when provided")
        _ensure_finite_json(configuration, "configuration")

    name_raw = body.get("name")
    if name_raw is not None:
        if not isinstance(name_raw, str) or len(name_raw) > 200:
            raise ValueError("'name' must be a string (<= 200 chars) or null")
        name = name_raw.strip() or None
    else:
        name = None

    notes_raw = body.get("notes")
    if notes_raw is not None and (not isinstance(notes_raw, str) or len(notes_raw) > 4000):
        raise ValueError("'notes' must be a string (<= 4000 chars) or null")
    notes = notes_raw if notes_raw is not None else ""

    mv_raw = body.get("model_version")
    if mv_raw is not None and (not isinstance(mv_raw, str) or not mv_raw.strip() or len(mv_raw.strip()) > 128):
        raise ValueError("'model_version' must be a non-empty string (<= 128 chars) when provided")

    return {
        "name": name,
        "scenario": scenario.strip(),
        "window_id": window_id,
        "window_label": window_label.strip(),
        "doy_sincos": doy,
        "steps": steps,
        "inference_ms": inference_ms,
        "model_version": mv_raw.strip() if isinstance(mv_raw, str) else None,
        "configuration": configuration,
        "regional_summary": regional_summary,
        "anomalies": anomalies,
        "notes": notes,
    }


def validate_rollout_output(rollout: np.ndarray, steps: int) -> np.ndarray:
    """Ensure output rollout is finite, physically valid, and exact shape [steps, 6, 32, 36]."""
    out = np.asarray(rollout, dtype=np.float32)
    expected = (steps, 6, 32, 36)
    if out.shape != expected:
        raise RuntimeError(f"Invalid rollout shape {out.shape}, expected {expected}")
    if not np.isfinite(out).all():
        raise RuntimeError("Rollout contains NaN or Inf")
    out[:, 1] = np.maximum(out[:, 1], 0.0)
    out[:, 0] = np.clip(out[:, 0], 233.15, 333.15)
    return out
