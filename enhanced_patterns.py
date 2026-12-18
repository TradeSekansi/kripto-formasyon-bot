#!/usr/bin/env python3
"""
Enhanced Chart Pattern Detector
Adds advanced patterns with price-normalized slope thresholds and overlap deduplication.
"""

from collections import defaultdict
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")


def _deduplicate_occurrences(occurrences, min_gap=5):
    """
    Merge overlapping or nearly identical sliding-window detections of the same pattern,
    keeping the most recent window in each cluster.
    """
    if not occurrences:
        return []

    sorted_occ = sorted(occurrences, key=lambda x: (x[0], x[1]))
    merged = [sorted_occ[0]]
    for start, end in sorted_occ[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end + min_gap:
            # Keep the fresher (later-ending) occurrence of the same cluster
            if end >= prev_end:
                merged[-1] = (min(prev_start, start), end)
        else:
            merged.append((start, end))
    return merged


class EnhancedPatternDetector:
    """Enhanced pattern detector with additional chart patterns."""

    def __init__(self):
        self.patterns = {}

    def detect_triangle_patterns(self, max_min, prices):
        """Detect triangle patterns (ascending, descending, symmetrical)."""
        patterns = defaultdict(list)

        for i in range(4, len(max_min) + 1):
            window = max_min.iloc[i - 4 : i]

            if window.index[-1] - window.index[0] > 180:
                continue

            highs = []
            lows = []
            for j in range(len(window)):
                pos = (i - 4) + j
                val = max_min.iloc[pos]
                prev_val = max_min.iloc[pos - 1] if pos > 0 else None
                next_val = max_min.iloc[pos + 1] if pos + 1 < len(max_min) else None

                if prev_val is not None and next_val is not None:
                    if val > prev_val and val > next_val:
                        highs.append(val)
                    elif val < prev_val and val < next_val:
                        lows.append(val)

            if len(highs) >= 2 and len(lows) >= 2:
                if (
                    abs(highs[-1] - highs[0]) < highs[0] * 0.02
                    and lows[-1] > lows[0] * 1.02
                ):
                    patterns["ASCENDING_TRIANGLE"].append(
                        (int(window.index[0]), int(window.index[-1]))
                    )

                if (
                    highs[-1] < highs[0] * 0.98
                    and abs(lows[-1] - lows[0]) < lows[0] * 0.02
                ):
                    patterns["DESCENDING_TRIANGLE"].append(
                        (int(window.index[0]), int(window.index[-1]))
                    )

                if highs[-1] < highs[0] * 0.98 and lows[-1] > lows[0] * 1.02:
                    patterns["SYMMETRICAL_TRIANGLE"].append(
                        (int(window.index[0]), int(window.index[-1]))
                    )

        return {k: _deduplicate_occurrences(v) for k, v in patterns.items()}

    def detect_wedge_patterns(self, max_min):
        """Detect wedge patterns (rising and falling)."""
        patterns = defaultdict(list)

        for i in range(5, len(max_min) + 1):
            window = max_min.iloc[i - 5 : i]

            if window.index[-1] - window.index[0] > 180:
                continue

            values = window.values.astype(float)
            indices = np.arange(len(values))

            z = np.polyfit(indices, values, 1)
            slope = z[0]

            trend = np.poly1d(z)
            residuals = values - trend(indices)
            variance = np.std(residuals)

            if slope > 0 and variance < np.mean(values) * 0.05:
                if max(residuals[:2]) > max(residuals[-2:]):
                    patterns["RISING_WEDGE"].append(
                        (int(window.index[0]), int(window.index[-1]))
                    )

            if slope < 0 and variance < np.mean(values) * 0.05:
                if abs(min(residuals[:2])) > abs(min(residuals[-2:])):
                    patterns["FALLING_WEDGE"].append(
                        (int(window.index[0]), int(window.index[-1]))
                    )

        return {k: _deduplicate_occurrences(v) for k, v in patterns.items()}

    def detect_flag_patterns(self, prices, max_min):
        """Detect bull and bear flag patterns using price-normalized slopes."""
        patterns = defaultdict(list)

        for i in range(10, len(prices) - 4):
            pole_start = max(0, i - 10)
            pole = prices.iloc[pole_start:i]
            base_price = pole["c"].iloc[0]
            if base_price <= 0:
                continue
            pole_change = (pole["c"].iloc[-1] - base_price) / base_price

            # Strong pole (>4% move)
            if abs(pole_change) < 0.04:
                continue

            flag = prices.iloc[i : min(i + 10, len(prices))]
            if len(flag) < 5:
                continue

            flag_mean = flag["c"].mean()
            if flag_mean <= 0:
                continue
            flag_volatility = flag["c"].std() / flag_mean

            # Percentage slope per candle (independent of asset price scale)
            flag_slope_pct = (
                (flag["c"].iloc[-1] - flag["c"].iloc[0])
                / flag["c"].iloc[0]
                / len(flag)
            )

            # Bull Flag: upward pole, mild downward/sideways consolidation
            if pole_change > 0.04 and flag_volatility < 0.025:
                if -0.008 < flag_slope_pct < 0.0005:
                    patterns["BULL_FLAG"].append((int(pole_start), int(i + len(flag) - 1)))

            # Bear Flag: downward pole, mild upward/sideways consolidation
            if pole_change < -0.04 and flag_volatility < 0.025:
                if -0.0005 < flag_slope_pct < 0.008:
                    patterns["BEAR_FLAG"].append((int(pole_start), int(i + len(flag) - 1)))

        return {k: _deduplicate_occurrences(v) for k, v in patterns.items()}

    def detect_channel_patterns(self, prices):
        """Detect channel patterns (ascending, descending, horizontal) with normalized slopes."""
        patterns = defaultdict(list)
        for window_size in (20, 45, 90):
            if len(prices) < window_size + 2:
                continue
            self._scan_channel_window(prices, window_size, patterns)
        return {k: _deduplicate_occurrences(v, min_gap=8) for k, v in patterns.items()}

    def _scan_channel_window(self, prices, window_size, patterns):
        for i in range(window_size, len(prices) + 1):
            window = prices.iloc[i - window_size : i]
            mean_price = window["c"].mean()
            if mean_price <= 0:
                continue

            highs = window["h"].rolling(5).max().dropna()
            lows = window["l"].rolling(5).min().dropna()

            x = np.arange(len(highs))
            if len(x) < 10 or len(lows) != len(highs):
                continue

            # Percentage slope per bar
            high_slope_pct = np.polyfit(x, highs.values, 1)[0] / mean_price
            low_slope_pct = np.polyfit(x, lows.values, 1)[0] / mean_price

            max_abs = max(abs(high_slope_pct), abs(low_slope_pct), 1e-6)
            parallel_diff = abs(high_slope_pct - low_slope_pct)

            # Slopes must be reasonably parallel
            if parallel_diff < max_abs * 0.25 or parallel_diff < 0.0005:
                avg_slope_pct = (high_slope_pct + low_slope_pct) / 2.0

                if avg_slope_pct > 0.001:
                    patterns["ASCENDING_CHANNEL"].append((int(i - window_size), int(i - 1)))
                elif avg_slope_pct < -0.001:
                    patterns["DESCENDING_CHANNEL"].append((int(i - window_size), int(i - 1)))
                else:
                    patterns["HORIZONTAL_CHANNEL"].append((int(i - window_size), int(i - 1)))

    def detect_cup_and_handle(self, prices, max_min):
        """Detect cup and handle pattern (bullish)."""
        patterns = defaultdict(list)

        for cup_len in (30, 60, 120):
            if len(prices) < cup_len + 8:
                continue
            self._scan_cup_window(prices, cup_len, patterns)
        return {k: _deduplicate_occurrences(v, min_gap=10) for k, v in patterns.items()}

    def _scan_cup_window(self, prices, cup_len, patterns):
        edge = max(5, cup_len // 6)
        handle_max = max(10, cup_len // 4)
        for i in range(cup_len, len(prices) - 5):
            cup_window = prices.iloc[i - cup_len : i]

            mid_point = len(cup_window) // 2
            left_high = cup_window.iloc[:edge]["c"].max()
            right_high = cup_window.iloc[-edge:]["c"].max()
            bottom = cup_window.iloc[max(0, mid_point - edge) : min(len(cup_window), mid_point + edge)]["c"].min()

            if left_high <= 0:
                continue

            if abs(left_high - right_high) < left_high * 0.06:
                if bottom < left_high * 0.88:
                    handle = prices.iloc[i : min(i + handle_max, len(prices))]
                    if len(handle) > 5:
                        handle_high = handle["c"].max()
                        handle_low = handle["c"].min()

                        if handle_low > right_high * 0.92 and handle_high < right_high * 1.03:
                            patterns["CUP_AND_HANDLE"].append(
                                (int(i - cup_len), int(i + len(handle) - 1))
                            )

    def detect_all_patterns(self, prices, max_min):
        """Detect all enhanced patterns."""
        all_patterns = {}

        all_patterns.update(self.detect_triangle_patterns(max_min, prices))
        all_patterns.update(self.detect_wedge_patterns(max_min))
        all_patterns.update(self.detect_flag_patterns(prices, max_min))
        all_patterns.update(self.detect_channel_patterns(prices))
        all_patterns.update(self.detect_cup_and_handle(prices, max_min))

        return all_patterns