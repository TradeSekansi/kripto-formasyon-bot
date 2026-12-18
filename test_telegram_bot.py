#!/usr/bin/env python3
"""
Verification suite for the upgraded crypto chart pattern Telegram bot.
Tests pattern fixes, fresh-pattern filtering, SQLite deduplication,
candlestick chart rendering, and Telegram payload building without live network calls.
"""

import os
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import numpy as np
import pandas as pd

from bot_scanner import filter_fresh_patterns
from chart_drawer import render_pattern_chart
from enhanced_patterns import EnhancedPatternDetector
from pattern_detector import PatternDetector
from state_store import AlertStateStore
from telegram_notifier import TelegramNotifier, build_alert_caption


def _make_synthetic_ohlcv(close_series: np.ndarray, freq: str = "1h") -> pd.DataFrame:
    n = len(close_series)
    idx = pd.date_range("2026-12-01 00:00", periods=n, freq=freq)
    opens = np.roll(close_series, 1)
    opens[0] = close_series[0]
    spread = np.maximum(close_series * 0.006, 0.5)
    highs = np.maximum(opens, close_series) + spread
    lows = np.minimum(opens, close_series) - spread
    vols = np.linspace(1200, 3400, n) + np.abs(np.sin(np.arange(n))) * 900
    return pd.DataFrame(
        {"o": opens, "h": highs, "l": lows, "c": close_series, "v": vols},
        index=idx,
    )


class TestTelegramPatternBot(unittest.TestCase):
    def test_double_top_tolerance_enforced(self):
        detector = PatternDetector("BTCUSDT", "1h")
        # Peaks b=110 and d=130 differ by >2% -> should NOT trigger DT
        bad_mm = pd.Series([100.0, 110.0, 102.0, 130.0, 99.0], index=[5, 10, 15, 20, 25])
        res_bad = detector.find_patterns(bad_mm)
        self.assertNotIn("DT", res_bad)

        # Peaks b=110 and d=111 differ by <2% -> SHOULD trigger DT
        good_mm = pd.Series([100.0, 110.0, 102.0, 111.0, 99.0], index=[5, 10, 15, 20, 25])
        res_good = detector.find_patterns(good_mm)
        self.assertIn("DT", res_good)

    def test_channel_detection_scale_invariant(self):
        enhanced = EnhancedPatternDetector()
        # Rising channel at BTC price scale (~90,000)
        t = np.arange(60)
        btc_close = 90000 + t * 180 + np.sin(t * 0.9) * 450
        df_btc = _make_synthetic_ohlcv(btc_close)
        ch_btc = enhanced.detect_channel_patterns(df_btc)
        self.assertIn("ASCENDING_CHANNEL", ch_btc)
        # Deduplication ensures we don't emit dozens of overlapping duplicates
        self.assertLessEqual(len(ch_btc["ASCENDING_CHANNEL"]), 4)

    def test_fresh_pattern_filter(self):
        all_p = {
            "HS": [(10, 40), (150, 195)],
            "BULL_FLAG": [(20, 45)],
        }
        fresh = filter_fresh_patterns(all_p, total_candles=200, recent_bars=8)
        self.assertEqual(fresh, [("HS", 150, 195)])

    def test_state_store_deduplication(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db = os.path.join(tmpdir, "state.db")
            store = AlertStateStore(db)
            self.assertFalse(store.was_sent("BTCUSDT", "1h", "HS", "2026-12-10 00:00"))
            store.mark_sent("BTCUSDT", "1h", "HS", "2026-12-10 00:00", "2026-12-12 00:00")
            self.assertTrue(store.was_sent("BTCUSDT", "1h", "HS", "2026-12-10 00:00"))

    def test_chart_renderer_and_telegram_payload(self):
        # Synthetic Head & Shoulders ending near the latest candle
        base = np.concatenate(
            [
                np.linspace(84000, 88000, 25),
                np.linspace(88000, 91000, 10),  # Left shoulder
                np.linspace(91000, 87500, 8),   # Left neckline
                np.linspace(87500, 94500, 10),  # Head
                np.linspace(94500, 87800, 10),  # Right neckline
                np.linspace(87800, 91200, 9),   # Right shoulder
                np.linspace(91200, 86400, 8),   # Breakdown to latest candle
            ]
        )
        df = _make_synthetic_ohlcv(base)
        detector = PatternDetector("BTCUSDT", "1h")
        mm = detector.get_max_min(df, smoothing=2, window_range=2)

        with tempfile.TemporaryDirectory() as tmpdir:
            out_png = os.path.join(tmpdir, "btc_hs_test.png")
            render_pattern_chart(
                prices=df,
                max_min=mm,
                symbol="BTCUSDT",
                interval="1h",
                pattern_name="HS",
                start_idx=30,
                end_idx=len(df) - 3,
                output_path=out_png,
            )
            self.assertTrue(os.path.exists(out_png))
            self.assertGreater(os.path.getsize(out_png), 20_000)

            caption = build_alert_caption(
                symbol="BTCUSDT",
                interval="1h",
                pattern_name="HS",
                last_price=float(df["c"].iloc[-1]),
                start_time="2026-12-02 06:00",
                end_time="2026-12-04 03:00",
                last_candle_time="2026-12-04 05:00",
                bars_since_end=2,
            )
            self.assertIn("BTCUSDT", caption)
            self.assertIn("Omuz Baş Omuz", caption)

            notifier = TelegramNotifier("fake-token", "-1001234567890", message_thread_id="42")
            mock_resp = MagicMock()
            mock_resp.json.return_value = {"ok": True, "result": {"message_id": 1}}
            mock_resp.raise_for_status.return_value = None

            with patch("telegram_notifier.requests.post", return_value=mock_resp) as m_post:
                resp = notifier.send_pattern_photo(out_png, caption)
                self.assertTrue(resp["ok"])
                m_post.assert_called_once()
                self.assertEqual(m_post.call_args.kwargs['data']['message_thread_id'], 42)


if __name__ == "__main__":
    unittest.main(verbosity=2)
