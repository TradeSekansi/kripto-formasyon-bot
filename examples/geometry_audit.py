"""Audit the fitted formation/confirmation windows, not projected breakout bars.
Run from repo root: PYTHONPATH=. python examples/geometry_audit.py --tradingview-dir <folder> --cutoff 2026-12-18 --output output/geometry.json
Optional --archive-dir contains standard engine CSV files. No data is fetched.
"""
import argparse,csv,json
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from formasyon.model import Bars,Config
from formasyon.engine import scan
from formasyon.io import read_csv
SHAPES={"ASC_TRI","DESC_TRI","SYM_TRI","FALL_WEDGE","RISE_WEDGE","ASC_CHANNEL","DESC_CHANNEL","FLAT_CHANNEL","BULL_FLAG","BEAR_FLAG"}
def tv(path,cutoff):
    with path.open(encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    if not rows or "Volume" not in rows[0]:return None
    rows=[r for r in rows if int(r["time"])*1000<cutoff]
    if not rows:return None
    t=np.array([int(r["time"])*1000 for r in rows],dtype=np.int64)
    v=[np.array([float(r[k]) for r in rows]) for k in ("open","high","low","close","Volume")]
    return Bars(t,t+86400000-1,*v,v[3]*v[4]).validate("1d")
def audit(b,cfg):
    es=scan(b,cfg);unique={}
    for e in es:
        if e.pattern.kind in SHAPES:unique.setdefault(e.pattern.key(b),e)
    rows=[]
    for key,e in unique.items():
        p=e.pattern;start=p.anchors[1] if p.kind.endswith("FLAG") else p.start
        x=np.arange(start,p.end+1);tail=np.arange(p.end+1,p.born+1)
        def penetration(x):
            if not len(x):return (0.,0.)
            u,l=p.upper.at(x),p.lower.at(x)
            wick=max(0.,float(np.max(np.maximum(b.h[x]-u,l-b.l[x]))/p.atr))
            body=max(0.,float(np.max(np.maximum(np.maximum(b.o[x],b.c[x])-u,l-np.minimum(b.o[x],b.c[x])))/p.atr))
            return wick,body
        w,bd=penetration(x);tw,tb=penetration(tail)
        rows.append({"kind":p.kind,"key":key,"start":start,"end":p.end,"born":p.born,"event":e.i,"stage":e.stage,
                    "wickmax":w,"bodymax":bd,"tailwickmax":tw,"tailbodymax":tb,"contacts":len(p.upper.touches)+len(p.lower.touches)})
    return {"bars":len(b),"events":len(es),"breaks":sum(e.stage=="BREAK" for e in es),"types":dict(Counter(e.pattern.kind for e in es)),"rows":rows}
def main():
    p=argparse.ArgumentParser();p.add_argument("--tradingview-dir");p.add_argument("--archive-dir");p.add_argument("--cutoff")
    p.add_argument("--wick-tolerance",type=float,default=0);p.add_argument("--output",default="output/geometry.json");a=p.parse_args()
    data={}
    if a.tradingview_dir:
        if not a.cutoff:p.error("TradingView exports require explicit --cutoff as UTC date of first excluded candle")
        cut=int(datetime.fromisoformat(a.cutoff).replace(tzinfo=timezone.utc).timestamp()*1000)
        for path in sorted(Path(a.tradingview_dir).glob("BINANCE_*.csv")):
            b=tv(path,cut)
            if b is None:continue
            key=path.name.split(",")[0];old=data.get(key)
            if old is None or len(b)>len(old):data[key]=b
    if a.archive_dir:
        for path in sorted(Path(a.archive_dir).glob("*.csv")):data["hist_"+path.stem]=read_csv(path,"1d")
    if not data:p.error("no valid CSV files")
    cfg=Config(side="both",penetration_atr=a.wick_tolerance)
    result={s:audit(b,cfg) for s,b in data.items()}
    rows=[r for v in result.values() for r in v["rows"]]
    print({"datasets":len(data),"bars":sum(len(b) for b in data.values()),"patterns":len(rows),
           "formation_body_cross":sum(r["bodymax"]>1e-8 for r in rows),"formation_wick_cross":sum(r["wickmax"]>1e-8 for r in rows),
           "confirmation_body_cross":sum(r["tailbodymax"]>1e-8 for r in rows),"confirmation_wick_cross":sum(r["tailwickmax"]>1e-8 for r in rows)})
    path=Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=="__main__":main()
