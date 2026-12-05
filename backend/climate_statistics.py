"""Stage 2.2B / S2-05 Climate Trends, Anomalies & ETCCDI Extreme Statistics Engine.

Scientific rules enforced:
- Clear separation between reference baseline period (e.g. 1991-2020) and analysis period.
- Non-parametric Theil-Sen slope + Mann-Kendall significance + Hamed-Rao (1998)
  autocorrelation-adjusted Mann-Kendall test for serially correlated climate series.
- Standard ETCCDI extreme indices (TXx, TNn, SU35, TR20, Rx1day, Rx5day, R10mm, R20mm, CDD, CWD)
  with documented formulas, thresholds, units, and missing-data rules.
- Statistical trend significance never implies causal attribution.
"""
from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from typing import Any

INDIA_SEASONS: dict[str, tuple[int, ...]] = {
    "DJF": (12, 1, 2),
    "MAM": (3, 4, 5),
    "JJAS": (6, 7, 8, 9),
    "OND": (10, 11, 12),
}

ETCCDI_DEFINITIONS: dict[str, dict[str, str]] = {
    "TXx": {"formula": "max(TX_ij)", "threshold": "None (annual/period maximum)", "unit": "degC", "reference": "ETCCDI / WMO-TD No. 1500"},
    "TNn": {"formula": "min(TN_ij)", "threshold": "None (annual/period minimum)", "unit": "degC", "reference": "ETCCDI / WMO-TD No. 1500"},
    "SU35": {"formula": "count(TX_ij >= 35.0)", "threshold": ">= 35.0 degC", "unit": "days", "reference": "Regional heat-stress adaptation of ETCCDI SU"},
    "TR20": {"formula": "count(TN_ij >= 20.0)", "threshold": ">= 20.0 degC", "unit": "days", "reference": "ETCCDI Tropical Nights (TR)"},
    "Rx1day": {"formula": "max(PR_ij)", "threshold": "None (1-day maximum)", "unit": "mm", "reference": "ETCCDI Rx1day"},
    "Rx5day": {"formula": "max(sum_{k=0..4} PR_{i-k})", "threshold": "5-day consecutive sum", "unit": "mm", "reference": "ETCCDI Rx5day"},
    "R10mm": {"formula": "count(PR_ij >= 10.0)", "threshold": ">= 10.0 mm/day", "unit": "days", "reference": "ETCCDI R10mm"},
    "R20mm": {"formula": "count(PR_ij >= 20.0)", "threshold": ">= 20.0 mm/day", "unit": "days", "reference": "ETCCDI R20mm"},
    "CDD": {"formula": "max consecutive days with PR < 1.0 mm", "threshold": "< 1.0 mm/day", "unit": "days", "reference": "ETCCDI CDD"},
    "CWD": {"formula": "max consecutive days with PR >= 1.0 mm", "threshold": ">= 1.0 mm/day", "unit": "days", "reference": "ETCCDI CWD"},
}


def _normal_two_sided_p(z: float) -> float:
    """Two-sided p-value from standard normal Z using math.erfc."""
    return round(math.erfc(abs(z) / math.sqrt(2.0)), 6)


def _rankdata(vals: list[float]) -> list[float]:
    """Average-tie ranks (1-indexed) for Hamed-Rao rank autocorrelation."""
    indexed = sorted(enumerate(vals), key=lambda x: x[1])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(indexed):
        j = i
        while j + 1 < len(indexed) and indexed[j + 1][1] == indexed[i][1]:
            j += 1
        avg_rank = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[indexed[k][0]] = avg_rank
        i = j + 1
    return ranks


