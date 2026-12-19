import unittest
from dataclasses import replace
import numpy as np
from fixtures import series, CUP_POINTS, examples
from formasyon.model import Config, Line, Pattern, Event
from formasyon.engine import classify_envelope, scan, _merge_events, _same_event_level, _rounded_cup
from formasyon.io import event_dict
from formasyon.card import structure

SHAPES = {
    "ASC_TRI": (0,.35), "DESC_TRI":(-.35,0), "SYM_TRI":(-.22,.22),
    "FALL_WEDGE":(-.55,-.22), "RISE_WEDGE":(.22,.55),
    "ASC_CHANNEL":(.35,.35), "DESC_CHANNEL":(-.35,-.35), "FLAT_CHANNEL":(0,0),
}
def geometry(du,dl,width=4,scale=1,span=40):
    return (Line(0,scale*(100+width),scale*du*width/span,(0,span)),
            Line(0,100*scale,scale*dl*width/span,(0,span)))

def classify(du,dl,width=4,scale=1,span=40):
    up,lo=geometry(du,dl,width,scale,span)
    result=classify_envelope(up,lo,0,span,scale)
    return result[0] if result else None

V_POINTS=[(0,88),(15,93),(25,110),(55,94),(85,110),(91,106),
          (96,107),(99,109),(100,111),(105,113)]
DECLINE=[(0,135),(15,101),(25,110)]
class ClassificationV22(unittest.TestCase):
    def test_168_original_shape_grid(self):
        for kind,(du,dl) in SHAPES.items():
            for width in (2,3,4,6,8,10,15):
                for factor in (.8,1,1.2):
                    with self.subTest(kind=kind,width=width,factor=factor):
                        # The narrowest ideal symmetric triangle is intentionally
                        # rejected by the independent minimum-width constraint, if applicable.
                        expected=kind if (1+(du-dl)*factor)*width>=.65-1e-10 else None
                        self.assertEqual(classify(du*factor,dl*factor,width),expected)

    def test_shape_invariant_to_price_scale_and_span(self):
        for kind,(u,l) in SHAPES.items():
            for scale in (.00001,.01,1,100,10000):
                for span in (12,40,180):
                    self.assertEqual(classify(u,l,scale=scale,span=span),kind)

    def test_overlapping_old_thresholds(self):
        for w in (2,4,6,8,10,15,20,30):
            self.assertEqual(classify(-1.5,-1.28,w),"FALL_WEDGE")
            self.assertEqual(classify(1.28,1.5,w),"RISE_WEDGE")
            # Both direction and shape remain the same when their width/ATR changes.
            self.assertEqual(classify(-.22,-.22,w),"DESC_CHANNEL")
            self.assertEqual(classify(.22,.22,w),"ASC_CHANNEL")

    def test_no_forced_label(self):
        for u,l in [(-.30,-.13),(.13,.30),(-.085,.085),(.4,.05),(-.10,-.4),(.11,.03)]:
            self.assertIsNone(classify(u,l))
        self.assertIsNone(classify(-.9,.9))
        self.assertIsNone(classify(0,.35,.5))

    def test_three_disputed_cup_negatives(self):
        for pts in (V_POINTS,DECLINE+CUP_POINTS[3:],DECLINE+V_POINTS[3:]):
            b=series(pts,boost=[100],wick=.15)
            self.assertFalse(any(e.pattern.kind=="CUP" for e in scan(b,Config(side="both"))))

    def test_roundness_rejects_sharp_v_even_if_broad(self):
        for bottom in (42,50,55,65,68):
            b=series([(0,88),(15,93),(25,110),(bottom,94),(85,110),(91,106),(100,111)],wick=.15)
            self.assertFalse(_rounded_cup(b,25,85,1,16))

    def test_rounded_asymmetric_shape(self):
        for bottom in (45,50,55,62,65):
            b=series([(0,88),(25,110),(85,110),(100,111)],wick=.15)
            c=b.c.copy()
            for i in range(25,86):
                c[i]=94+16*(abs(i-bottom)/(bottom-25 if i<bottom else 85-bottom))**2
            self.assertTrue(_rounded_cup(replace(b,c=c),25,85,1,16))

    def test_positive_patterns_one_primary_per_breakout(self):
        for kind,b,d in examples():
            i=int(np.argmax(b.v))
            ev=[e for e in scan(b,Config(side="both")) if e.i==i and e.direction==d
                and e.stage in ("BREAK","WEAK","EXTENDED")]
            self.assertEqual([e.pattern.kind for e in ev],[kind])
            # Check every retained alternative for exact birth causality.
            for e in ev:
                for p in e.alternatives:
                    self.assertLess(p.born,e.i)

    def test_merge_keeps_alternatives_and_separate_levels(self):
        u,l=geometry(-.22,-.22)
        a=Pattern("DESC_CHANNEL",0,40,43,(1,-1),u,l,1,(0,40),8)
        b=replace(a,kind="BEAR_FLAG",quality=7)
        c=replace(a,kind="ASC_TRI",quality=6)
        def event(p,level,d=1,i=45):
            return Event(p,i,d,"BREAK",level,105,1,2,1,i)
        x,y,z=event(a,104),event(b,104.1),event(c,105)
        groups=_merge_events([z,y,x])
        self.assertEqual(len(groups),2)
        self.assertEqual(groups[0].alternatives,(b,))
        self.assertEqual(groups[1].alternatives,())
        self.assertFalse(_same_event_level(x,event(b,104,-1)))
        self.assertFalse(_same_event_level(x,event(b,104,1,46)))

    def test_real_event_metadata_and_contact_grade(self):
        for kind,b,d in examples():
            for e in scan(b,Config(side="both")):
                row=event_dict("TESTUSDT","1d",e,b)
                self.assertEqual(len(row["alternative_patterns"]),len(e.alternatives))
                if e.pattern.contact_grade:
                    n=len(e.pattern.upper.touches)+len(e.pattern.lower.touches)
                    self.assertEqual(row["contact_grade"],"BASIC" if n<5 else "MULTI")
                    self.assertIn("4 temas" if n==4 else "5+ temas",structure(e.pattern))

    def test_alternatives_prefix_invariance(self):
        for kind,b,d in examples():
            full=scan(b,Config(side="both"))
            for t in sorted({e.i for e in full}):
                self.assertEqual([e for e in full if e.i<=t],scan(b.prefix(t+1),Config(side="both")))
