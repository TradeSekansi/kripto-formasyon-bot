import unittest
from dataclasses import replace
from unittest.mock import patch
import numpy as np
from fixtures import series, examples, SHAPES, DB_POINTS
from formasyon.model import Config,Line
from formasyon.engine import _line_clear,_joint_envelope,scan

class TestGeometryV21(unittest.TestCase):
    def test_wick_tolerance_never_permits_body_cross(self):
        b=series([(0,100),(20,100)],wick=.08)
        line=Line(0,100,0,(0,20))
        cfg=Config(penetration_atr=.12)
        self.assertTrue(_line_clear(b,line,0,20,1,cfg,True))
        self.assertFalse(_line_clear(b,line,0,20,1,Config(),True))
        o=b.o.copy();o[10]=100.04
        # Wick remains less than 0.12 ATR above the line. The body still rejects.
        self.assertFalse(_line_clear(replace(b,o=o),line,0,20,1,cfg,True))
        o=b.o.copy();o[10]=99.96
        self.assertFalse(_line_clear(replace(b,o=o),line,0,20,1,cfg,False))

    def test_joint_search_can_take_second_best_line(self):
        b=series([(0,102),(40,102)])
        bad=Line(0,95,0,(0,20,40))
        good=Line(0,110,0,(0,20,40))
        lower=Line(10,98,.12,(10,30))
        with patch('formasyon.engine._line_options',side_effect=[
                [(bad,10,1,0,0,0),(good,8,1,0,0,0)],
                [(lower,7,.5,0,0,0)]]):
            got=_joint_envelope(b,[],0,40,40,1,Config())
        self.assertIsNotNone(got)
        self.assertEqual(got[0],good)
        self.assertEqual(got[2][0],"ASC_TRI")

    def test_new_lower_low_invalidates_old_double_bottom(self):
        b=series(DB_POINTS,boost=[60])
        low=b.l.copy();low[58]=b.l[35]-.2
        es=scan(replace(b,l=low),Config(side="both"))
        self.assertFalse(any(e.pattern.kind=="DB" and e.pattern.anchors==(35,43,52)
            and e.stage in ("BREAK","WEAK","EXTENDED") for e in es))

    def test_all_envelope_bodies_clear_through_confirmation(self):
        kinds=set(SHAPES)|{"BULL_FLAG","BEAR_FLAG"}
        for kind,b,_ in examples():
            for event in scan(b,Config(side="both")):
                p=event.pattern
                if p.kind not in kinds:continue
                start=p.anchors[1] if p.kind.endswith("FLAG") else p.start
                x=np.arange(start,p.born+1)
                self.assertTrue(np.all(p.upper.at(x)>=np.maximum(b.o[x],b.c[x])-1e-8))
                self.assertTrue(np.all(p.lower.at(x)<=np.minimum(b.o[x],b.c[x])+1e-8))

if __name__=="__main__": unittest.main()
