#!/usr/bin/env python3
"""
Tangent (non-cutting) trendline optimization engine inspired by
neurotrader888/TechnicalAnalysisAutomation and pytrendline.

Instead of ordinary least-squares regression (which cuts through candle bodies),
this module fits exact upper resistance and lower support envelope lines anchored
to real candle highs and lows, and returns the exact pivot touch indices.
"""

from typing import Dict, List, Optional, Tuple

import numpy as np
import pandas as pd


def _check_trend_line(support: bool, pivot: int, slope: float, y: np.ndarray) -> float:
    """
    Compute sum of squared distances from line passing through `pivot` with `slope`.
    Returns -1.0 if any bar violates the envelope (cuts through the line).
    """
    intercept = -slope * pivot + y[pivot]
    line_vals = slope * np.arange(len(y), dtype=float) + intercept
    diffs = line_vals - y

    # Small floating-point tolerance (0.05% of price) for numerical stability
    tol = max(float(np.mean(y)) * 0.0005, 1e-9)

    if support and diffs.max() > tol:
        return -1.0
    if not support and diffs.min() < -tol:
        return -1.0

    return float(np.sum(diffs ** 2))


def _optimize_slope(support: bool, pivot: int, init_slope: float, y: np.ndarray) -> Tuple[float, float]:
    """
    Coordinate-descent optimization of trendline slope anchored at `pivot`
    so the line hugs the candles tightly without cutting through any bar.
    """
    slope_unit = (float(y.max()) - float(y.min())) / max(len(y), 1)
    if slope_unit <= 0:
        return 0.0, float(y[pivot])

    opt_step = 1.0
    min_step = 0.0001
    curr_step = opt_step

    best_slope = init_slope
    best_err = _check_trend_line(support, pivot, init_slope, y)
    if best_err < 0.0:
        best_slope = 0.0
        best_err = _check_trend_line(support, pivot, 0.0, y)
        if best_err < 0.0:
            # Anchor at extreme point so envelope is always valid
            pivot = int(np.argmin(y)) if support else int(np.argmax(y))
            best_err = _check_trend_line(support, pivot, 0.0, y)

    get_derivative = True
    derivative = 0.0

    while curr_step > min_step:
        if get_derivative:
            slope_change = best_slope + slope_unit * min_step
            test_err = _check_trend_line(support, pivot, slope_change, y)
            derivative = test_err - best_err

            if test_err < 0.0:
                slope_change = best_slope - slope_unit * min_step
                test_err = _check_trend_line(support, pivot, slope_change, y)
                derivative = best_err - test_err

            if test_err < 0.0:
                break
            get_derivative = False

        if derivative > 0.0:
            test_slope = best_slope - slope_unit * curr_step
        else:
            test_slope = best_slope + slope_unit * curr_step

        test_err = _check_trend_line(support, pivot, test_slope, y)
        if test_err < 0.0 or test_err >= best_err:
            curr_step *= 0.5
        else:
            best_err = test_err
            best_slope = test_slope
            get_derivative = True

    intercept = -best_slope * pivot + float(y[pivot])
    return float(best_slope), float(intercept)


def fit_tangent_trendlines(
    highs: np.ndarray, lows: np.ndarray, closes: Optional[np.ndarray] = None
) -> Dict[str, object]:
    """
    Fit non-cutting upper resistance and lower support tangent trendlines
    over a formation window (indices 0..N-1).

    Returns dict with:
      - upper_slope, upper_intercept, upper_touches (list of local indices)
      - lower_slope, lower_intercept, lower_touches (list of local indices)
    """
    h = np.asarray(highs, dtype=float)
    l = np.asarray(lows, dtype=float)
    c = np.asarray(closes, dtype=float) if closes is not None else (h + l) / 2.0
    n = len(h)
    x = np.arange(n, dtype=float)

    # Initial slope guess from linear fit on closes
    init_slope, init_int = np.polyfit(x, c, 1)
    line_points = init_slope * x + init_int

    upper_pivot = int((h - line_points).argmax())
    lower_pivot = int((l - line_points).argmin())

    u_slope, u_int = _optimize_slope(False, upper_pivot, float(init_slope), h)
    l_slope, l_int = _optimize_slope(True, lower_pivot, float(init_slope), l)

    # Identify actual candle touch points (within 0.35% of the line)
    u_line = u_slope * x + u_int
    l_line = l_slope * x + l_int
    u_tol = max(float(np.mean(h)) * 0.0035, 1e-9)
    l_tol = max(float(np.mean(l)) * 0.0035, 1e-9)

    u_touches = [int(i) for i in range(n) if abs(u_line[i] - h[i]) <= u_tol]
    l_touches = [int(i) for i in range(n) if abs(l_line[i] - l[i]) <= l_tol]

    return {
        "upper_slope": u_slope,
        "upper_intercept": u_int,
        "upper_touches": u_touches,
        "lower_slope": l_slope,
        "lower_intercept": l_int,
        "lower_touches": l_touches,
    }


