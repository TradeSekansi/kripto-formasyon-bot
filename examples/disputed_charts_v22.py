"""Draw actual event-time charts on four disputed dates, with no future candles.
Use PYTHONPATH=<version root> to render the corresponding engine.
"""
import argparse
from pathlib import Path
from datetime import datetime,timezone
from geometry_audit import tv
from formasyon.model import Config,utc
from formasyon.engine import scan
from formasyon.chart import draw

CASES=[("AVAXUSDT","2026-08-19","ASC_TRI","SYM_TRI"),("ETHUSDT","2026-10-30","FLAT_CHANNEL","DESC_CHANNEL"),
       ("SOLUSDT","2026-03-17","FLAT_CHANNEL","ASC_CHANNEL"),("XRPUSDT","2026-10-29","FLAT_CHANNEL","DESC_TRI")]
def main():
    p=argparse.ArgumentParser();p.add_argument("--data",required=True);p.add_argument("--cutoff",required=True)
    p.add_argument("--version",choices=("before","after"),required=True);p.add_argument("--output",required=True);a=p.parse_args()
    cut=int(datetime.fromisoformat(a.cutoff).replace(tzinfo=timezone.utc).timestamp()*1000)
    for symbol,date,old,new in CASES:
        data=[tv(f,cut) for f in sorted(Path(a.data).glob(f"BINANCE_{symbol},*.csv"))]
        b=max((b for b in data if b is not None),key=len);kind=old if a.version=="before" else new
        matches=[e for e in scan(b,Config(side="both")) if e.pattern.kind==kind and utc(b.t[e.i])[:10]==date]
        if not matches: print("No event",symbol,date,kind);continue
        e=max(matches,key=lambda e:e.pattern.quality)
        draw(Path(a.output)/f"{symbol}_{date}_{a.version}.png",symbol,"1d",e,b)
if __name__=="__main__":main()
