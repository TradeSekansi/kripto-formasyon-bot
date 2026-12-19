"""Closed candles, immutable geometry, configuration."""
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import numpy as np

INTERVAL_MS = {"15m": 900_000, "30m": 1_800_000, "1h": 3_600_000,
               "2h": 7_200_000, "4h": 14_400_000, "6h": 21_600_000,
               "8h": 28_800_000, "12h": 43_200_000, "1d": 86_400_000}
NAMES = {"DB": "Çift Dip", "DT": "Çift Tepe", "IHS": "Ters OBO", "HS": "OBO",
         "ASC_TRI": "Yükselen Üçgen", "DESC_TRI": "Alçalan Üçgen", "SYM_TRI": "Simetrik Üçgen",
         "FALL_WEDGE": "Alçalan Takoz", "RISE_WEDGE": "Yükselen Takoz",
         "ASC_CHANNEL": "Yükselen Kanal", "DESC_CHANNEL": "Alçalan Kanal",
         "FLAT_CHANNEL": "Yatay Kanal", "BULL_FLAG": "Boğa Bayrağı",
         "BEAR_FLAG": "Ayı Bayrağı", "CUP": "Fincan ve Kulp"}
STAGES = {"NEAR": "Kırılıma Yakın", "BREAK": "Onaylı Kırılım",
          "WEAK": "Zayıf Kırılım", "EXTENDED": "Kırılım — Uzak",
          "RETEST": "Retest Onayı", "FAILED": "Kırılım Başarısız"}
def utc(ms): return datetime.fromtimestamp(int(ms)/1000, tz=timezone.utc).isoformat()

@dataclass(frozen=True)
class Config:
    pivot_left: int = 3
    pivot_right: int = 3
    atr_len: int = 14
    min_span: int = 12
    max_span: int = 1000
    expiry: int = 32
    touch_atr: float = 0.22
    penetration_atr: float = 0.0
    break_atr: float = 0.12
    near_atr: float = 0.65
    rvol_min: float = 1.30
    max_extension_atr: float = 2.0
    retest_atr: float = 0.25
    retest_max_depth: float = 0.80
    retest_wait: int = 12
    fail_atr: float = 0.50
    min_move_atr: float = 0.55
    side: str = "long"
    def __post_init__(self):
        if not (1 <= self.pivot_left <= 72 and 1 <= self.pivot_right <= 72):
            raise ValueError("pivot_left/right 1..72")
        if not (2 <= self.atr_len <= 60 and 6 <= self.min_span <= self.max_span <= 1000):
            raise ValueError("invalid ATR/span")
        if not (1 <= self.expiry <= 90 and 1 <= self.retest_wait <= 60):
            raise ValueError("invalid expiry")
        if self.side not in {"long","both"}: raise ValueError("side")
        for name in ("touch_atr","penetration_atr","break_atr","near_atr","rvol_min",
                     "max_extension_atr","retest_atr","retest_max_depth","fail_atr","min_move_atr"):
            value = getattr(self,name)
            if not math.isfinite(value) or value < 0 or (value == 0 and name != "penetration_atr"): raise ValueError(name)
        if self.touch_atr < self.penetration_atr or self.retest_max_depth < self.retest_atr:
            raise ValueError("invalid tolerance order")

@dataclass(frozen=True)
class Bars:
    t: np.ndarray
    close_t: np.ndarray
    o: np.ndarray
    h: np.ndarray
    l: np.ndarray
    c: np.ndarray
    v: np.ndarray
    q: np.ndarray
    def __len__(self): return len(self.t)
    def prefix(self, end):
        return Bars(*(getattr(self,k)[:end] for k in self.__dataclass_fields__))
    def validate(self, interval=None):
        n = len(self)
        if n == 0 or any(len(getattr(self,k)) != n for k in self.__dataclass_fields__):
            raise ValueError("empty or inconsistent candles")
        if any(not np.all(np.isfinite(getattr(self,k))) for k in self.__dataclass_fields__):
            raise ValueError("invalid numeric candle")
        if np.any(self.close_t < self.t) or np.any(np.diff(self.t) <= 0):
            raise ValueError("invalid candle timestamps")
        if np.any(self.h < np.maximum(self.o,self.c)) or np.any(self.l > np.minimum(self.o,self.c)) or np.any(self.l <= 0):
            raise ValueError("invalid OHLC")
        if np.any(self.v < 0) or np.any(self.q < 0): raise ValueError("negative volume")
        if interval:
            step = INTERVAL_MS[interval]
            if np.any(np.diff(self.t) != step) or np.any(self.close_t-self.t != step-1):
                raise ValueError("missing or malformed candle intervals")
        return self

@dataclass(frozen=True)
class Pivot:
    i: int
    value: float
    high: bool
    confirmed: int

@dataclass(frozen=True)
class Line:
    i: int
    value: float
    slope: float
    touches: tuple[int,...]
    def at(self, i): return self.value + (i-self.i)*self.slope

@dataclass(frozen=True)
class Pattern:
    kind: str
    start: int
    end: int
    born: int
    directions: tuple[int,...]
    upper: Line|None
    lower: Line|None
    atr: float
    anchors: tuple[int,...]
    quality: float
    @property
    def contact_grade(self):
        if self.kind in {"ASC_TRI","DESC_TRI","SYM_TRI","FALL_WEDGE","RISE_WEDGE",
                         "ASC_CHANNEL","DESC_CHANNEL","FLAT_CHANNEL","BULL_FLAG","BEAR_FLAG"}:
            return "BASIC" if len(self.upper.touches)+len(self.lower.touches)<5 else "MULTI"
        return None
    def trigger(self, direction):
        return self.upper if direction==1 else self.lower
    def key(self, bars):
        # Date-based rather than positional keys: stable as the rolling input shifts.
        return self.kind + ":" + ":".join(str(int(bars.t[i])) for i in self.anchors)

@dataclass(frozen=True)
class Event:
    pattern: Pattern
    i: int
    direction: int
    stage: str
    level: float
    price: float
    atr: float
    rvol: float|None
    distance: float
    breakout_i: int|None = None
    breakout_stage: str|None = None
    alternatives: tuple[Pattern,...] = ()
    def key(self, bars):
        return f"{self.pattern.key(bars)}:{self.direction}:{self.stage}:{int(bars.t[self.breakout_i if self.breakout_i is not None else self.i])}"
