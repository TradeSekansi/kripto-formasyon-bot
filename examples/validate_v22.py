"""Offline comparison on supplied TradingView exports, using fixed UTC cutoff.
PYTHONPATH=. python examples/validate_v22.py --data ../upload --cutoff 2026-12-18 --output output/validation.json
Compatible with prior V2.1 engine (put that repository first on PYTHONPATH).
"""
import argparse,json
from collections import Counter,defaultdict
from pathlib import Path
from datetime import datetime,timezone
import numpy as np
from geometry_audit import tv,SHAPES
from formasyon.model import Config,Line,utc
from formasyon.engine import scan,classify_envelope

def rubric(u,l):
    r=1+u-l
    if r<=0:return None
    sign=lambda x:0 if abs(x)<=.10+1e-10 else (1 if x>0 else -1)
    a,b=sign(u),sign(l)
    if r<=.80+1e-10:
        return {(0,1):"ASC_TRI",(-1,0):"DESC_TRI",(-1,1):"SYM_TRI",
                (-1,-1):"FALL_WEDGE",(1,1):"RISE_WEDGE"}.get((a,b))
    if abs(r-1)<=.15+1e-10:
        return {(0,0):"FLAT_CHANNEL",(1,1):"ASC_CHANNEL",(-1,-1):"DESC_CHANNEL"}.get((a,b))
    return None

def signature(e):
    return (e.pattern.kind,e.pattern.anchors,e.i,e.direction,e.stage,e.level,
            tuple((p.kind,p.anchors,p.born,p.upper,p.lower) for p in getattr(e,"alternatives",())))

def shape_grid():
    cases={"ASC_TRI":(0,.35),"DESC_TRI":(-.35,0),"SYM_TRI":(-.22,.22),
           "FALL_WEDGE":(-.55,-.22),"RISE_WEDGE":(.22,.55),
           "ASC_CHANNEL":(.35,.35),"DESC_CHANNEL":(-.35,-.35),"FLAT_CHANNEL":(0,0)}
    rows=[]
    for kind,(u,l) in cases.items():
        for width in (2,3,4,6,8,10,15):
            for factor in (.8,1,1.2):
                upper=Line(0,100+width,u*factor*width/40,(0,40))
                lower=Line(0,100,l*factor*width/40,(0,40))
                result=classify_envelope(upper,lower,0,40,1)
                expected=kind
                actual=result[0] if result else None
                rows.append(dict(expected=expected,actual=actual,width_atr=width,factor=factor,
                                 status="MATCH" if actual==expected else "REJECTED" if actual is None else "DIFFERENT"))
    return rows

