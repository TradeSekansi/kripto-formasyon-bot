"""Notification presentation and early-alert regression checks."""
import contextlib,io,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
import bot_scanner
from fixtures import examples
from formasyon.model import NAMES,Config
from formasyon.engine import scan
from formasyon.schematic import draw_schematic
from formasyon.chart import draw
from formasyon.telegram import caption

class TestNotificationV221(unittest.TestCase):
    def test_default_near_break_retest(self):
        with patch.dict(os.environ,{},clear=True),patch("sys.argv",["bot_scanner.py"]):
            self.assertEqual(bot_scanner.cli().alerts,"NEAR,BREAK,RETEST")
            self.assertEqual(bot_scanner.cli().side,"long")
        with patch.dict(os.environ,{"ALERT_STAGES":"BREAK"},clear=True),patch("sys.argv",["bot_scanner.py"]):
            self.assertEqual(bot_scanner.cli().alerts,"BREAK")
        workflow=(Path(__file__).resolve().parents[1]/".github/workflows/pattern-scanner.yml").read_text()
        self.assertIn("'NEAR,BREAK,RETEST'",workflow)

    def test_all_fifteen_schematics(self):
        for kind in NAMES:
            with self.subTest(kind=kind):
                fig,ax=plt.subplots()
                try:
                    draw_schematic(ax,kind)
                    self.assertGreaterEqual(len(ax.lines),2)
                    self.assertTrue(any(NAMES[kind] in t.get_text() for t in ax.texts))
                    self.assertTrue(any("tahmini değildir" in t.get_text() for t in ax.texts))
                    fig.canvas.draw()
                finally:plt.close(fig)

    def test_combined_real_and_schematic_image(self):
        kind,b,d=next(x for x in examples() if x[0]=="ASC_TRI")
        e=next(e for e in scan(b,Config()) if e.stage=="BREAK" and e.pattern.kind==kind)
        with tempfile.TemporaryDirectory() as tmp,patch("formasyon.chart.draw_schematic",wraps=draw_schematic) as schematic:
            p=Path(tmp)/"chart.png";draw(p,"TESTUSDT","1d",e,b)
            schematic.assert_called_once()
            self.assertEqual(schematic.call_args.args[1],kind)
            with Image.open(p) as im:
                w,h=im.size;im.verify()
            self.assertGreater(h,w);self.assertLess(p.stat().st_size,10_000_000)
            self.assertIn(NAMES[kind],caption("TESTUSDT","1d",e,b))

    def test_near_default_reaches_telegram_once_with_combined_photo(self):
        kind,b,d=next(x for x in examples() if x[0]=="ASC_TRI")
        e=next(e for e in scan(b,Config()) if e.stage=="NEAR" and e.pattern.kind==kind)
        b=b.prefix(e.i+1)
        fake=MagicMock();fake.server_time.return_value=int(b.close_t[-1])+1
        fake.universe.return_value=(["TESTUSDT"],{});fake.bars.return_value=b
        tg=MagicMock()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);argv=["bot_scanner.py","--state",str(p/"db.sqlite"),"--output",str(p/"out")]
            with patch.dict(os.environ,{},clear=True),patch("sys.argv",argv),patch("bot_scanner.Binance",return_value=fake),patch("bot_scanner.Telegram.from_env",return_value=tg),patch("bot_scanner.time.sleep"),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(bot_scanner.main(),0)
                self.assertEqual(bot_scanner.main(),0)
            tg.photo.assert_called_once()
            path,msg=tg.photo.call_args.args
            self.assertIn("Kırılıma Yakın",msg)
            with Image.open(path) as im:
                self.assertGreater(im.height,im.width)
                im.verify()
