import unittest
from types import SimpleNamespace
from formasyon.card import details, price, stamp, title, STYLES
from formasyon.model import STAGES


class CardTests(unittest.TestCase):
    def test_near(self):
        e=SimpleNamespace(direction=1,price=2.263,level=2.283428571,stage="NEAR")
        self.assertEqual(details(e),("Direnç","Dirence %0,90 kaldı"))
        self.assertEqual(price(e.price),"2,2630")
        self.assertEqual(price(e.level),"2,2834")
        self.assertNotEqual(price(.000000014),"0,00")

    def test_all_stages(self):
        self.assertEqual(set(STAGES),set(STYLES))
        for stage in STAGES:
            e=SimpleNamespace(direction=-1,price=98,level=100,stage=stage,
                              pattern=SimpleNamespace(kind="DT"),breakout_stage=None)
            msg=title("TESTUSDT","1d",e)
            self.assertEqual(len(msg.splitlines()),2)
            self.assertNotRegex(msg.lower(),r"hacim|tradingview|http|atr|pivot")
            self.assertIn(STAGES[stage],msg)
            if stage=="BREAK":
                self.assertEqual(details(e),("Destek","Seviyenin %2,00 altında"))

    def test_turkish_time(self):
        self.assertEqual(stamp(0),"1 Oca 1970  ·  03.00 TSİ")

    def test_card_volume(self):
        from formasyon.card import volume_text
        self.assertEqual(volume_text(.57), "0,57× ortalama")
        self.assertEqual(volume_text(2.4), "2,40× ortalama")
        self.assertEqual(volume_text(None), "Veri yok")
        self.assertEqual(volume_text(0), "0,00× ortalama")