def compute_pattern_geometry(
    prices: pd.DataFrame,
    max_min: pd.Series,
    pattern_name: str,
    start_idx: int,
    end_idx: int,
) -> Optional[Dict[str, object]]:
    """
    Single source of truth for pattern lines used by BOTH breakout verification
    and chart rendering. All line equations are expressed in global candle index `x`:
        y(x) = slope * x + intercept
    """
    if start_idx < 0 or end_idx >= len(prices) or end_idx <= start_idx:
        return None

    seg = max_min[(max_min.index >= start_idx) & (max_min.index <= end_idx)]
    pat_df = prices.iloc[start_idx : end_idx + 1]

    # 1. Reversal patterns with neckline (HS, IHS, DB, DT)
    if pattern_name in ("HS", "IHS", "DB", "DT"):
        if len(seg) < 5:
            return None
        x_neck = np.array([seg.index[1], seg.index[3]], dtype=float)
        y_neck = np.array([seg.iloc[1], seg.iloc[3]], dtype=float)
        if x_neck[1] == x_neck[0]:
            return None
        m, b_int = np.polyfit(x_neck, y_neck, 1)
        return {
            "kind": "reversal",
            "seg_x": seg.index.values.astype(int),
            "seg_y": seg.values.astype(float),
            "neckline": (float(m), float(b_int)),
            "expected": "up" if pattern_name in ("IHS", "DB") else "down",
        }

    # 2. Triangles & Wedges: exact tangent upper resistance & lower support
    if pattern_name in (
        "ASCENDING_TRIANGLE",
        "DESCENDING_TRIANGLE",
        "SYMMETRICAL_TRIANGLE",
        "RISING_WEDGE",
        "FALLING_WEDGE",
    ):
        if len(pat_df) < 4:
            return None
        fit = fit_tangent_trendlines(
            pat_df["h"].values, pat_df["l"].values, pat_df["c"].values
        )
        # Convert local intercepts (x_local = x - start_idx) to global index x
        u_m = fit["upper_slope"]
        u_b = fit["upper_intercept"] - u_m * start_idx
        l_m = fit["lower_slope"]
        l_b = fit["lower_intercept"] - l_m * start_idx

        expected = "both"
        if pattern_name in ("ASCENDING_TRIANGLE", "FALLING_WEDGE"):
            expected = "up"
        elif pattern_name in ("DESCENDING_TRIANGLE", "RISING_WEDGE"):
            expected = "down"

        return {
            "kind": "envelope",
            "upper": (float(u_m), float(u_b)),
            "lower": (float(l_m), float(l_b)),
            "upper_touches": [start_idx + i for i in fit["upper_touches"]],
            "lower_touches": [start_idx + i for i in fit["lower_touches"]],
            "expected": expected,
        }

    # 3. Channels: parallel non-cutting upper and lower envelope bands
    if pattern_name in ("ASCENDING_CHANNEL", "DESCENDING_CHANNEL", "HORIZONTAL_CHANNEL"):
        if len(pat_df) < 4:
            return None
        fit = fit_tangent_trendlines(
            pat_df["h"].values, pat_df["l"].values, pat_df["c"].values
        )
        avg_m = (fit["upper_slope"] + fit["lower_slope"]) / 2.0
        x_glob = np.arange(start_idx, end_idx + 1, dtype=float)
        u_b = float(np.max(pat_df["h"].values - avg_m * x_glob))
        l_b = float(np.min(pat_df["l"].values - avg_m * x_glob))

        u_tol = max(float(pat_df["h"].mean()) * 0.0035, 1e-9)
        l_tol = max(float(pat_df["l"].mean()) * 0.0035, 1e-9)
        u_touches = [
            int(start_idx + i)
            for i, val in enumerate(pat_df["h"].values)
            if abs((avg_m * (start_idx + i) + u_b) - val) <= u_tol
        ]
        l_touches = [
            int(start_idx + i)
            for i, val in enumerate(pat_df["l"].values)
            if abs((avg_m * (start_idx + i) + l_b) - val) <= l_tol
        ]

        return {
            "kind": "channel",
            "upper": (float(avg_m), u_b),
            "lower": (float(avg_m), l_b),
            "upper_touches": u_touches,
            "lower_touches": l_touches,
            "expected": "both",
        }

    # 4. Flags: flagpole + tangent consolidation channel
    if pattern_name in ("BULL_FLAG", "BEAR_FLAG"):
        split_idx = min(start_idx + 10, end_idx)
        pole_df = prices.iloc[start_idx : split_idx + 1]
        flag_df = prices.iloc[split_idx : end_idx + 1]
        if len(pole_df) < 2 or len(flag_df) < 3:
            return None

        fit = fit_tangent_trendlines(
            flag_df["h"].values, flag_df["l"].values, flag_df["c"].values
        )
        avg_m = (fit["upper_slope"] + fit["lower_slope"]) / 2.0
        xf_glob = np.arange(split_idx, end_idx + 1, dtype=float)
        u_b = float(np.max(flag_df["h"].values - avg_m * xf_glob))
        l_b = float(np.min(flag_df["l"].values - avg_m * xf_glob))

        return {
            "kind": "flag",
            "pole_x": (int(start_idx), int(split_idx)),
            "pole_y": (float(pole_df["c"].iloc[0]), float(pole_df["c"].iloc[-1])),
            "flag_start": int(split_idx),
            "upper": (float(avg_m), u_b),
            "lower": (float(avg_m), l_b),
            "expected": "up" if pattern_name == "BULL_FLAG" else "down",
        }

    # 5. Cup and Handle: rim resistance + parabolic cup curve
    if pattern_name == "CUP_AND_HANDLE":
        cup_end = min(start_idx + 30, end_idx)
        cup_df = prices.iloc[start_idx : cup_end + 1]
        if len(cup_df) < 6:
            return None
        rim = float(max(cup_df.iloc[:5]["h"].max(), cup_df.iloc[-5:]["h"].max()))
        return {
            "kind": "cup",
            "cup_start": int(start_idx),
            "cup_end": int(cup_end),
            "rim": rim,
            "expected": "up",
        }

    return None


