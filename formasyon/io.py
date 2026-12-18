"""State and artifact persistence. Database contains event keys only, never credentials."""
import json, sqlite3, os, csv
from pathlib import Path
import numpy as np
from .model import Bars,INTERVAL_MS,utc,NAMES,STAGES

class State:
    def __init__(self,path):
        Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path)
        self.db.execute("PRAGMA trusted_schema=OFF")
        self.db.execute("CREATE TABLE IF NOT EXISTS sent (key TEXT PRIMARY KEY, symbol TEXT, tf TEXT, sent_ms INTEGER)")
        self.db.execute("CREATE TABLE IF NOT EXISTS cursor (symbol TEXT, tf TEXT, last_ms INTEGER, PRIMARY KEY(symbol,tf))")
        self.db.commit()
    def cursor(self,s,tf):
        r=self.db.execute("SELECT last_ms FROM cursor WHERE symbol=? AND tf=?",(s,tf)).fetchone()
        return int(r[0]) if r else None
    def advance(self,s,tf,t):
        self.db.execute("INSERT INTO cursor VALUES (?,?,?) ON CONFLICT(symbol,tf) DO UPDATE SET last_ms=max(last_ms,excluded.last_ms)",(s,tf,int(t)))
        self.db.commit()
    def key(self,s,tf,e,b):
        # At most one event per symbol/timeframe/type/direction/stage/event candle.
        # Independent of window offset and small ATR initialization drift.
        return f"{s}:{tf}:{e.pattern.kind}:{e.direction}:{e.stage}:{int(b.t[e.i])}"
    def contains(self,s,tf,e,b):
        return self.db.execute("SELECT 1 FROM sent WHERE key=?",(self.key(s,tf,e,b),)).fetchone() is not None
    def mark(self,s,tf,e,b):
        self.db.execute("INSERT OR IGNORE INTO sent VALUES (?,?,?,?)",(self.key(s,tf,e,b),s,tf,int(b.t[e.i])))
        self.db.commit()
    def close(self): self.db.close()

def _line_geometry(line,b,high):
    if line is None: return None
    return {"anchor_utc":utc(b.t[line.i]),"anchor_price":float(line.value),
            "slope_per_bar":float(line.slope),
            "touches":[{"utc":utc(b.t[i]),"wick_price":float(b.h[i] if high else b.l[i]),
                         "line_price":float(line.at(i))} for i in line.touches]}

def event_dict(s,tf,e,b):
    return {"symbol":s,"timeframe":tf,"pattern":NAMES[e.pattern.kind],"kind":e.pattern.kind,
            "direction":"UP" if e.direction==1 else "DOWN","stage":e.stage,"status":STAGES[e.stage],
            "event_open_utc":utc(b.t[e.i]),"event_close_utc":utc(b.close_t[e.i]+1),
            "pattern_start":utc(b.t[e.pattern.start]),"pattern_end":utc(b.t[e.pattern.end]),
            "confirmed":utc(b.close_t[e.pattern.born]+1),"level":e.level,
            "price":e.price,"atr":e.atr,"rvol":e.rvol,"distance_atr":e.distance,
            "breakout_open_utc":utc(b.t[e.breakout_i]) if e.breakout_i is not None else None,
            "original_breakout_stage":e.breakout_stage or (e.stage if e.breakout_i is not None else None),
            "quality_geometry":e.pattern.quality,"contact_grade":e.pattern.contact_grade,
            "alternative_patterns":[{"kind":p.kind,"pattern":NAMES[p.kind],
                "start":utc(b.t[p.start]),"end":utc(b.t[p.end]),
                "level":float(p.trigger(e.direction).at(e.breakout_i if e.breakout_i is not None else e.i)),
                "quality_geometry":p.quality,"contact_grade":p.contact_grade,
                "upper":_line_geometry(p.upper,b,True),"lower":_line_geometry(p.lower,b,False),
                "anchors_utc":[utc(b.t[i]) for i in p.anchors]} for p in e.alternatives],
            "id":e.key(b),
            "geometry":{"upper":_line_geometry(e.pattern.upper,b,True),
                        "lower":_line_geometry(e.pattern.lower,b,False),
                        "structural_anchors_utc":[utc(b.t[i]) for i in e.pattern.anchors]}}

def write_json(path,obj):
    p=Path(path); p.parent.mkdir(parents=True,exist_ok=True)
    tmp=p.with_suffix(p.suffix+".tmp"); tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf8"); tmp.replace(p)

def read_csv(path,interval):
    """CSV: open_time_ms,open,high,low,close,volume[,quote_volume]. All rows must be closed."""
    with open(path,encoding="utf-8-sig",newline="") as f:
        rows=list(csv.DictReader(f))
    t=np.array([int(r["open_time_ms"]) for r in rows],dtype=np.int64)
    q=np.array([float(r.get("quote_volume") or float(r["close"])*float(r["volume"])) for r in rows])
    b=Bars(t,t+INTERVAL_MS[interval]-1,*(np.array([float(r[k]) for r in rows]) for k in ("open","high","low","close","volume")),q)
    return b.validate(interval)
