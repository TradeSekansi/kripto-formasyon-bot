"""No token fallback, no URL or response body in exceptions. Telegram is a notification channel only."""
import os, re, json, urllib.request, urllib.parse, urllib.error, uuid, time
from pathlib import Path
from .model import NAMES,STAGES,utc

class TelegramError(Exception): pass
class Telegram:
    def __init__(self,token,chat,thread=""):
        if not re.fullmatch(r"\d+:[A-Za-z0-9_-]+",token or "") or not re.fullmatch(r"-?\d+|@[A-Za-z0-9_]+",chat or ""):
            raise TelegramError("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID missing or invalid")
        if thread and not re.fullmatch(r"[1-9]\d*",thread):
            raise TelegramError("invalid TELEGRAM_THREAD_ID")
        self.token=token; self.chat=chat; self.thread=thread
    @classmethod
    def from_env(cls):
        return cls(os.getenv("TELEGRAM_BOT_TOKEN","").strip(),os.getenv("TELEGRAM_CHAT_ID","").strip(),
                   os.getenv("TELEGRAM_THREAD_ID","").strip())
    def _request(self,method,body,ctype):
        # Only explicit rate-limit rejection is retried. An ambiguous network timeout
        # might be a successful delivery; never automatically resend it here.
        for attempt in range(2):
            req=urllib.request.Request(f"https://api.telegram.org/bot{self.token}/{method}",data=body,
                                       headers={"Content-Type":ctype},method="POST")
            try:
                with urllib.request.urlopen(req,timeout=25) as r:
                    payload=json.loads(r.read(1_000_001))
                if not payload.get("ok"): raise TelegramError("Telegram rejected message")
                return payload.get("result",{})
            except urllib.error.HTTPError as e:
                if e.code==429 and attempt==0:
                    try: retry=float(json.loads(e.read(50000))["parameters"]["retry_after"])
                    except Exception: retry=30
                    if 0<=retry<=60: time.sleep(retry+1); continue
                raise TelegramError(f"Telegram HTTP {e.code}") from None
            except (OSError,ValueError):
                raise TelegramError("Telegram connection failed; delivery uncertain") from None
    def fields(self):
        f={"chat_id":self.chat}
        if self.thread: f["message_thread_id"]=self.thread
        return f
    def message(self,text):
        return self._request("sendMessage",urllib.parse.urlencode({**self.fields(),"text":text}).encode(),
                             "application/x-www-form-urlencoded")
    def photo(self,path,caption):
        boundary="ts-"+uuid.uuid4().hex
        parts=[]
        for k,v in {**self.fields(),"caption":caption[:900]}.items():
            parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"chart.png\"\r\nContent-Type: image/png\r\n\r\n".encode()+Path(path).read_bytes()+b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        return self._request("sendPhoto",b"".join(parts),"multipart/form-data; boundary="+boundary)

def price(x): return f"{x:.10g}"
def caption(symbol,tf,e,b):
    rv="Hesaplanamadı" if e.rvol is None else f"{e.rvol:.2f}x"
    origin=f"İlk kırılım: {STAGES[e.breakout_stage]}\n" if e.breakout_stage else ""
    alternatives=sorted({NAMES[p.kind] for p in e.alternatives if p.kind!=e.pattern.kind})
    alt="Diğer olası yapı: "+", ".join(alternatives)+"\n" if alternatives else ""
    contacts={"BASIC":"Temas: 4 (temel yapı; sınırlı temas)\n",
              "MULTI":"Temas: 5+\n"}.get(e.pattern.contact_grade,"")
    return (f"{symbol} · {tf} | {NAMES[e.pattern.kind]}\n"
            f"{'🟢 Yukarı' if e.direction==1 else '🔴 Aşağı'} · {STAGES[e.stage]}\n"
            f"{origin}{contacts}{alt}"
            f"Kapanış: {price(e.price)} | Seviye: {price(e.level)}\n"
            f"Uzaklık (yönlü): {e.distance:+.2f} ATR | Hacim (20 mum): {rv}\n"
            f"Mum kapanışı: {utc(b.close_t[e.i]+1)[:16].replace('T',' ')} UTC\n"
            f"Formasyon: {utc(b.t[e.pattern.start])[:10]} → {utc(b.t[e.pattern.end])[:10]}\n"
            f"Pivot onayı: {utc(b.close_t[e.pattern.born]+1)[:16].replace('T',' ')} UTC\n"
            "Teknik gözlem — otomatik işlem emri değildir.")
