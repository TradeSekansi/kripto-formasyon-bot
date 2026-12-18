"""Evaluate neighboring geometry thresholds; no return optimization."""
import argparse,json
from itertools import product
from pathlib import Path
from datetime import datetime,timezone
from collections import Counter
from geometry_audit import tv
from formasyon import engine
from formasyon.model import Config

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--data",required=True);ap.add_argument("--cutoff",required=True);ap.add_argument("--output",required=True)
    a=ap.parse_args();cut=int(datetime.fromisoformat(a.cutoff).replace(tzinfo=timezone.utc).timestamp()*1000)
    data={}
    for path in sorted(Path(a.data).glob("BINANCE_*.csv")):
        b=tv(path,cut)
        if b is None:continue
        s=path.name.split(",")[0]
        if s not in data or len(b)>len(data[s]):data[s]=b
    if not data:ap.error("no volume CSV")
    cfg=Config(side="both")
    def events():
        es=[(s,e) for s,b in data.items() for e in engine.scan(b,cfg) if e.stage in ("BREAK","WEAK","EXTENDED")]
        return {(s,e.i,e.direction) for s,e in es}, {(s,e.i,e.direction,e.pattern.kind) for s,e in es},len(es)
    baseline,labels,count=events();allrows=[]
    try:
        for h,p,c in product((.08,.10,.12),(.12,.15,.18),(.18,.20,.22)):
            if p>=c:continue
            engine.HORIZONTAL_WIDTH=h;engine.PARALLEL_WIDTH=p;engine.CONTRACTION_WIDTH=c
            dates,kinds,n=events()
            allrows.append(dict(horizontal=h,parallel=p,contraction=c,breakouts=n,
                 date_direction_count=len(dates),retained_date_direction=len(baseline&dates),
                 retained_date_direction_label=len(labels&kinds),new_date_direction=len(dates-baseline)))
    finally:
        engine.HORIZONTAL_WIDTH=.10;engine.PARALLEL_WIDTH=.15;engine.CONTRACTION_WIDTH=.20
    obj=dict(base_breakouts=count,base_dates=len(baseline),base_labels=len(labels),variants=allrows)
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(obj,indent=2))
    print('variants',len(allrows),'base',count,len(baseline),len(labels))
    for k in ["breakouts","retained_date_direction","retained_date_direction_label","new_date_direction"]:
        print(k,min(x[k] for x in allrows),max(x[k] for x in allrows),Counter(x[k] for x in allrows))
if __name__=="__main__":main()
