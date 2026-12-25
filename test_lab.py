import unittest
import numpy as np
import pandas as pd
from lab import parse_candles, rotation, stage, assess, ma_regime, indicators

def fixture(close, volume=None):
    c=np.asarray(close,dtype=float)
    return pd.DataFrame({"open":c,"high":c*1.001,"low":c*.999,"close":c,"volume":np.full(len(c),100.) if volume is None else volume},index=pd.bdate_range("2025-01-01",periods=len(c)))

class LabTests(unittest.TestCase):
    def test_parse(self):
        d=parse_candles({"candles":[["2026-01-02T09:15:00+0530",10,12,9,11,100]]})
        self.assertEqual(d.index[0].day,2)
        self.assertEqual(d.close.iloc[0],11)
    def test_invalid(self):
        with self.assertRaises(ValueError):
            parse_candles([["2026-01-02T09:15:00+0530",10,8,9,11,100]])
    def test_rotation(self):
        f={"b":fixture(np.ones(100)*100),"s":fixture(100*1.002**np.arange(100))}
        h,e=rotation(f,"b",{"up":["s"],"missing":["x"]})
        self.assertAlmostEqual(h["up"].rs.iloc[-1],(1.002**40-1)*100)
        self.assertEqual(stage(*h["up"].iloc[-1]),"Leading")
        self.assertIn("missing",e)
    def test_rotation_reject_gap(self):
        b=fixture(np.ones(100)*100)
        stock=b.drop(b.index[-3])
        h,e=rotation({"b":b,"s":stock},"b",{"s":["s"]})
        self.assertFalse(h)
        self.assertIn("s",e)
    def test_entry_trend_failure(self):
        d=fixture(np.linspace(200,100,250))
        self.assertEqual(assess(d)["status"],"Long-term trend not intact")
    def test_entry_reversal(self):
        c=np.r_[np.linspace(100,180,235), np.linspace(180,164,9), [165,166,167,168,169,174]]
        v=np.full(len(c),100.); v[-1]=150
        r=assess(fixture(c,v))
        self.assertEqual(r["status"],"Pullback reversal candidate")
        self.assertTrue(r["volume_confirmation"])
    def test_entry_no_volume(self):
        c=np.r_[np.linspace(100,180,235), np.linspace(180,164,9), [165,166,167,168,169,174]]
        r=assess(fixture(c,np.zeros(len(c))))
        self.assertEqual(r["status"],"Reversal candidate; volume unavailable")
    def test_below_200_reversal(self):
        c=np.r_[np.linspace(200,145,235), np.linspace(145,134,9), [135,136,137,138,139,145]]
        v=np.full(len(c),100.); v[-1]=150
        r=assess(fixture(c,v))
        self.assertFalse(r["above_200"])
        self.assertTrue(r["technical_reversal_candidate"])
        self.assertEqual(r["status"],"Early recovery candidate; primary trend unconfirmed")
    def test_crosses(self):
        dates=pd.bdate_range("2025-01-01",periods=25)
        c=pd.Series(110.,index=dates)
        a=pd.DataFrame({"sma50":[101.]*23+[99.,101.],"sma200":100.},index=dates)
        self.assertEqual(ma_regime(c,a)["latest_observed_cross"]["type"],"Golden cross")
        a.loc[dates[-1],"sma50"]=98.
        self.assertEqual(ma_regime(c,a)["latest_observed_cross"]["type"],"Death cross")
    def test_between_averages(self):
        dates=pd.bdate_range("2025-01-01",periods=25)
        c=pd.Series(95.,index=dates)
        a=pd.DataFrame({"sma50":90.,"sma200":100.},index=dates)
        r=ma_regime(c,a)
        self.assertEqual(r["ma_regime"],"Above 50 / below or at 200")
        self.assertIsNone(r["latest_observed_cross"])
    def test_short(self):
        with self.assertRaises(ValueError): assess(fixture(np.ones(100)))
if __name__=="__main__": unittest.main()
