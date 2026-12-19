"""Shared Turkish presentation for the chart and searchable Telegram title."""
from datetime import datetime, timezone, timedelta
from math import floor, log10
from .model import NAMES, STAGES

TR = timezone(timedelta(hours=3))
MONTHS = "Oca Şub Mar Nis May Haz Tem Ağu Eyl Eki Kas Ara".split()
STYLES = {"NEAR":("🟡","#ffce44"), "BREAK":("🟢","#36e0b6"),
          "RETEST":("🔵","#79baff"), "WEAK":("🟠","#ffad54"),
          "FAILED":("🔴","#ff7888"), "EXTENDED":("🟣","#c49cff")}


def pair(symbol):
    return symbol[:-4]+"/USDT" if symbol.endswith("USDT") else symbol


def period(tf):
    return tf[:-1]+{"d":"G","h":"S","m":"dk"}.get(tf[-1],tf[-1])


def price(value):
    decimals = max(2, 4-floor(log10(abs(value)))) if value else 2
    return f"{value:.{decimals}f}".replace(".",",")


def stamp(ms):
    t = datetime.fromtimestamp(ms/1000, TR)
    return f"{t.day} {MONTHS[t.month-1]} {t.year}  ·  {t:%H.%M} TSİ"


def details(e):
    up = e.direction == 1
    level = "Direnç" if up else "Destek"
    if e.stage in ("RETEST", "FAILED"):
        level = "Kırılım seviyesi"
    if e.stage == "NEAR":
        delta = abs(e.level-e.price)*100/e.price
        target = "Dirence" if up else "Desteğe"
        if not delta:
            return level, "Fiyat seviyede"
        if delta < .01:
            return level, f"{target} %0,01’den az kaldı"
        return level, f"{target} %{delta:.2f} kaldı".replace(".",",")
    if e.level <= 0:
        return level, "Seviye hesaplanamadı"
    diff = (e.price-e.level)*100/e.level
    if abs(diff) < .01:
        return level, "Kapanış seviyede" if not diff else "Fark %0,01’den az"
    side = "üzerinde" if diff > 0 else "altında"
    return level, f"Seviyenin %{abs(diff):.2f} {side}".replace(".",",")


def structure(p):
    grade = {"MULTI":"  ·  5+ temas","BASIC":"  ·  4 temas"}.get(p.contact_grade,"")
    return f"{p.end-p.start} mum{grade}"


def title(symbol,tf,e):
    icon = STYLES[e.stage][0]
    direction = "↑" if e.direction == 1 else "↓"
    result = f"{icon} {pair(symbol)} · {period(tf)} · {NAMES[e.pattern.kind]}\n{direction} {STAGES[e.stage]}"
    if e.breakout_stage == "WEAK":
        result += " · İlk kırılım zayıf"
    return result


def volume_text(ratio):
    if ratio is None:
        return "Veri yok"
    if 0 < ratio < .01:
        return "< 0,01× ortalama"
    return f"{ratio:.2f}× ortalama".replace(".", ",")
