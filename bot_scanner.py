#!/usr/bin/env python3
"""TradeSekansı — one scheduled Binance scan. No orders."""
import argparse, concurrent.futures, os, re, sys, time
from pathlib import Path
from formasyon.model import Config,INTERVAL_MS,utc
from formasyon.binance import Binance
from formasyon.engine import scan
from formasyon.io import State,event_dict,write_json
from formasyon.telegram import Telegram,caption

def csv(x): return list(dict.fromkeys(s.strip() for s in (x or "").split(",") if s.strip()))
def env(name,default): return os.getenv(name,default).strip() or default
def cli():
    p=argparse.ArgumentParser(description="TradeSekansı Kripto Formasyon Botu v2.3")
    p.add_argument("--symbols",default=env("SYMBOLS",""),help="Boş: aktif Spot USDT pariteleri")
    p.add_argument("--timeframes",default=env("TIMEFRAMES","1d"))
    p.add_argument("--market",choices=("spot","futures"),default="spot")
    p.add_argument("--limit",type=int,default=int(env("CANDLE_LIMIT","2000")))
    p.add_argument("--workers",type=int,default=int(env("WORKERS","6")))
    p.add_argument("--catchup",type=int,default=int(env("CATCHUP_BARS","5")))
    p.add_argument("--alerts",default=env("ALERT_STAGES","NEAR,BREAK,RETEST"),help="NEAR,BREAK,WEAK,EXTENDED,RETEST,FAILED")
    p.add_argument("--side",choices=["long","both"],default=env("SIDE","long"))
    p.add_argument("--wick-tolerance",type=float,default=float(env("WICK_TOLERANCE_ATR","0")),help="0: fitil kesişimi yok; en fazla 0.12 ATR")
    p.add_argument("--max-alerts",type=int,default=int(env("MAX_ALERTS","50")))
    p.add_argument("--state",default=env("STATE_DB","state/alerts_v2.sqlite"))
    p.add_argument("--output",default=env("OUTPUT_DIR","output"))
    p.add_argument("--test-telegram",action="store_true")
    p.add_argument("--dry-run",action="store_true",help="Piyasayı tarar; Telegram ve DB değişmez")
    p.add_argument("--once",action="store_true",help="Uyumluluk amacıyla; zaten tek tur")
    return p.parse_args()