def compute_climate_trends(
    years: list[int | float],
    values: list[float | None],
    *,
    variable: str = "t2m",
    unit: str = "degC",
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Compute OLS slope, Theil-Sen slope + 95% CI, Mann-Kendall, and Hamed-Rao autocorrelation-adjusted MK."""
    pts = [(float(x), float(y)) for x, y in zip(years, values) if y is not None and not math.isnan(float(y))]
    pts.sort(key=lambda t: t[0])
    n = len(pts)
    missing_count = len(values) - n
    if n < 4:
        return {
            "status": "INSUFFICIENT_DATA",
            "variable": variable,
            "unit": unit,
            "sample_size": n,
            "missing_count": missing_count,
            "note": "At least 4 valid observations are required for trend & Mann-Kendall estimation.",
        }

    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    mx = sum(xs) / n
    my = sum(ys) / n
    sxx = sum((x - mx) ** 2 for x in xs)
    ols_slope = sum((x - mx) * (y - my) for x, y in pts) / sxx if sxx > 0 else 0.0

    # Theil-Sen pairwise slopes
    slopes: list[float] = []
    for i in range(n - 1):
        for j in range(i + 1, n):
            dx = xs[j] - xs[i]
            if dx != 0:
                slopes.append((ys[j] - ys[i]) / dx)
    slopes.sort()
    m_slopes = len(slopes)
    theil_sen = (
        slopes[m_slopes // 2]
        if m_slopes % 2 == 1
        else 0.5 * (slopes[m_slopes // 2 - 1] + slopes[m_slopes // 2])
    )

    # Mann-Kendall S and tie-corrected variance
    s_stat = 0
    for i in range(n - 1):
        for j in range(i + 1, n):
            if ys[j] > ys[i]:
                s_stat += 1
            elif ys[j] < ys[i]:
                s_stat -= 1

    tie_counts: dict[float, int] = defaultdict(int)
    for y in ys:
        tie_counts[y] += 1
    tie_term = sum(t * (t - 1) * (2 * t + 5) for t in tie_counts.values() if t > 1)
    var_s = (n * (n - 1) * (2 * n + 5) - tie_term) / 18.0

    # Hamed-Rao (1998) lag-1 autocorrelation adjustment on detrended ranks
    detrended = [y - theil_sen * (x - mx) for x, y in pts]
    ranks = _rankdata(detrended)
    mr = sum(ranks) / n
    num_r1 = sum((ranks[i] - mr) * (ranks[i + 1] - mr) for i in range(n - 1))
    den_r1 = sum((r - mr) ** 2 for r in ranks)
    r1 = (num_r1 / den_r1) if den_r1 > 0 else 0.0
    if abs(r1) >= 0.99:
        r1 = math.copysign(0.99, r1)
    n_ns = 1.0 + (2.0 / (n * (n - 1) * (n - 2))) * (
        (n - 1) * (n - 2) * r1 * (1.0 - r1)
    ) if n > 2 else 1.0
    n_ns = max(0.2, n_ns)
    var_s_adj = var_s * n_ns

    def _mk_z(s_val: int, v_val: float) -> float:
        if v_val <= 0 or s_val == 0:
            return 0.0
        return (s_val - 1.0) / math.sqrt(v_val) if s_val > 0 else (s_val + 1.0) / math.sqrt(v_val)

    z_mk = _mk_z(s_stat, var_s)
    p_mk = _normal_two_sided_p(z_mk)
    z_hr = _mk_z(s_stat, var_s_adj)
    p_hr = _normal_two_sided_p(z_hr)

    # 95% CI for Theil-Sen slope using normal approximation on C_alpha = Z_{1-alpha/2} * sqrt(var_s)
    c_alpha = 1.95996 * math.sqrt(max(0.0, var_s))
    m1 = max(0, int(math.floor((m_slopes - c_alpha) / 2.0)))
    m2 = min(m_slopes - 1, int(math.ceil((m_slopes + c_alpha) / 2.0)))

    return {
        "status": "COMPUTED",
        "variable": variable,
        "unit": unit,
        "period": {"start": int(xs[0]), "end": int(xs[-1])},
        "sample_size": n,
        "missing_count": missing_count,
        "ols_slope_per_year": round(ols_slope, 5),
        "ols_slope_per_decade": round(ols_slope * 10.0, 4),
        "theil_sen_slope_per_year": round(theil_sen, 5),
        "theil_sen_slope_per_decade": round(theil_sen * 10.0, 4),
        "theil_sen_ci95_per_decade": [round(slopes[m1] * 10.0, 4), round(slopes[m2] * 10.0, 4)],
        "mann_kendall": {
            "S": s_stat,
            "Z": round(z_mk, 4),
            "p_value": p_mk,
            "significant_at_alpha": p_mk < alpha,
        },
        "hamed_rao_autocorr_adjusted": {
            "lag1_rank_autocorr": round(r1, 4),
            "variance_inflation_factor": round(n_ns, 4),
            "Z_adj": round(z_hr, 4),
            "p_value_adj": p_hr,
            "significant_at_alpha": p_hr < alpha,
        },
        "alpha": alpha,
        "caveat": "Statistical trend significance describes historical temporal association and does not establish physical causation.",
    }


def compute_anomaly_series(
    records: list[dict[str, Any]],
    *,
    baseline_start_year: int = 1991,
    baseline_end_year: int = 2020,
    variable: str = "t2m",
    unit: str = "degC",
) -> dict[str, Any]:
    """Compute annual anomalies, standardized z-scores, and empirical percentile ranks vs documented baseline."""
    by_year: dict[int, list[float]] = defaultdict(list)
    for r in records:
        if r.get("value") is None:
            continue
        yr = int(r["year"]) if "year" in r else date.fromisoformat(str(r["valid_date"])[:10]).year
        by_year[yr].append(float(r["value"]))

    annual_means = {yr: sum(vs) / len(vs) for yr, vs in sorted(by_year.items()) if vs}
    base_vals = [v for yr, v in annual_means.items() if baseline_start_year <= yr <= baseline_end_year]
    if len(base_vals) < 3:
        return {
            "status": "INSUFFICIENT_BASELINE",
            "baseline_period": f"{baseline_start_year}-{baseline_end_year}",
            "baseline_years_available": len(base_vals),
            "variable": variable,
            "unit": unit,
            "series": [],
        }

    base_mean = sum(base_vals) / len(base_vals)
    base_std = math.sqrt(sum((v - base_mean) ** 2 for v in base_vals) / (len(base_vals) - 1)) if len(base_vals) > 1 else 0.0
    sorted_base = sorted(base_vals)

    series: list[dict[str, Any]] = []
    for yr, val in annual_means.items():
        anom = val - base_mean
        z_score = (anom / base_std) if base_std > 1e-12 else None
        pct_rank = sum(1 for b in sorted_base if b <= val) / len(sorted_base) * 100.0
        series.append(
            {
                "year": yr,
                "value": round(val, 3),
                "baseline_mean": round(base_mean, 3),
                "anomaly": round(anom, 3),
                "standardized_z": round(z_score, 3) if z_score is not None else None,
                "historical_percentile": round(pct_rank, 1),
            }
        )

    return {
        "status": "COMPUTED",
        "baseline_period": f"{baseline_start_year}-{baseline_end_year}",
        "baseline_years_available": len(base_vals),
        "baseline_mean": round(base_mean, 3),
        "baseline_std": round(base_std, 3),
        "variable": variable,
        "unit": unit,
        "series": series,
    }


def compute_etccdi_extremes(daily_records: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute ETCCDI extreme temperature and precipitation indices from daily records.

    Expected keys per daily record: valid_date (YYYY-MM-DD), optional tmax, tmin, tp.
    Missing values (None) are excluded per-index without treating missing precipitation as 0.
    """
    ordered = sorted(daily_records, key=lambda r: str(r["valid_date"]))
    if not ordered:
        return {"status": "INSUFFICIENT_DATA", "days_total": 0, "indices": {}, "definitions": ETCCDI_DEFINITIONS}

    tmax_vals = [float(r["tmax"]) for r in ordered if r.get("tmax") is not None]
    tmin_vals = [float(r["tmin"]) for r in ordered if r.get("tmin") is not None]
    tp_vals = [float(r["tp"]) for r in ordered if r.get("tp") is not None]

    indices: dict[str, Any] = {}
    if tmax_vals:
        indices["TXx"] = {"value": round(max(tmax_vals), 2), "unit": "degC", "valid_days": len(tmax_vals)}
        indices["SU35"] = {"value": sum(1 for v in tmax_vals if v >= 35.0), "unit": "days", "valid_days": len(tmax_vals)}
    if tmin_vals:
        indices["TNn"] = {"value": round(min(tmin_vals), 2), "unit": "degC", "valid_days": len(tmin_vals)}
        indices["TR20"] = {"value": sum(1 for v in tmin_vals if v >= 20.0), "unit": "days", "valid_days": len(tmin_vals)}
    if tp_vals:
        indices["Rx1day"] = {"value": round(max(tp_vals), 2), "unit": "mm", "valid_days": len(tp_vals)}
        # Rx5day requires 5 consecutive calendar days without missing gaps
        rx5_windows: list[float] = []
        for i in range(len(ordered) - 4):
            win = ordered[i : i + 5]
            if any(w.get("tp") is None for w in win):
                continue
            d0 = date.fromisoformat(str(win[0]["valid_date"])[:10])
            d4 = date.fromisoformat(str(win[4]["valid_date"])[:10])
            if (d4 - d0).days == 4:
                rx5_windows.append(sum(float(w["tp"]) for w in win))
        if rx5_windows:
            indices["Rx5day"] = {"value": round(max(rx5_windows), 2), "unit": "mm", "valid_days": len(tp_vals)}
        indices["R10mm"] = {"value": sum(1 for v in tp_vals if v >= 10.0), "unit": "days", "valid_days": len(tp_vals)}
        indices["R20mm"] = {"value": sum(1 for v in tp_vals if v >= 20.0), "unit": "days", "valid_days": len(tp_vals)}

        # Consecutive dry (<1.0 mm) and wet (>=1.0 mm) spells reset on missing days
        max_cdd = cur_cdd = max_cwd = cur_cwd = 0
        for r in ordered:
            v = r.get("tp")
            if v is None:
                cur_cdd = cur_cwd = 0
                continue
            fv = float(v)
            if fv < 1.0:
                cur_cdd += 1
                cur_cwd = 0
                max_cdd = max(max_cdd, cur_cdd)
            else:
                cur_cwd += 1
                cur_cdd = 0
                max_cwd = max(max_cwd, cur_cwd)
        indices["CDD"] = {"value": max_cdd, "unit": "days", "valid_days": len(tp_vals)}
        indices["CWD"] = {"value": max_cwd, "unit": "days", "valid_days": len(tp_vals)}

    return {
        "status": "COMPUTED" if indices else "INSUFFICIENT_DATA",
        "days_total": len(ordered),
        "period": {"start": str(ordered[0]["valid_date"])[:10], "end": str(ordered[-1]["valid_date"])[:10]},
        "indices": indices,
        "definitions": ETCCDI_DEFINITIONS,
        "missing_data_rule": "Missing daily values are excluded per-index; consecutive-day spells (CDD/CWD) break at missing dates.",
    }
