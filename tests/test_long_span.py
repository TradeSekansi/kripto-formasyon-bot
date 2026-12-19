import unittest
from unittest.mock import patch
from fixtures import series
from formasyon.binance import Binance
from formasyon.engine import scan
from formasyon.model import Config


def example(span):
    end = 80 + span
    return series([(0,120),(80,100),(580,110),(end,100),(end+5,109),(end+6,111)],
                  boost=[end+6])


class LongSpan(unittest.TestCase):
    def test_boundary(self):
        events = scan(example(1000))
        self.assertTrue(any(e.stage=="BREAK" and e.pattern.kind=="DB" and
                            e.pattern.end-e.pattern.start==1000 for e in events))
        self.assertFalse(scan(example(1001)))
        self.assertFalse(scan(example(1000), Config(max_span=500)))

    def test_two_pages(self):
        day = 86400000
        data = [[i*day,1,2,1,2,5,(i+1)*day-1,8] for i in range(2000)]
        api = Binance()
        with patch.object(api, "get", side_effect=[data[1000:],data[:1000]]) as get:
            bars = api.bars("BTCUSDT","1d",2000,2000*day+42)
            self.assertEqual(len(bars),2000)
            self.assertEqual(get.call_args_list[1].args[1]["endTime"],1000*day-1)
            self.assertEqual(get.call_args_list[0].args[1]["limit"],1000)