def main():
    a=cli()
    if a.test_telegram:
        Telegram.from_env().message("✅ TradeSekansı Formasyon Botu v2.3 bağlantı testi.")
        print("Telegram test mesajı kabul edildi.")
        return 0
    tfs=csv(a.timeframes)
    symbols=[s.upper().split(":")[-1] for s in csv(a.symbols)]
    if a.market=="futures":
        symbols=[s.removesuffix(".P") for s in symbols]
        if not symbols:
            symbols=Path(__file__).with_name("binance_futures_usdt.txt").read_text(encoding="utf8").split()
        if not a.dry_run:
            raise ValueError("Futures verification only: use --dry-run")
    stages=set(csv(a.alerts)); allowed={"NEAR","BREAK","WEAK","EXTENDED","RETEST","FAILED"}
    if not tfs or any(t not in INTERVAL_MS for t in tfs): raise ValueError("unsupported timeframe")
    if any(not s.isalnum() or not s.endswith("USDT") for s in symbols): raise ValueError("invalid symbol")
    if not stages or not stages<=allowed: raise ValueError("invalid alert stages")
    if not (280<=a.limit<=2000 and 1<=a.workers<=12 and 1<=a.catchup<=20 and 1<=a.max_alerts<=200 and 0<=a.wick_tolerance<=.12):
        raise ValueError("configuration out of bounds")
    tg=None if a.dry_run else Telegram.from_env() # fail before any market scan if credentials missing
    cfg=Config(side=a.side,penetration_atr=a.wick_tolerance); api=Binance(a.market)
    start=time.monotonic(); cutoff=api.server_time()
    universe,umeta=api.universe(symbols or None)
    output=Path(a.output); output.mkdir(parents=True,exist_ok=True)
    stat={"cutoff_utc":utc(cutoff),"geometry_wick_tolerance_atr":cfg.penetration_atr,"universe":umeta,"symbols":len(universe),
          "timeframes":tfs,"requested":len(universe)*len(tfs),"success":0,"failed":0,
          "short_history":[],"insufficient":0,"events":0,"eligible":0,"sent":0,"duplicates":0,
          "deferred":0,"correlated":0,"send_errors":0,"history_truncated":0,"dry_run":a.dry_run,"errors":[]}
    rows=[]; groups={}; failed_keys=set()
    if not universe:
        write_json(output/"summary.json",stat); print("Uygun aktif parite yok. Ayarları kontrol edin."); return 1
    state=None if a.dry_run else State(a.state)
    def worker(s,tf):
        b=api.bars(s,tf,a.limit,cutoff)
        if len(b)<60: return b,None
        return b,scan(b,cfg)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
            futures={pool.submit(worker,s,tf):(s,tf) for s in universe for tf in tfs}
            for f in concurrent.futures.as_completed(futures):
                s,tf=futures[f]
                try:
                    b,events=f.result()
                    if events is None:
                        stat["short_history"].append([s,tf,len(b)]); stat["insufficient"]+=1; continue
                    stat["success"]+=1
                    old=state.cursor(s,tf) if state else None
                    # Bounded catch-up. First scan only latest fully closed bar.
                    earliest=int(b.t[max(0,len(b)-a.catchup)])
                    threshold=int(b.t[-1])-1 if old is None else max(old,earliest-1)
                    # Persist the starting cursor before delivery: a failed or deferred first
                    # alert can then be caught on the next scheduled run.
                    if state and old is None: state.advance(s,tf,b.t[-2])
                    if old is not None and old+INTERVAL_MS[tf]<earliest:
                        stat["history_truncated"]+=1
                    fresh=[e for e in events if int(b.t[e.i])>threshold]
                    stat["events"]+=len(fresh)
                    groups[(s,tf)]=(b,fresh)
                    for e in fresh:
                        row=event_dict(s,tf,e,b); row["delivery"]="not_selected"
                        rows.append((row,e,b))
                        if e.stage in stages:
                            stat["eligible"]+=1; row["delivery"]="pending"
                except Exception as e:
                    stat["failed"]+=1; stat["errors"].append({"symbol":s,"tf":tf,"error":str(e)[:160]})
                done=stat["success"]+stat["failed"]+stat["insufficient"]
                if done%50==0 or done==stat["requested"]: print(f"Taranan: {done}/{stat['requested']} | hata: {stat['failed']}",flush=True)
        # Chronological delivery with quality used only to order simultaneous alerts.
        rows.sort(key=lambda x:(int(x[2].t[x[1].i]),-x[1].pattern.quality,x[0]["symbol"],x[0]["timeframe"]))
        from formasyon.chart import draw
        budget=a.max_alerts if not a.dry_run else min(a.max_alerts,10)
        used=0; similar={}
        for row,e,b in rows:
            if row["delivery"]!="pending": continue
            s,tf=row["symbol"],row["timeframe"]
            if state and state.contains(s,tf,e,b):
                stat["duplicates"]+=1; row["delivery"]="duplicate";
                group=(s,tf,e.direction,e.stage,int(b.t[e.i]))
                similar.setdefault(group,[]).append((e.level,e.atr)); continue
            # Secondary delivery safeguard; merged alternative shapes are already in JSON.
            group=(s,tf,e.direction,e.stage,int(b.t[e.i]))
            if any(abs(level-e.level)<=.35*max(ref,e.atr) for level,ref in similar.get(group,[])):
                row["delivery"]="correlated"; stat["correlated"]+=1; continue
            if used>=budget:
                stat["deferred"]+=1; row["delivery"]="deferred"; failed_keys.add((s,tf)); continue
            used+=1
            path=output/"charts"/f"{s}_{tf}_{e.pattern.kind}_{e.stage}_{e.direction}_{int(b.t[e.i])}.png"
            try:
                draw(path,s,tf,e,b); row["chart"]=str(path.relative_to(output))
                if tg:
                    tg.photo(path,caption(s,tf,e,b))
                    state.mark(s,tf,e,b); stat["sent"]+=1; row["delivery"]="sent"
                    time.sleep(1.1)
                else: row["delivery"]="dry_run"
                similar.setdefault(group,[]).append((e.level,e.atr))
            except Exception as ex:
                failed_keys.add((s,tf)); stat["send_errors"]+=1; row["delivery"]="error"
                # Telegram deliberately does not expose request URLs or response body.
                stat["errors"].append({"symbol":s,"tf":tf,"error":type(ex).__name__})
        if state:
            for (s,tf),(b,_) in groups.items():
                if (s,tf) not in failed_keys: state.advance(s,tf,b.t[-1])
        stat["continuous_after_gap"]=dict(api.truncated)
        print("Kesintiden sonra kalan mumlar",stat["continuous_after_gap"])
        print("Bildirim adayları",[(r["symbol"],e.stage) for r,e,_ in rows if e.stage in stages])
        stat["seconds"]=round(time.monotonic()-start,2)
        print("Market",a.market,"short history",stat["insufficient"],"rejected",len(umeta.get("rejected",[])),"selected alerts",stat["eligible"],"errors",stat["errors"][:3])
        write_json(output/"events.json",[row for row,_,_ in rows])
        write_json(output/"summary.json",stat)
        print(f"Tamamlandı: {stat['success']}/{stat['requested']} | hata {stat['failed']} | olay {stat['events']} | gönderilen {stat['sent']} | ertelenen {stat['deferred']} | {stat['seconds']} sn")
        if stat["failed"] or stat["send_errors"] or not stat["success"]: return 1
        return 0
    finally:
        if state: state.close()
if __name__=="__main__":
    try: sys.exit(main())
    except Exception as e:
        print(f"Tarama durdu: {type(e).__name__}: {str(e)[:160]}",file=sys.stderr)
        sys.exit(1)
