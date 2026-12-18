"""One real photo message on explicitly authorized test branch."""
from pathlib import Path
from tempfile import TemporaryDirectory
from formasyon.engine import scan
from formasyon.model import Config
from formasyon.chart import draw
from formasyon.telegram import Telegram,caption
from fixtures import examples

def main():
    kind,b,d=next(x for x in examples() if x[0]=="ASC_TRI")
    e=next(e for e in scan(b,Config()) if e.pattern.kind==kind and e.stage=="BREAK")
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"telegram_test.png"
        draw(path,"TEST • SENTETİK","1d",e,b)
        text="🧪 V2.2.1 BAĞLANTI TESTİ — SENTETİK VERİ, GERÇEK SİNYAL DEĞİL.\n\n"+caption("TESTUSDT","1d",e,b)
        response=Telegram.from_env().photo(path,text)
        if not isinstance(response.get("message_id"),int) or not response.get("photo"):
            raise RuntimeError("Telegram fotoğraf teslimi doğrulanamadı")
        print("Telegram grafik + formasyon şeması mesajını kabul etti.")
        print("Telegram message_id:",response["message_id"])
if __name__=="__main__":
    main()
