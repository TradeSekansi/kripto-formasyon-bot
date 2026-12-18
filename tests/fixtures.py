import numpy as np
from formasyon.model import Bars

def series(points,n=None,boost=(),interval="1d",wick=.22):
    from formasyon.model import INTERVAL_MS
    n=n or points[-1][0]+1
    c=np.interp(np.arange(n),[x[0] for x in points],[x[1] for x in points])
    # open halfway from previous close to current; no unrealistic independent OHLC.
    o=(np.r_[c[0],c[:-1]]+c)/2
    h=np.maximum(o,c)+wick; l=np.minimum(o,c)-wick
    v=np.ones(n)*1000; v[list(boost)]=2400
    t=np.arange(n,dtype=np.int64)*INTERVAL_MS[interval]+1_700_006_400_000
    return Bars(t,t+INTERVAL_MS[interval]-1,o,h,l,c,v,v*c)

DB_POINTS=[(0,114),(16,116),(25,110),(35,100),(43,106),(52,100.25),
           (55,102),(59,105),(60,107),(61,106.1),(62,107),(66,110),(72,111)]
DT_POINTS=[(0,90),(16,88),(25,94),(35,104),(43,98),(52,103.75),
           (55,102),(59,99),(60,97),(61,97.9),(62,97),(66,94),(72,93)]
HS_POINTS=[(0,90),(20,93),(30,104),(38,99),(46,110),(54,99),(62,104),
           (65,103),(70,100),(71,98),(72,99),(78,96)]
IHS_POINTS=[(0,115),(20,112),(30,101),(38,106),(46,95),(54,106),(62,101),
           (65,102),(70,105),(71,107),(72,106),(78,109)]
CUP_POINTS=[(0,88),(15,93),(25,110),(35,102),(45,95),(50,94),(55,94.5),(65,97),(75,102),
            (85,110),(91,106),(96,107),(99,109),(100,111),(105,113)]
FLAG_POINTS=[(0,95),(10,99),(20,90),(28,111),(34,104.25),(40,109.5),(46,102.75),
             (52,108),(58,101.25),(61,104),(64,105.7),(65,107.8),(70,112)]
SHAPES={'ASC_TRI':(0,.12,1),'DESC_TRI':(-.12,0,-1),'SYM_TRI':(-.10,.10,1),
'FALL_WEDGE':(-.20,-.07,1),'RISE_WEDGE':(.07,.20,-1),
'ASC_CHANNEL':(.12,.12,1),'DESC_CHANNEL':(-.12,-.12,1),'FLAT_CHANNEL':(0,0,1)}
def envelope(us,ls,d):
    s=30; end=75
    u=lambda i:110+us*(i-s);l=lambda i:97+ls*(i-s)
    pts=[(0,101),(20,103),(25,100)]
    for j,i in enumerate(range(s,end+1,9)): pts.append((i,u(i) if j%2==0 else l(i)))
    lev=(u if d==1 else l)(82)
    pts.extend([(78,(u(78)+l(78))/2),(81,lev-d*.6),(82,lev+d*1.0),(87,lev+d*3)])
    return series(pts,boost=[82],wick=.15)
def examples():
    for kind,pts,boost,d in [("DB",DB_POINTS,[60],1),("DT",DT_POINTS,[60],-1),
                             ("HS",HS_POINTS,[71],-1),("IHS",IHS_POINTS,[71],1),
                             ("CUP",CUP_POINTS,[100],1),("BULL_FLAG",FLAG_POINTS,[65],1),
                             ("BEAR_FLAG",[(i,205-v) for i,v in FLAG_POINTS],[65],-1)]:
        yield kind,series(pts,boost=boost,wick=.15 if kind in ("CUP","BULL_FLAG","BEAR_FLAG") else .22),d
    for kind,(us,ls,d) in SHAPES.items(): yield kind,envelope(us,ls,d),d
