"""Independent public feeds. All workers share the same request gate and candle cutoff."""
import json
import threading
import time
import urllib.request
from urllib.error import HTTPError
from urllib.parse import urlencode

import numpy as np
from .model import Bars, INTERVAL_MS


class DataError(Exception):
    pass


class RateLimited(DataError):
    pass


class Binance:
    def __init__(self, market="spot", spacing=None):
        self.market = market
        self.base, interval = {
            "spot": ("https://data-api.binance.vision/api/v3", 0.10),
            "futures": ("https://fapi.binance.com/fapi/v1", 0.20),
        }[market]
        self.spacing = interval if spacing is None else spacing
        self.gate = threading.Lock()
        self.next_request = 0.0
        self.stop = None
        self.truncated = {}

    def acquire(self):
        while True:
            with self.gate:
                if self.stop:
                    raise self.stop[0](self.stop[1])
                now = time.monotonic()
                remaining = self.next_request - now
                if remaining <= 0:
                    self.next_request = now + self.spacing
                    return
            time.sleep(remaining)

    def get(self, resource, params=None):
        url = self.base + "/" + resource.lstrip("/")
        if params:
            url += "?" + urlencode(params)
        for attempt in range(3):
            self.acquire()
            try:
                with urllib.request.urlopen(url, timeout=15) as response:
                    payload = json.loads(response.read(32_000_000))
                if isinstance(payload, dict) and "code" in payload:
                    raise DataError(f"{self.market} API {payload['code']}")
                return payload
            except HTTPError as exc:
                reason = f"{self.market} HTTP {exc.code}"
                if exc.code in (418, 429, 403, 451):
                    error = RateLimited if exc.code in (418, 429) else DataError
                    with self.gate:
                        self.stop = (error, reason)
                    raise error(reason) from None
                if exc.code < 500:
                    raise DataError(reason) from None
            except (OSError, ValueError) as exc:
                reason = type(exc).__name__
            if attempt < 2:
                time.sleep(2 ** attempt)
        raise DataError(reason)

    def server_time(self):
        return int(self.get("time")["serverTime"])

    def eligible(self, item):
        if item.get("status") != "TRADING" or item.get("quoteAsset") != "USDT":
            return False
        if self.market == "spot":
            return item.get("isSpotTradingAllowed") is True
        return item.get("contractType") == "PERPETUAL" and item.get("marginAsset") == "USDT"

    def universe(self, symbols=None):
        records = self.get("exchangeInfo")["symbols"]
        active = {r["symbol"] for r in records if self.eligible(r)}
        if not active:
            raise DataError("Empty active market")
        requested = set(symbols or [])
        selected = sorted(active & requested if requested else active)
        return selected, dict(market=self.market, eligible=len(active), selected=selected,
                              rejected=sorted(requested - active))

    def bars(self, symbol, interval, limit, as_of):
        size = INTERVAL_MS[interval]
        end = int(as_of) // size * size - 1
        # Read backwards from one frozen cutoff. Never overlap page boundaries.
        data = []
        cursor = end
        while len(data) < limit:
            count = min(1000, limit - len(data))
            page = self.get("klines", dict(symbol=symbol, interval=interval,
                                           limit=count, endTime=cursor))
            if not isinstance(page, list) or len(page) > count:
                raise DataError("Invalid candle page")
            if not page:
                break
            data = page + data
            if len(page) < count:
                break
            cursor = int(page[0][0]) - 1
        # Relistings can leave whole missing periods. Keep only a continuous suffix.
        starts = [int(row[0]) for row in data]
        offset = 0
        for i, (prev, current) in enumerate(zip(starts, starts[1:]), 1):
            if current <= prev or (current-prev) % size:
                raise DataError("Invalid candle order or alignment")
            if current-prev > size:
                offset = i
        # Exclude any shortened session and all preceding history.
        for i, row in enumerate(data):
            if int(row[6]) - starts[i] != size - 1:
                offset = max(offset, i + 1)
        if offset == len(data):
            raise DataError("No complete final candle")
        if offset:
            with self.gate:
                self.truncated[symbol + "/" + interval] = len(data)-offset
        candles = parse_klines(data[offset:], interval, as_of)
        if int(candles.close_t[-1]) != end:
            raise DataError("Missing last closed candle")
        return candles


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
