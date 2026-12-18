import contextlib, io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
from urllib.error import HTTPError
from fixtures import series, DB_POINTS
import bot_scanner
from formasyon.binance import Binance,RateLimited
from formasyon.telegram import Telegram,TelegramError
from formasyon.io import State
class TestPipeline(unittest.TestCase):
    def test_mock_scan_and_replay(self):
        b=series([p for p in DB_POINTS if p[0]<=60],boost=[60])
        fake=MagicMock();fake.server_time.return_value=int(b.close_t[-1])+1
        fake.universe.return_value=(["TESTUSDT"],{"eligible":1})
        fake.bars.return_value=b
        tg=MagicMock()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);args=["bot_scanner.py","--symbols","TESTUSDT","--state",str(p/"db.sqlite"),"--output",str(p/"out")]
            with patch("sys.argv",args),patch("bot_scanner.Binance",return_value=fake),patch("bot_scanner.Telegram.from_env",return_value=tg),patch("bot_scanner.time.sleep"),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot_scanner.main(),0)
                first=json.loads((p/"out/summary.json").read_text())
                self.assertEqual(first["sent"],1)
                self.assertEqual(bot_scanner.main(),0)
                second=json.loads((p/"out/summary.json").read_text())
                self.assertEqual(second["sent"],0)
                self.assertEqual(tg.photo.call_count,1)
    def test_dry_run_never_accesses_secret_or_state(self):
        b=series([p for p in DB_POINTS if p[0]<=60],boost=[60])
        fake=MagicMock();fake.server_time.return_value=int(b.close_t[-1])+1
        fake.universe.return_value=(["TESTUSDT"],{})
        fake.bars.return_value=b
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with patch("sys.argv",["bot_scanner.py","--dry-run","--state",str(p/"db.sqlite"),"--output",str(p/"out")]),patch("bot_scanner.Binance",return_value=fake),patch("bot_scanner.Telegram.from_env") as tg,contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot_scanner.main(),0)
                tg.assert_not_called()
                self.assertFalse((p/"db.sqlite").exists())
    def test_failed_delivery_recovered_first_run(self):
        b=series([p for p in DB_POINTS if p[0]<=60],boost=[60])
        fake=MagicMock();fake.server_time.return_value=int(b.close_t[-1])+1
        fake.universe.return_value=(["TESTUSDT"],{});fake.bars.return_value=b
        tg=MagicMock();tg.photo.side_effect=[TelegramError("fail"),{}]
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)
            with patch("sys.argv",["bot_scanner.py","--state",str(p/"db.sqlite"),"--output",str(p/"out")]),patch("bot_scanner.Binance",return_value=fake),patch("bot_scanner.Telegram.from_env",return_value=tg),patch("bot_scanner.time.sleep"),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot_scanner.main(),1)
                state=State(p/"db.sqlite")
                self.assertEqual(state.cursor("TESTUSDT","1d"),int(b.t[-2]));state.close()
                self.assertEqual(bot_scanner.main(),0)
                self.assertEqual(tg.photo.call_count,2)
    def test_binance_rate_limit_stops_all_requests(self):
        api=Binance(spacing=0)
        err=HTTPError("https://test",418,"rate limit",{"Retry-After":"120"},None)
        with patch("formasyon.binance.urllib.request.urlopen",side_effect=err) as net:
            with self.assertRaises(RateLimited): api.get("/api/v3/time")
            with self.assertRaises(RateLimited): api.get("/api/v3/time")
            self.assertEqual(net.call_count,1)
    def test_telegram_exception_redaction(self):
        tg=Telegram("123:fake_testing","-1")
        err=HTTPError("https://api.telegram.org/bot123:fake_testing/sendMessage",401,"bad",{},None)
        with patch("formasyon.telegram.urllib.request.urlopen",side_effect=err):
            with self.assertRaises(TelegramError) as ctx: tg.message("test")
        self.assertNotIn("fake_testing",str(ctx.exception))
    def test_api_fail_workflow_nonzero(self):
        fake=MagicMock();fake.server_time.return_value=1;fake.universe.return_value=(["TESTUSDT"],{})
        fake.bars.side_effect=ValueError("bad data")
        with tempfile.TemporaryDirectory() as d:
            with patch("sys.argv",["bot_scanner.py","--dry-run","--output",d]),patch("bot_scanner.Binance",return_value=fake),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot_scanner.main(),1)
                r=json.loads((Path(d)/"summary.json").read_text());self.assertEqual(r["failed"],1);self.assertEqual(r["success"],0)
if __name__=="__main__": unittest.main()
