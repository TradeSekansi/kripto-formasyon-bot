import unittest, tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import numpy as np
from fixtures import *
from formasyon.engine import *
from formasyon.model import *
from formasyon.binance import parse_klines,DataError,Binance,RateLimited
from formasyon.io import State,event_dict
from formasyon.telegram import Telegram,TelegramError,caption
from formasyon.chart import draw
from formasyon.backtest import simulate

class TestPatterns(unittest.TestCase):
    def test_all_fifteen(self):
        for kind,b,d in examples():
            with self.subTest(kind=kind):
                ev=[e for e in scan(b,Config(side="both")) if e.pattern.kind==kind and e.stage=="BREAK" and e.direction==d]
                self.assertTrue(ev,[(e.pattern.kind,e.stage,e.i) for e in scan(b,Config(side="both"))])
                for e in ev:
                    self.assertLess(e.pattern.born,e.i)
                    self.assertGreater(e.direction*(e.price-e.level),0)
    def test_double_bottom_level(self):
        b=series(DB_POINTS,boost=[60]); e=next(e for e in scan(b) if e.pattern.kind=="DB" and e.stage=="BREAK")
        self.assertAlmostEqual(e.level,b.h[43]); self.assertEqual(e.i,60)
        self.assertNotAlmostEqual(e.level,(b.l[35]+b.l[52])/2)
    def test_double_top_level(self):
        b=series(DT_POINTS,boost=[60]); e=next(e for e in scan(b,Config(side="both")) if e.pattern.kind=="DT" and e.stage=="BREAK")
        self.assertAlmostEqual(e.level,b.l[43]); self.assertEqual(e.i,60)
    def test_cup_rim_actual_length(self):
        b=series(CUP_POINTS,boost=[100],wick=.15)
        e=next(e for e in scan(b) if e.pattern.kind=="CUP" and e.stage=="BREAK")
        self.assertEqual(e.pattern.anchors,(25,50,85,91))
        self.assertAlmostEqual(e.level,max(b.h[25],b.h[85]))
    def test_pivot_confirmation(self):
        b=series(DB_POINTS)
        ps=list(confirmed_pivots(b,Config()))
        for p in ps:
            self.assertEqual(p.confirmed,p.i+3)
            self.assertNotIn(p,list(confirmed_pivots(b.prefix(p.confirmed),Config())))
            self.assertIn(p,list(confirmed_pivots(b.prefix(p.confirmed+1),Config())))
    def test_prefix_invariance_all(self):
        for kind,b,_ in examples():
            full=scan(b,Config(side="both"))
            sig=lambda e:(e.key(b),e.i,round(e.level,9),round(e.atr,9))
            for n in range(35,len(b)+1):
                with self.subTest(kind=kind,n=n):
                    self.assertEqual([sig(e) for e in full if e.i<n],[sig(e) for e in scan(b.prefix(n),Config(side="both"))])
    def test_retest_and_delay(self):
        b=series(DB_POINTS,boost=[60]); es=scan(b)
        br=next(e for e in es if e.pattern.kind=="DB" and e.stage=="BREAK")
        re=next(e for e in es if e.pattern.kind=="DB" and e.stage=="RETEST")
        self.assertGreater(re.i,br.i); self.assertEqual(re.level,br.level); self.assertEqual(re.breakout_i,br.i); self.assertEqual(re.breakout_stage,"BREAK")
    def test_failure_precedes_retest(self):
        pts=DB_POINTS[:8]+[(61,104),(62,107),(72,109)]
        # Use a clean DB breakout at 60, then deep invalidation.
        pts=[p for p in DB_POINTS if p[0]<=60]+[(61,103),(62,107),(72,109)]
        b=series(pts,boost=[60])
        e=[x for x in scan(b) if x.pattern.kind=="DB"]
        self.assertTrue(any(x.stage=="FAILED" for x in e),e)
        self.assertFalse(any(x.stage=="RETEST" for x in e))
    def test_no_long_on_down(self):
        b=series(DT_POINTS,boost=[60])
        self.assertFalse(any(x.direction==-1 for x in scan(b,Config(side="long"))))
    def test_flat_no_patterns(self):
        b=series([(0,100),(120,100)])
        self.assertEqual(scan(b),[])
    def test_weak_volume(self):
        b=series(DB_POINTS); e=next(e for e in scan(b) if e.pattern.kind=="DB" and e.i==60)
        self.assertEqual(e.stage,"WEAK")
    def test_no_duplicate_same_pattern_event(self):
        for _,b,_ in examples():
            ev=scan(b,Config(side="both"))
            br=[(e.pattern.kind,e.direction,e.i) for e in ev if e.stage in ("BREAK","WEAK","EXTENDED")]
            self.assertEqual(len(br),len(set(br)))
    def test_envelope_wick_rejection(self):
        b=envelope(0,.12,1); cfg=Config()
        p=list(confirmed_pivots(b,cfg))
        w=[x for x in p if 30<=x.i<=75]; a=2.0
        self.assertIsNotNone(fitted_line(b,w,30,75,a,cfg,True))
        high=b.h.copy(); high[45]+=10
        self.assertIsNone(fitted_line(replace(b,h=high),w,30,75,a,cfg,True))
    def test_geometry_non_intersection(self):
        for kind,b,_ in examples():
            for e in scan(b,Config(side="both")):
                p=e.pattern
                if p.kind in SHAPES:
                    xx=np.arange(p.start,p.end+1)
                    self.assertTrue(np.all(p.upper.at(xx)-b.h[xx]>=-Config().penetration_atr*p.atr-1e-8))
                    self.assertTrue(np.all(b.l[xx]-p.lower.at(xx)>=-Config().penetration_atr*p.atr-1e-8))

