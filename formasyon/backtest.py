"""Single-symbol research only. Decisions at close, next-open fills, gap & stop-first."""
import argparse, json
import numpy as np
from .model import Config,utc
from .io import read_csv,write_json
from .engine import scan

def simulate(b,events,start,end,stop_atr=1.8,target_r=2.,fee=.002):
    """Long-only spot, non-overlapping positions, no leverage. Fee is round trip."""
    signals={e.i:e for e in sorted(events,key=lambda e:e.pattern.quality) if e.stage=="BREAK" and e.direction==1}
    trades=[]; position=None
    for i in range(start,end):
        if position is None and i-1>=start and i-1 in signals:
            e=signals[i-1]; entry=float(b.o[i]); risk=e.atr*stop_atr
            if risk>0 and entry-risk>0:
                position=(i,entry,entry-risk,entry+target_r*risk,e)
        if position is None: continue
        entered,entry,sl,tp,e=position; op,hi,lo=map(float,(b.o[i],b.h[i],b.l[i]))
        if op<=sl: exit_px=op; reason="gap_stop"
        elif op>=tp: exit_px=op; reason="gap_target"
        elif lo<=sl: exit_px=sl; reason="stop"
        elif hi>=tp: exit_px=tp; reason="target"
        elif i==end-1: exit_px=float(b.c[i]); reason="period_end"
        else: continue
        # Equal halves, multiplicative per-side commission.
        net=(exit_px*(1-fee/2))/(entry*(1+fee/2))-1
        trades.append({"signal":utc(b.close_t[e.i]+1),"entry":utc(b.t[entered]),"exit":utc(b.t[i]),
                       "entry_price":entry,"exit_price":exit_px,"net_return":net,"reason":reason,
                       "pattern":e.pattern.kind})
        position=None
    return trades

def stats(trades,b,start,end,fee=.002):
    r=np.array([x["net_return"] for x in trades])
    eq=np.r_[1,np.cumprod(1+r)]
    best_removed={}
    for k in (1,2):
        if len(r)>k: best_removed[str(k)]=float(np.prod(1+np.sort(r)[:-k])-1)
        else: best_removed[str(k)]=None
    hold=float(b.c[end-1]*(1-fee/2)/(b.o[start]*(1+fee/2))-1)
    return {"trades":len(r),"sample":"insufficient (<30)" if len(r)<30 else ">=30; not proof",
            "net_return":float(eq[-1]-1),"buy_hold_net":hold,
            "closed_trade_drawdown":float(np.min(eq/np.maximum.accumulate(eq)-1)),
            "win_rate":float(np.mean(r>0)) if len(r) else None,"without_best":best_removed}

def run(b,cfg=Config(),split=.70):
    if not .5<=split<=.9 or len(b)<150: raise ValueError("need >=150 bars, split .5.. .9")
    events=scan(b,cfg); boundary=int(len(b)*split)
    train=simulate(b,events,0,boundary); test=simulate(b,events,boundary,len(b))
    # Test period not used for optimization. Show predeclared neighboring stop values.
    sensitivity={}
    for sa in (1.5,1.8,2.1):
        x=simulate(b,events,boundary,len(b),stop_atr=sa)
        sensitivity[str(sa)]=stats(x,b,boundary,len(b))
    return {"method":"chronological split; fixed parameters; next open; 0.20% round trip; stop first; no slippage/funding; no overlapping position",
            "split_utc":utc(b.t[boundary]),"development":stats(train,b,0,boundary),
            "holdout":stats(test,b,boundary,len(b)),"holdout_stop_sensitivity":sensitivity,
            "development_trades":train,"holdout_trades":test}

def main():
    p=argparse.ArgumentParser();p.add_argument("file");p.add_argument("--timeframe",default="1d");p.add_argument("--output",default="output/backtest.json")
    a=p.parse_args(); result=run(read_csv(a.file,a.timeframe));write_json(a.output,result)
    print(json.dumps({k:result[k] for k in ("development","holdout")},indent=2))
if __name__=="__main__": main()
