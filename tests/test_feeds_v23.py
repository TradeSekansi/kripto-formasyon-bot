import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from formasyon.binance import Binance, DataError


class TestFeeds(unittest.TestCase):
    def test_watchlist(self):
        symbols = (Path(__file__).resolve().parents[1] / "binance_futures_usdt.txt").read_text(encoding="utf8").split()
        self.assertEqual(len(symbols), 772)
        self.assertEqual(len(set(symbols)), 772)
        self.assertTrue(all(s.isalnum() and s.endswith("USDT") for s in symbols))

    def test_contract_selection(self):
        api = Binance("futures")
        active = dict(symbol="币安人生USDT", status="TRADING", contractType="PERPETUAL",
                      quoteAsset="USDT", marginAsset="USDT")
        records = [active, dict(active, symbol="BUSDT", contractType="CURRENT_QUARTER"),
                   dict(active, symbol="CUSDT", status="SETTLING")]
        with patch.object(api, "get", return_value={"symbols": records}):
            result, meta = api.universe(["币安人生USDT", "BUSDT", "CUSDT", "DUSDT"])
        self.assertEqual(result, ["币安人生USDT"])
        self.assertEqual(meta["rejected"], ["BUSDT", "CUSDT", "DUSDT"])

    def test_451_halts_futures_without_spot_substitution(self):
        api = Binance("futures", spacing=0)
        error = HTTPError("test", 451, "blocked", {}, None)
        with patch("urllib.request.urlopen", side_effect=error) as request:
            for _ in range(2):
                with self.assertRaisesRegex(DataError, "451"):
                    api.server_time()
            request.assert_called_once_with("https://fapi.binance.com/fapi/v1/time", timeout=15)

    def test_last_completed_day(self):
        api = Binance()
        day = 86400000
        row = [0, 1, 2, 1, 2, 5, day-1, 8]
        with patch.object(api, "get", return_value=[row]) as get:
            self.assertEqual(len(api.bars("BTCUSDT", "1d", 1000, day+600000)), 1)
            self.assertEqual(get.call_args.args[1]["endTime"], day-1)
            with self.assertRaises(DataError):
                api.bars("BTCUSDT", "1d", 1000, day*2)

    def test_relisting_and_duplicate(self):
        day = 86400000
        rows = [[i*day, 1, 2, 1, 2, 5, (i+1)*day-1, 8] for i in (0, 4, 5)]
        api = Binance()
        with patch.object(api, "get", return_value=rows):
            bars = api.bars("TESTUSDT", "1d", 1000, day*6)
            self.assertEqual(list(bars.t), [4*day, 5*day])
            self.assertEqual(api.truncated, {"TESTUSDT/1d": 2})
            rows.insert(1, rows[0])
            with self.assertRaises(DataError):
                api.bars("TESTUSDT", "1d", 1000, day*6)

    def test_short_session_never_bridged(self):
        day = 86400000
        rows = [[i*day, 1, 2, 1, 2, 5, (i+1)*day-1, 8] for i in (0, 1, 2)]
        api = Binance()
        with patch.object(api, "get", return_value=rows):
            rows[0][6] -= 1000
            self.assertEqual(len(api.bars("TESTUSDT", "1d", 1000, day*3)), 2)
            rows[-1][6] -= 1000
            with self.assertRaises(DataError):
                api.bars("TESTUSDT", "1d", 1000, day*3)