def validate(b,symbol,cfg,chart_dir=None,prefix=False):
    events=scan(b,cfg)
    rows=[]; allrows={}; primary_keys=set()
    for e in events:
        primary_keys.add(e.pattern.key(b))
        for p in (e.pattern,)+getattr(e,"alternatives",()):
            key=p.key(b)
            if key in allrows:continue
            x={"kind":p.kind,"date":utc(b.t[e.i])[:10],"i":e.i,"stage":e.stage,
               "start":p.start,"end":p.end,"born":p.born,"key":key,"anchors":list(p.anchors),
               "atr":p.atr,"contact_grade":getattr(p,"contact_grade",None)}
            if p.kind in SHAPES:
                s=p.anchors[1] if p.kind.endswith("FLAG") else p.start
                u,l=p.upper,p.lower; w0=u.at(s)-l.at(s); w1=u.at(p.end)-l.at(p.end)
                du=u.slope*(p.end-s)/w0; dl=l.slope*(p.end-s)/w0
                shape=rubric(du,dl)
                xx=np.arange(s,p.born+1)
                wick=max(0.,float(np.max(np.maximum(b.h[xx]-u.at(xx),l.at(xx)-b.l[xx]))/p.atr))
                body=max(0.,float(np.max(np.maximum(np.maximum(b.o[xx],b.c[xx])-u.at(xx),
                                                    l.at(xx)-np.minimum(b.o[xx],b.c[xx])))/p.atr))
                x.update(du=float(du),dl=float(dl),width_ratio=float(w1/w0),width_atr=float(w0/p.atr),
                         rubric=shape,contacts=len(u.touches)+len(l.touches),wickmax=wick,bodymax=body,
                         status="MATCH" if p.kind==shape else "REVIEW" if p.kind.endswith("FLAG") else
                         "AMBIGUOUS" if shape is None else "DIFFERENT",
                         upper=dict(i=u.i,value=u.value,slope=u.slope,touches=list(u.touches)),
                         lower=dict(i=l.i,value=l.value,slope=l.slope,touches=list(l.touches)))
            elif p.kind in ("DB","DT"):
                a,m,z=p.anchors
                v1,v2,vm=(b.l[a],b.l[z],b.h[m]) if p.kind=="DB" else (b.h[a],b.h[z],b.l[m])
                difference=abs(v1-v2)/min(abs(vm-v1),abs(vm-v2))
                x.update(depth_ratio=float(difference),status="MATCH" if difference<=.25+1e-10 else "REVIEW")
            else:x["status"]="REVIEW"
            allrows[key]=x
    for key,x in allrows.items():
        x["primary"]=key in primary_keys
        rows.append(x)
    breakouts=[e for e in events if e.stage in ("BREAK","WEAK","EXTENDED")]
    pairs=[]
    for i,a in enumerate(breakouts):
        for z in breakouts[i+1:]:
            if a.i!=z.i or a.direction!=z.direction:continue
            p,q=a.pattern,z.pattern
            overlap=max(0,min(p.end,q.end)-max(p.start,q.start)+1)/max(1,min(p.end-p.start+1,q.end-q.start+1))
            delta=abs(a.level-z.level)/max(a.atr,z.atr)
            if delta<=1e-8 or (delta<=.35 and overlap>=.60):
                pairs.append([a.i,p.kind,q.kind,delta,overlap])
    prefix_checks=0
    if prefix:
        for i in sorted({e.i for e in events}|set(range(39,len(b),25))):
            check=[signature(e) for e in scan(b.prefix(i+1),cfg)]
            assert check==[signature(e) for e in events if e.i<=i],(symbol,i)
            prefix_checks+=1
    if chart_dir:
        from formasyon.chart import draw
        for kind in sorted({e.pattern.kind for e in events}):
            e=next((e for e in breakouts if e.pattern.kind==kind),None)
            if e is None:e=next(e for e in events if e.pattern.kind==kind)
            draw(Path(chart_dir)/f"{symbol}_{kind}.png",symbol,"1d",e,b)
    out_events=[dict(i=e.i,date=utc(b.t[e.i])[:10],kind=e.pattern.kind,direction=e.direction,
                     stage=e.stage,level=e.level,start=e.pattern.start,end=e.pattern.end,
                     alternatives=[dict(kind=p.kind,start=p.start,end=p.end,anchors=p.anchors)
                                   for p in getattr(e,"alternatives",())]) for e in events]
    return dict(bars=len(b),first=utc(b.t[0])[:10],last=utc(b.t[-1])[:10],events=out_events,
                structures=rows,breakouts=len(breakouts),duplicate_pairs=pairs,prefix_checks=prefix_checks)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--data",required=True);p.add_argument("--cutoff",required=True)
    p.add_argument("--output",required=True);p.add_argument("--charts");p.add_argument("--prefix",action="store_true")
    a=p.parse_args();cut=int(datetime.fromisoformat(a.cutoff).replace(tzinfo=timezone.utc).timestamp()*1000)
    data={}
    for path in sorted(Path(a.data).glob("BINANCE_*.csv")):
        b=tv(path,cut)
        if b is None:continue
        symbol=path.name.split(",")[0].removeprefix("BINANCE_")
        if symbol not in data or len(b)>len(data[symbol]):data[symbol]=b
    if not data:p.error("no valid volume CSV")
    results={s:validate(b,s,Config(side="both"),a.charts,a.prefix) for s,b in data.items()}
    grid=shape_grid()
    rows=[r for v in results.values() for r in v["structures"]]
    primary=[r for r in rows if r["primary"]]
    summary=dict(bars=sum(v["bars"] for v in results.values()),patterns=len(primary),
                 all_patterns=len(rows),primary_status=dict(Counter(r["status"] for r in primary)),
                 all_status=dict(Counter(r["status"] for r in rows)),
                 breaks=sum(v["breakouts"] for v in results.values()),
                 all_events=sum(len(v["events"]) for v in results.values()),
                 duplicate_pairs=sum(len(v["duplicate_pairs"]) for v in results.values()),
                 prefix_checks=sum(v["prefix_checks"] for v in results.values()),
                 wick_cross=sum(r.get("wickmax",0)>1e-8 for r in rows),
                 body_cross=sum(r.get("bodymax",0)>1e-8 for r in rows),
                 grid=dict(Counter(r["status"] for r in grid)))
    out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(dict(summary=summary,datasets=results,grid=grid),indent=2,ensure_ascii=False))
    print(json.dumps(summary,indent=2))
if __name__=="__main__":main()
