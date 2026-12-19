import unittest
from pathlib import Path
from unittest.mock import patch
from formasyon.binance import FuturesBinance
from bot_scanner import watchlist

def contract(symbol,status="TRADING",kind="PERPETUAL",quote="USDT",margin="USDT"):
    return dict(symbol=symbol,status=status,contractType=kind,quoteAsset=quote,marginAsset=margin)

class FuturesWatchlist(unittest.TestCase):
    def test_exact_user_watchlist(self):
        p=Path(__file__).resolve().parents[1]/"binance_futures_usdt.txt"
        symbols=watchlist(p.read_text(encoding="utf8"))
        self.assertEqual(len(symbols),772)
        for sym in ("BTCUSDT","1000PEPEUSDT","哈基米USDT","币安人生USDT"):
            self.assertIn(sym,symbols)
        self.assertEqual(len(set(symbols)),772)
    def test_tradingview_prefix_and_duplicates(self):
        self.assertEqual(watchlist("BINANCE:1000PEPEUSDT.P,BINANCE:币安人生USDT.P,1000PEPEUSDT"),["1000PEPEUSDT","币安人生USDT"])
        for bad in ("../BTCUSDT","BINANCE:BTCUSD.P","BTC/USDT"):
            with self.assertRaises(ValueError):watchlist(bad)
    def test_all_active_including_low_volume_and_unicode(self):
        api=FuturesBinance(spacing=0); symbols=["BTCUSDT","币安人生USDT","LOWUSDT","MISSINGUSDT","OLDUSDT","QUARTERUSDT"]
        data=dict(symbols=[contract("BTCUSDT"),contract("币安人生USDT"),contract("LOWUSDT"),
             contract("OLDUSDT",status="CLOSE"),contract("QUARTERUSDT",kind="CURRENT_QUARTER"),
             contract("EXTRAUSDT")])
        with patch.object(api,"get",return_value=data) as get:
            selected,meta=api.universe(1000000,symbols)
        self.assertEqual(set(selected),{"BTCUSDT","币安人生USDT","LOWUSDT"})
        get.assert_called_once_with("/fapi/v1/exchangeInfo")
        self.assertEqual(meta["liquidity_excluded"],0)
        self.assertEqual(meta["not_listed"],["MISSINGUSDT"])
        self.assertEqual(set(meta["inactive_or_wrong_contract"]),{"OLDUSDT","QUARTERUSDT"})
    def test_all_772_when_active(self):
        symbols=watchlist((Path(__file__).resolve().parents[1]/"binance_futures_usdt.txt").read_text())
        api=FuturesBinance()
        with patch.object(api,"get",return_value={"symbols":[contract(s) for s in symbols]}):
            selected,meta=api.universe(0,symbols)
        self.assertEqual(set(selected),set(symbols))
        self.assertEqual(meta["watchlist"],772)
        self.assertFalse(meta["rejected"])
    def test_only_futures_candle_endpoint(self):
        api=FuturesBinance()
        with patch.object(api,"get",return_value={"serverTime":12345}) as get:
            self.assertEqual(api.server_time(),12345)
            get.assert_called_once_with("/fapi/v1/time")
        with patch.object(api,"get",return_value=[]) as get,patch("formasyon.binance.parse_klines") as parse:
            api.bars("BTCUSDT","1d",360,12345)
            get.assert_called_once_with("/fapi/v1/klines",{"symbol":"BTCUSDT","interval":"1d","limit":360,"endTime":12344})
            parse.assert_called_once_with([],"1d",12345)