def _count_distinct_touches(touch_indices: List[int], min_sep: int = 3) -> List[int]:
    """Group adjacent candle touches into distinct pivot touches separated by at least `min_sep` bars."""
    if not touch_indices:
        return []
    sorted_t = sorted(touch_indices)
    distinct = [sorted_t[0]]
    for idx in sorted_t[1:]:
        if idx - distinct[-1] >= min_sep:
            distinct.append(idx)
    return distinct


def validate_pattern_geometry(
    prices: pd.DataFrame,
    geom: Dict[str, object],
    pattern_name: str,
    start_idx: int,
    end_idx: int,
) -> bool:
    """
    Strict trader-grade geometric filter to eliminate short, single-touch,
    mis-sloped, or non-converging garbage patterns.
    """
    width = end_idx - start_idx + 1
    kind = geom["kind"]
    mean_price = float(prices["c"].iloc[start_idx : end_idx + 1].mean())
    if mean_price <= 0:
        return False

    # 1. Minimum duration gate (no 7-candle "daily wedges"!)
    min_bars = 14 if kind == "flag" else 18
    if width < min_bars:
        return False

    # 2. Envelope (Triangles & Wedges) strict touch + slope + convergence check
    if kind == "envelope":
        u_touches = _count_distinct_touches(geom.get("upper_touches", []), min_sep=3)
        l_touches = _count_distinct_touches(geom.get("lower_touches", []), min_sep=3)
        if len(u_touches) < 2 or len(l_touches) < 2:
            return False

        # Touches should span across the pattern, not clump in one corner
        if (u_touches[-1] - u_touches[0]) < width * 0.25:
            return False
        if (l_touches[-1] - l_touches[0]) < width * 0.25:
            return False

        u_m, u_b = geom["upper"]
        l_m, l_b = geom["lower"]
        u_slope_pct = u_m / mean_price
        l_slope_pct = l_m / mean_price

        # Height must actually converge (narrow by at least 20%)
        h_start = (u_m * start_idx + u_b) - (l_m * start_idx + l_b)
        h_end = (u_m * end_idx + u_b) - (l_m * end_idx + l_b)
        if h_start <= 0 or h_end <= 0 or h_end > h_start * 0.82:
            return False

        # Verify slopes match the exact textbook pattern definition
        if pattern_name == "SYMMETRICAL_TRIANGLE":
            if not (u_slope_pct < -0.0005 and l_slope_pct > 0.0005):
                return False
        elif pattern_name == "ASCENDING_TRIANGLE":
            if not (abs(u_slope_pct) <= 0.0025 and l_slope_pct > 0.0005):
                return False
        elif pattern_name == "DESCENDING_TRIANGLE":
            if not (u_slope_pct < -0.0005 and abs(l_slope_pct) <= 0.0025):
                return False
        elif pattern_name == "FALLING_WEDGE":
            if not (u_slope_pct < -0.0005 and l_slope_pct < -0.0001 and u_m < l_m * 1.15):
                return False
        elif pattern_name == "RISING_WEDGE":
            if not (u_slope_pct > 0.0001 and l_slope_pct > 0.0005 and l_m > u_m * 1.15):
                return False

        # Store cleaned distinct touches for crisp chart markers
        geom["upper_touches"] = u_touches
        geom["lower_touches"] = l_touches
        return True

    # 3. Channels: require at least 2 distinct touches on both upper and lower bands
    if kind == "channel":
        u_touches = _count_distinct_touches(geom.get("upper_touches", []), min_sep=3)
        l_touches = _count_distinct_touches(geom.get("lower_touches", []), min_sep=3)
        if len(u_touches) < 2 or len(l_touches) < 2:
            return False
        if (u_touches[-1] - u_touches[0]) < width * 0.25 or (l_touches[-1] - l_touches[0]) < width * 0.25:
            return False
        geom["upper_touches"] = u_touches
        geom["lower_touches"] = l_touches
        return True

    # 4. Flags: consolidation must be at least 5 bars
    if kind == "flag":
        if (end_idx - geom["flag_start"]) < 5:
            return False
        return True

    return True