class TestDataDelivery(unittest.TestCase):
    def _rows(self,n=5):
        step=INTERVAL_MS["1d"]; base=0
        return [[base+i*step,"100","102","98","101","10",base+(i+1)*step-1,"1010",1,"0","0","0"] for i in range(n)]
    def test_open_bar_removed(self):
        b=parse_klines(self._rows(), "1d", 4*INTERVAL_MS["1d"]+123)
        self.assertEqual(len(b),4)
    def test_close_boundary(self):
        one=INTERVAL_MS["1d"]
        b=parse_klines(self._rows(),"1d",4*one-1)
        self.assertEqual(len(b),3)
        b=parse_klines(self._rows(),"1d",4*one)
        self.assertEqual(len(b),4)
    def test_gap_rejected(self):
        rows=self._rows(); del rows[2]
        with self.assertRaises(ValueError): parse_klines(rows,"1d",5*INTERVAL_MS["1d"])
    def test_bad_ohlc_rejected(self):
        rows=self._rows(); rows[0][2]="99"
        with self.assertRaises(ValueError): parse_klines(rows,"1d",5*INTERVAL_MS["1d"])
    def test_stale_rejected(self):
        with self.assertRaises(DataError): parse_klines(self._rows(),"1d",10*INTERVAL_MS["1d"])
    def test_universe_liquidity(self):
        api=Binance()
        info={"symbols":[{"symbol":s,"baseAsset":base,"quoteAsset":"USDT","status":status,"isSpotTradingAllowed":spot}
                          for s,base,status,spot in [("BTCUSDT","BTC","TRADING",True),("ABCUSDT","ABC","TRADING",True),
                              ("USDCUSDT","USDC","TRADING",True),("XYZUSDT","XYZ","BREAK",True),("DEFUSDT","DEF","TRADING",False)]]}
        with patch.object(api,"get",side_effect=[info,[{"symbol":"BTCUSDT","quoteVolume":"2000000"},{"symbol":"ABCUSDT","quoteVolume":"1"}]]):
            symbols,meta=api.universe(1000000)
        self.assertEqual(symbols,["BTCUSDT"]); self.assertEqual(meta["liquidity_excluded"],1)
    def test_state_repeat_and_cursor(self):
        b=series(DB_POINTS,boost=[60]); e=next(e for e in scan(b) if e.stage=="BREAK")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"x.sqlite"; s=State(path)
            self.assertFalse(s.contains("BTCUSDT","1d",e,b)); s.mark("BTCUSDT","1d",e,b)
            s.advance("BTCUSDT","1d",123);s.advance("BTCUSDT","1d",100); s.close()
            s=State(path);self.assertTrue(s.contains("BTCUSDT","1d",e,b));self.assertEqual(s.cursor("BTCUSDT","1d"),123);s.close()
    def test_missing_secret(self):
        with patch.dict("os.environ",{},clear=True):
            with self.assertRaises(TelegramError): Telegram.from_env()
    def test_chart_and_message_mock(self):
        b=series(DB_POINTS,boost=[60]);e=next(e for e in scan(b) if e.stage=="BREAK")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.png";draw(path,"TESTUSDT","1d",e,b)
            self.assertGreater(path.stat().st_size,10000);self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))
            msg=caption("TESTUSDT","1d",e,b)
            self.assertIn("Çift Dip",msg); self.assertIn("106.22",msg)
            tg=Telegram("123:fake_test_token","-123","42")
            with patch.object(tg,"_request",return_value={"message_id":1}) as m:
                tg.photo(path,msg)
                args=m.call_args.args
                self.assertIn(b'42',args[1]);self.assertIn(b'chart.png',args[1])
    def test_next_open_stop_first_and_gap(self):
        b=series(DB_POINTS,boost=[60]);e=next(e for e in scan(b) if e.stage=="BREAK")
        op=b.o.copy(); hi=b.h.copy();lo=b.l.copy()
        op[61]=110;hi[61]=130;lo[61]=90
        test=replace(b,o=op,h=hi,l=lo)
        trades=simulate(test,[e],0,len(test));self.assertEqual(trades[0]["entry_price"],110)
        self.assertEqual(trades[0]["reason"],"stop")
        lo[61]=109.99;hi[61]=110.01;op[62]=80
        trades=simulate(replace(b,o=op,h=hi,l=lo),[e],0,len(b))
        self.assertEqual(trades[0]["reason"],"gap_stop");self.assertEqual(trades[0]["exit_price"],80)
        self.assertAlmostEqual(trades[0]["net_return"],80*.999/(110*1.001)-1)
if __name__=="__main__": unittest.main()
