"""Public spot market data only. No exchange credentials or trading operations."""
import json, threading, time, urllib.request, urllib.parse, urllib.error
import numpy as np
from .model import Bars, INTERVAL_MS

BASES=("https://data-api.binance.vision","https://api.binance.com","https://api1.binance.com")
STABLE={"USDC","FDUSD","TUSD","USDE","USDS","USD1","EUR","EURI","RLUSD","XUSD","BFUSD","RWUSD","DAI","USDP","BUSD","AEUR","EURC","USTC","PYUSD","USDT"}
class DataError(Exception): pass
class RateLimited(DataError): pass

class Binance:
    bases=BASES
    def __init__(self, timeout=12, spacing=.12):
        self.timeout=timeout; self.spacing=spacing
        self.lock=threading.Lock(); self.next_call=0.; self.pause_until=0.; self.blocked=False

    def _wait(self):
        while True:
            with self.lock:
                if self.blocked: raise RateLimited("API rate limit; scan stopped")
                now=time.monotonic()
                delay=max(self.next_call,self.pause_until)-now
                if delay<=0:
                    self.next_call=now+self.spacing
                    return
            time.sleep(min(delay,1))

    def _pause(self, seconds, block=False):
        with self.lock:
            self.pause_until=max(self.pause_until,time.monotonic()+seconds)
            self.blocked=self.blocked or block

    def get(self,path,params=None):
        query=urllib.parse.urlencode(params or {})
        last="unavailable"
        for base in self.bases:
            for attempt in range(2):
                self._wait()
                try:
                    req=urllib.request.Request(base+path+("?"+query if query else ""),headers={"User-Agent":"TradeSekansi-PatternBot/2.0"})
                    with urllib.request.urlopen(req,timeout=self.timeout) as res:
                        raw=res.read(25_000_001)
                    if len(raw)>25_000_000: raise DataError("response too large")
                    payload=json.loads(raw)
                    if isinstance(payload,dict) and "code" in payload:
                        raise DataError("Binance error code "+str(payload["code"]))
                    return payload
                except urllib.error.HTTPError as e:
                    last=f"HTTP {e.code}"
                    if e.code in (418,429):
                        try: retry=float(e.headers.get("Retry-After","30"))
                        except (ValueError,TypeError): retry=30.
                        retry=max(1.,retry)
                        if e.code==418 or retry>60 or attempt==1:
                            self._pause(retry,True)
                            raise RateLimited(f"Binance {e.code}: backoff; scan stopped") from None
                        self._pause(retry); continue
                    if e.code not in (403,451) and e.code<500:
                        raise DataError(last) from None
                    if e.code in (403,451): break
                    time.sleep(.5*(attempt+1))
                except (urllib.error.URLError,TimeoutError,OSError,json.JSONDecodeError):
                    last="network or malformed JSON"; time.sleep(.25*(attempt+1))
        raise DataError(last)

    def universe(self,min_quote=1_000_000,symbols=None):
        info=self.get("/api/v3/exchangeInfo")
        all_symbols={s["symbol"] for s in info["symbols"] if s.get("status")=="TRADING"
                     and s.get("quoteAsset")=="USDT" and s.get("isSpotTradingAllowed",False)
                     and s.get("baseAsset") not in STABLE}
        explicit=set(symbols or [])
        rejected=sorted(explicit-all_symbols)
        selected=all_symbols & explicit if explicit else all_symbols
        ticker=self.get("/api/v3/ticker/24hr")
        volumes={x["symbol"]:float(x.get("quoteVolume",0)) for x in ticker}
        # 24h rolling USDT turnover, not base coin volume. Explicit symbols use same filter.
        filtered=sorted((s for s in selected if volumes.get(s,0)>=min_quote),
                        key=lambda s:(-volumes[s],s))
        return filtered,{"eligible":len(all_symbols),"selected_before_liquidity":len(selected),
                         "liquidity_excluded":len(selected)-len(filtered),"rejected":rejected}

    def server_time(self):
        return int(self.get("/api/v3/time")["serverTime"])

    def bars(self,symbol,interval,limit,as_of):
        rows=self.get("/api/v3/klines",{"symbol":symbol,"interval":interval,"limit":limit})
        return parse_klines(rows,interval,as_of)

class FuturesBinance(Binance):
    """Official USDT perpetual market data; no Spot fallback or volume exclusion."""
    bases=("https://fapi.binance.com",)

    def __init__(self, timeout=12, spacing=.20):
        super().__init__(timeout,spacing)

    def universe(self,min_quote=0,symbols=None):
        info=self.get("/fapi/v1/exchangeInfo")
        if not isinstance(info,dict) or not isinstance(info.get("symbols"),list):
            raise DataError("invalid futures exchangeInfo")
        by_symbol={x["symbol"]:x for x in info["symbols"]}
        eligible={s for s,x in by_symbol.items()
                  if x.get("status")=="TRADING" and x.get("contractType")=="PERPETUAL"
                  and x.get("quoteAsset")=="USDT" and x.get("marginAsset")=="USDT"}
        requested=set(symbols or [])
        selected=eligible & requested if requested else eligible
        missing=sorted(requested-by_symbol.keys())
        inactive=sorted((requested & by_symbol.keys())-eligible)
        return sorted(selected),{"market":"USD-M USDT PERPETUAL","watchlist":len(requested),
                "eligible":len(eligible),"selected_before_liquidity":len(selected),
                "liquidity_excluded":0,"rejected":sorted(missing+inactive),
                "not_listed":missing,"inactive_or_wrong_contract":inactive}

    def server_time(self):
        return int(self.get("/fapi/v1/time")["serverTime"])

    def bars(self,symbol,interval,limit,as_of):
        rows=self.get("/fapi/v1/klines",{"symbol":symbol,"interval":interval,"limit":limit,
                                       "endTime":int(as_of)-1})
        return parse_klines(rows,interval,as_of)


def parse_klines(rows,interval,as_of):
    """Binance close timestamp is inclusive; exclude any bar not fully closed at cutoff."""
    if interval not in INTERVAL_MS: raise ValueError("unsupported timeframe")
    if not isinstance(rows,list): raise ValueError("invalid kline payload")
    # Use integer timestamp, keep exact time. Reject duplicated/gapped data.
    try:
        closed=[r for r in rows if int(r[6])<int(as_of)]
        if not closed: raise ValueError("no closed bars")
        b=Bars(np.array([int(r[0]) for r in closed],dtype=np.int64),
               np.array([int(r[6]) for r in closed],dtype=np.int64),
               *(np.array([float(r[j]) for r in closed],dtype=float) for j in (1,2,3,4,5,7)))
    except (TypeError,IndexError,KeyError,ValueError,OverflowError) as e:
        raise DataError("invalid kline fields") from e
    b.validate(interval)
    # Never use a stale feed as a current scan.
    if int(b.close_t[-1]) < int(as_of)-INTERVAL_MS[interval]-1:
        raise DataError("stale candles")
    return b
