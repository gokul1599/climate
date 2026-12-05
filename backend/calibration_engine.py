"""Stage 2.1C / S2-03 Forecast Skill, Probabilistic Verification & Calibration Engine.

Scientific rules enforced:
- Strict temporal ordering (train/calibration precedes validation/test; zero future leakage).
- Sample sufficiency gate (>= 30 init cycles AND >= 120 matched pairs per population) before
  production calibration is enabled; insufficient populations are marked DEFERRED.
- Deterministic and probabilistic metrics (CRPS, Brier, BSS, Reliability, Rank Histogram)
  are computed from real matched pairs without fabricating skill or pooling incompatible populations.
- Uncertainty sources (ensemble spread, inter-model disagreement, observation uncertainty,
  statistical calibration uncertainty, data-availability uncertainty) are reported separately.
"""
from __future__ import annotations

import math
from collections import defaultdict
from typing import Any

MIN_CALIBRATION_CYCLES = 30
MIN_CALIBRATION_PAIRS = 120


def compute_deterministic_skill(pairs: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute Mean Bias, MAE, RMSE, Pearson r, and lead-time/location breakdowns from matched pairs.

    Each pair dict requires: forecast (float), observed (float), optional lead_hours, location_key, init_time_utc.
    """
    valid = [
        p
        for p in pairs
        if p.get("forecast") is not None
        and p.get("observed") is not None
        and not math.isnan(float(p["forecast"]))
        and not math.isnan(float(p["observed"]))
    ]
    n = len(valid)
    if n == 0:
        return {
            "status": "INSUFFICIENT_DATA",
            "matched_pairs": 0,
            "mean_bias": None,
            "mae": None,
            "rmse": None,
            "pearson_r": None,
            "by_lead_hours": {},
            "by_location": {},
        }

    fc = [float(p["forecast"]) for p in valid]
    ob = [float(p["observed"]) for p in valid]
    errs = [f - o for f, o in zip(fc, ob)]
    mean_bias = sum(errs) / n
    mae = sum(abs(e) for e in errs) / n
    rmse = math.sqrt(sum(e * e for e in errs) / n)

    mean_f = sum(fc) / n
    mean_o = sum(ob) / n
    num = sum((f - mean_f) * (o - mean_o) for f, o in zip(fc, ob))
    den_f = math.sqrt(sum((f - mean_f) ** 2 for f in fc))
    den_o = math.sqrt(sum((o - mean_o) ** 2 for o in ob))
    pearson_r = round(num / (den_f * den_o), 4) if (den_f > 0 and den_o > 0) else None

    by_lead: dict[str, list[tuple[float, float]]] = defaultdict(list)
    by_loc: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for p, f, o in zip(valid, fc, ob):
        if p.get("lead_hours") is not None:
            by_lead[str(int(p["lead_hours"]))].append((f, o))
        if p.get("location_key"):
            by_loc[str(p["location_key"])].append((f, o))

    def _agg(items: list[tuple[float, float]]) -> dict[str, Any]:
        m = len(items)
        es = [f - o for f, o in items]
        return {
            "n": m,
            "mean_bias": round(sum(es) / m, 4),
            "mae": round(sum(abs(e) for e in es) / m, 4),
            "rmse": round(math.sqrt(sum(e * e for e in es) / m), 4),
        }

    return {
        "status": "COMPUTED",
        "matched_pairs": n,
        "mean_bias": round(mean_bias, 4),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "pearson_r": pearson_r,
        "by_lead_hours": {k: _agg(v) for k, v in sorted(by_lead.items(), key=lambda x: int(x[0]))},
        "by_location": {k: _agg(v) for k, v in sorted(by_loc.items())},
    }


def compute_ensemble_crps(members: list[float], observed: float) -> float:
    """Exact empirical ensemble CRPS using O(M log M) sorted identity."""
    m = len(members)
    if m == 0:
        raise ValueError("Ensemble members must be non-empty for CRPS")
    s = sorted(float(x) for x in members)
    y = float(observed)
    term1 = sum(abs(x - y) for x in s) / m
    # Sum_{i<j} (x_j - x_i) = sum_{k=0}^{m-1} (2*k - m + 1) * x_k
    pair_sum = sum((2 * k - m + 1) * x for k, x in enumerate(s))
    term2 = pair_sum / (m * m)
    return max(0.0, term1 - term2)


def compute_probabilistic_skill(
    ensemble_cases: list[dict[str, Any]],
    *,
    event_threshold: float = 0.0,
    n_reliability_bins: int = 10,
) -> dict[str, Any]:
    """Compute CRPS, Brier Score, Brier Skill Score, Reliability Diagram, Sharpness, and Rank Histogram.

    Each item in ensemble_cases requires: members (list[float]), observed (float).
    """
    valid = [c for c in ensemble_cases if c.get("members") and c.get("observed") is not None]
    n = len(valid)
    if n == 0:
        return {
            "status": "INSUFFICIENT_DATA",
            "matched_pairs": 0,
            "crps_mean": None,
            "brier_score": None,
            "brier_skill_score": None,
            "sharpness": None,
            "reliability_bins": [],
            "rank_histogram": [],
        }

    crps_vals: list[float] = []
    probs: list[float] = []
    obs_bin: list[int] = []
    rank_counts: dict[int, int] = defaultdict(int)
    max_m = max(len(c["members"]) for c in valid)

    for c in valid:
        ms = [float(x) for x in c["members"]]
        y = float(c["observed"])
        crps_vals.append(compute_ensemble_crps(ms, y))
        p_event = sum(1 for x in ms if x >= event_threshold) / len(ms)
        probs.append(p_event)
        obs_bin.append(1 if y >= event_threshold else 0)
        rank = sum(1 for x in ms if x < y) + 1
        rank_counts[rank] += 1

    brier = sum((p - o) ** 2 for p, o in zip(probs, obs_bin)) / n
    base_rate = sum(obs_bin) / n
    brier_ref = base_rate * (1.0 - base_rate)
    bss = round(1.0 - (brier / brier_ref), 4) if brier_ref > 1e-12 else None

    mean_p = sum(probs) / n
    sharpness = sum((p - mean_p) ** 2 for p in probs) / n

    bins: list[dict[str, Any]] = []
    for b in range(n_reliability_bins):
        lo = b / n_reliability_bins
        hi = (b + 1) / n_reliability_bins
        in_bin = [
            (p, o)
            for p, o in zip(probs, obs_bin)
            if (lo <= p < hi) or (b == n_reliability_bins - 1 and p == 1.0)
        ]
        if in_bin:
            bins.append(
                {
                    "bin_low": round(lo, 2),
                    "bin_high": round(hi, 2),
                    "count": len(in_bin),
                    "mean_predicted_prob": round(sum(p for p, _ in in_bin) / len(in_bin), 4),
                    "observed_frequency": round(sum(o for _, o in in_bin) / len(in_bin), 4),
                }
            )
        else:
            bins.append(
                {
                    "bin_low": round(lo, 2),
                    "bin_high": round(hi, 2),
                    "count": 0,
                    "mean_predicted_prob": None,
                    "observed_frequency": None,
                }
            )

    rank_hist = [
        {"rank": r, "count": rank_counts.get(r, 0), "freq": round(rank_counts.get(r, 0) / n, 4)}
        for r in range(1, max_m + 2)
    ]

    return {
        "status": "COMPUTED",
        "matched_pairs": n,
        "event_threshold": event_threshold,
        "climatological_base_rate": round(base_rate, 4),
        "crps_mean": round(sum(crps_vals) / n, 4),
        "brier_score": round(brier, 4),
        "brier_skill_score": bss,
        "sharpness": round(sharpness, 4),
        "reliability_bins": bins,
        "rank_histogram": rank_hist,
    }


def _linear_interp_quantile_map(x: float, src_sorted: list[float], dst_sorted: list[float]) -> float:
    """Map scalar forecast x from empirical source distribution to target observation distribution."""
    n = len(src_sorted)
    if n == 0 or len(dst_sorted) != n:
        return x
    if n == 1:
        return x + (dst_sorted[0] - src_sorted[0])
    if x <= src_sorted[0]:
        return dst_sorted[0] + (x - src_sorted[0])
    if x >= src_sorted[-1]:
        return dst_sorted[-1] + (x - src_sorted[-1])
    for i in range(n - 1):
        if src_sorted[i] <= x <= src_sorted[i + 1]:
            span = src_sorted[i + 1] - src_sorted[i]
            frac = 0.0 if span == 0 else (x - src_sorted[i]) / span
            return dst_sorted[i] + frac * (dst_sorted[i + 1] - dst_sorted[i])
    return x


def evaluate_temporal_calibration(
    pairs: list[dict[str, Any]],
    *,
    train_fraction: float = 0.7,
    method: str = "additive_bias",
    enforce_sufficiency_gate: bool = True,
) -> dict[str, Any]:
    """Evaluate bias correction or empirical quantile mapping with strict temporal train/test separation.

    Requires valid_time_utc on each pair so future observations never leak into training.
    """
    raw_ordered = sorted(
        [p for p in pairs if p.get("forecast") is not None and p.get("observed") is not None and p.get("valid_time_utc")],
        key=lambda r: str(r["valid_time_utc"]),
    )
    seen_pair_keys: set[tuple[str, str, str]] = set()
    ordered: list[dict[str, Any]] = []
    duplicate_pairs_removed = 0
    for p in raw_ordered:
        if p.get("init_time_utc") is not None or p.get("location_key") is not None:
            pkey = (
                str(p.get("init_time_utc") or ""),
                str(p["valid_time_utc"]),
                str(p.get("location_key") or p.get("station_id") or ""),
            )
            if pkey in seen_pair_keys:
                duplicate_pairs_removed += 1
                continue
            seen_pair_keys.add(pkey)
        ordered.append(p)
    cycles = {str(p.get("init_time_utc") or p.get("valid_time_utc")) for p in ordered}
    n = len(ordered)
    sufficient = len(cycles) >= MIN_CALIBRATION_CYCLES and n >= MIN_CALIBRATION_PAIRS

    if enforce_sufficiency_gate and not sufficient:
        return {
            "calibration_status": "DEFERRED",
            "reason": f"Requires >= {MIN_CALIBRATION_CYCLES} cycles and >= {MIN_CALIBRATION_PAIRS} pairs; observed {len(cycles)} cycles and {n} pairs.",
            "cycles_observed": len(cycles),
            "pairs_observed": n,
            "duplicate_pairs_removed": duplicate_pairs_removed,
            "method": method,
            "leakage_free": True,
        }

    if n < 4:
        return {
            "calibration_status": "INSUFFICIENT_DATA",
            "cycles_observed": len(cycles),
            "pairs_observed": n,
            "method": method,
            "leakage_free": True,
        }

    split_idx = max(2, min(n - 2, int(n * train_fraction)))
    # Avoid splitting inside identical valid_time_utc timestamps when distinct timestamps exist
    while split_idx < n - 1 and str(ordered[split_idx]["valid_time_utc"]) == str(ordered[split_idx - 1]["valid_time_utc"]):
        split_idx += 1
    train = ordered[:split_idx]
    test = ordered[split_idx:]
    train_end = str(train[-1]["valid_time_utc"])
    test_start = str(test[0]["valid_time_utc"])

    raw_test_skill = compute_deterministic_skill(test)

    if method == "quantile_mapping":
        src_sorted = sorted(float(r["forecast"]) for r in train)
        dst_sorted = sorted(float(r["observed"]) for r in train)
        calibrated_test = [
            {**r, "forecast": _linear_interp_quantile_map(float(r["forecast"]), src_sorted, dst_sorted)}
            for r in test
        ]
        learned_params: dict[str, Any] = {"train_quantiles_n": len(src_sorted)}
    else:
        bias = sum(float(r["forecast"]) - float(r["observed"]) for r in train) / len(train)
        calibrated_test = [{**r, "forecast": float(r["forecast"]) - bias} for r in test]
        learned_params = {"learned_bias": round(bias, 4)}

    cal_test_skill = compute_deterministic_skill(calibrated_test)
    return {
        "calibration_status": "EVALUATED_OFFLINE" if not sufficient else "CALIBRATED_VERIFIED",
        "calibration_version": f"stage2-{method}-v1",
        "method": method,
        "leakage_free": test_start > train_end,
        "train_period": {"start": str(train[0]["valid_time_utc"]), "end": train_end, "n": len(train)},
        "test_period": {"start": test_start, "end": str(test[-1]["valid_time_utc"]), "n": len(test)},
        "cycles_observed": len(cycles),
        "pairs_observed": n,
        "duplicate_pairs_removed": duplicate_pairs_removed,
        "learned_params": learned_params,
        "raw_test_skill": raw_test_skill,
        "calibrated_test_skill": cal_test_skill,
    }


def decompose_forecast_uncertainty(
    *,
    ensemble_spread: float | None = None,
    intermodel_disagreement: float | None = None,
    observation_uncertainty: float | None = None,
    calibration_rmse: float | None = None,
    available_models: int = 0,
    expected_models: int = 3,
) -> dict[str, Any]:
    """Report distinct forecast uncertainty components separately without collapsing them."""
    return {
        "initial_condition_ensemble_spread": ensemble_spread,
        "intermodel_structural_disagreement": intermodel_disagreement,
        "observation_measurement_uncertainty": observation_uncertainty,
        "statistical_calibration_uncertainty_rmse": calibration_rmse,
        "data_availability_uncertainty": {
            "available_models": available_models,
            "expected_models": expected_models,
            "completeness_ratio": round(available_models / expected_models, 4) if expected_models > 0 else 0.0,
        },
        "note": "Uncertainty components represent distinct physical and statistical error sources and are never combined into a single scalar.",
    }


def compute_custom_threshold_probabilities(
    member_values: list[float],
    *,
    variable: str,
    unit: str,
    above_thresholds: list[float] | None = None,
    below_thresholds: list[float] | None = None,
    expected_members: int = 50,
) -> dict[str, Any]:
    """Compute quantiles, 50%/80% prediction intervals, and threshold probabilities from raw ensemble members."""
    from backend.ensemble_engine import compute_ensemble_statistics

    member_map = {i + 1: v for i, v in enumerate(member_values) if v is not None}
    stats = compute_ensemble_statistics(
        member_map, expected_members=expected_members, variable=variable, unit=unit
    )
    valid = [float(v) for v in member_map.values() if not math.isnan(float(v))]
    n = len(valid)
    above_probs = {
        str(t): round(sum(1 for x in valid if x >= t) / n, 4) if n > 0 else None
        for t in (above_thresholds or [])
    }
    below_probs = {
        str(t): round(sum(1 for x in valid if x <= t) / n, 4) if n > 0 else None
        for t in (below_thresholds or [])
    }
    wet_fraction = round(sum(1 for x in valid if x > 0.1) / n, 4) if (n > 0 and variable == "tp") else None
    return {
        "stats": stats,
        "prediction_intervals": {
            "iqr_50_pct": [stats.get("p25"), stats.get("p75")],
            "central_80_pct": [stats.get("p10"), stats.get("p90")],
        },
        "prob_exceeding": above_probs,
        "prob_below": below_probs,
        "zero_inflated_precip": {
            "measurable_precip_prob_gt_0_1mm": wet_fraction,
            "dry_member_fraction": round(1.0 - wet_fraction, 4) if wet_fraction is not None else None,
        }
        if variable == "tp"
        else None,
        "calibration_status": "RAW_ENSEMBLE_FREQUENCY_UNVERIFIED",
        "reliability_note": "Raw ensemble relative frequencies are NOT calibrated probabilities until >=30 cycles & >=120 pairs verify reliability.",
    }
