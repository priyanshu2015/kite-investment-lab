import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import redirect_stdout
from datetime import date
from unittest.mock import patch

import numpy as np
import pandas as pd
from lab import parse_candles, rotation, stage, assess, ma_regime, indicators
from strategies.entry.strategy import print_entry_summary, print_reversal_summary, reversal_stage
from strategies.reversal.strategy import detect_reversal
from strategies.rotation.terminal import ANSI, terminal_rotation
from market_data import Data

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
        result = assess(d)
        self.assertEqual(result["status"], "Long-term trend not intact")
        self.assertIsNone(result["reversal_trend_context"])
        self.assertFalse(result["reversal_trend_confirmed"])
    def test_entry_reversal(self):
        c=np.r_[np.linspace(100,180,235), np.linspace(180,164,9), [165,166,167,168,169,174]]
        v=np.full(len(c),100.); v[-1]=150
        r=assess(fixture(c,v))
        self.assertEqual(r["status"],"Pullback reversal candidate")
        self.assertEqual(reversal_stage(r), "Structural recovery")
        self.assertTrue(r["volume_confirmation"])
        self.assertTrue(r["reversal_trend_confirmed"])
        self.assertEqual(r["reversal_trend_context"], "Above both averages with a rising 200-day")
        self.assertEqual(r["entry_zone_low"], max(r["prior_5day_high"], r["sma50"], r["sma200"]))
        self.assertEqual(r["entry_zone_high"], r["close"])
    def test_entry_no_volume(self):
        c=np.r_[np.linspace(100,180,235), np.linspace(180,164,9), [165,166,167,168,169,174]]
        r=assess(fixture(c,np.zeros(len(c))))
        self.assertEqual(r["status"],"Reversal candidate; volume unavailable")
        self.assertTrue(r["reversal_trend_confirmed"])
    def test_below_200_reversal(self):
        c=np.r_[np.linspace(200,145,235), np.linspace(145,134,9), [135,136,137,138,139,145]]
        v=np.full(len(c),100.); v[-1]=150
        r=assess(fixture(c,v))
        self.assertFalse(r["above_200"])
        self.assertEqual(reversal_stage(r), "Early recovery")
        self.assertFalse(r["reversal_trend_confirmed"])
        self.assertEqual(r["reversal_trend_context"], "Early reversal, long-term trend unconfirmed")
        self.assertIsNone(r["entry_zone_low"])
        self.assertIsNone(r["entry_zone_high"])
        self.assertTrue(r["technical_reversal_candidate"])
        self.assertEqual(r["status"],"Early recovery candidate; primary trend unconfirmed")
    def test_reversal_above_rising_200_but_below_50(self):
        close = np.r_[np.linspace(100, 180, 235), np.linspace(180, 158, 9),
                      [159, 160, 161, 162, 163, 169]]
        result = assess(fixture(close))
        self.assertTrue(result["technical_reversal_candidate"])
        self.assertTrue(result["trend_intact"])
        self.assertFalse(result["above_50"])
        self.assertFalse(result["reversal_trend_confirmed"])
        self.assertEqual(result["reversal_trend_context"],
                         "Long-term trend intact, 50-day still to reclaim")

    def test_selling_pressure_stage_does_not_create_entry_zone(self):
        close = np.r_[np.linspace(100, 180, 239), [179, 176, 173, 170, 167, 166, 167, 168, 169, 170, 171]]
        result = assess(fixture(close))
        self.assertTrue(result["qualifying_pullback"])
        self.assertTrue(result["selling_pressure_easing"])
        self.assertEqual(result["down_day_volume_change_pct"], -100)
        self.assertIsNone(result["entry_zone_low"])
        output = io.StringIO()
        with redirect_stdout(output):
            print_reversal_summary({"NSE:EXAMPLE": result}, color=True)
        self.assertIn("Selling pressure easing", ANSI.sub("", output.getvalue()))
        self.assertIn("Trend", output.getvalue())
        self.assertIn("Down-day volume fell 100%", output.getvalue())

    def test_extended_reversal_has_no_entry_zone(self):
        close = np.r_[np.linspace(100, 180, 235), np.linspace(180, 164, 9),
                      [165, 166, 167, 168, 169, 200]]
        result = assess(fixture(close))
        self.assertTrue(result["reversal_trend_confirmed"])
        self.assertTrue(result["extended"])
        self.assertIsNone(result["entry_zone_low"])
        self.assertIsNone(result["entry_zone_high"])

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
    def test_data_loads_kite_resolve_matches(self):
        matches = {"matches": [
            {"exchange": "NSE", "tradingsymbol": "INFY", "instrument_token": 408065},
        ]}
        candles = {"candles": [["2025-11-28T09:15:00+0530", 10, 12, 9, 11, 100]]}
        with tempfile.TemporaryDirectory() as output, \
                patch("market_data.kite", side_effect=[matches, candles]) as kite, \
                patch("market_data.time.sleep"):
            frame = Data(date(2025, 11, 28), False, False, Path(output)).get("NSE:INFY")
        self.assertEqual(frame.close.iloc[-1], 11)
        self.assertIn("408065", kite.call_args.args)

    def test_reversal_matches_entry_evidence(self):
        close = np.r_[np.linspace(100, 180, 235), np.linspace(180, 164, 9),
                      [165, 166, 167, 168, 169, 174]]
        candles = fixture(close)
        evidence = detect_reversal(candles)
        self.assertTrue(evidence["technical_reversal_candidate"])
        entry = assess(candles)
        self.assertEqual(evidence, {key: entry[key] for key in evidence})

    def test_combined_demo_keeps_both_strategy_reports(self):
        with tempfile.TemporaryDirectory() as output:
            result = subprocess.run(
                [sys.executable, str(Path(__file__).with_name("lab.py")),
                 "all", "--trail", "--demo", "--as-of", "2025-11-28",
                 "--symbols", "NSE:INFY", "--output", output],
                check=True, capture_output=True, text=True,
            )
            run = Path(result.stdout.splitlines()[0])
            report = json.loads((run / "report.json").read_text())
            self.assertEqual(report["source"], "DEMO synthetic")
            self.assertEqual(len(report["rotation"]), 19)
            self.assertIn("Dots trace the past 20 trading sessions.", result.stdout)
            self.assertIn("Nifty Smallcap 250", report["rotation"])
            self.assertEqual(report["rotation"]["Nifty Capital Markets"]["members"],
                             ["NSE:NIFTY CAPITAL MKT"])
            self.assertIn("Nifty200 Momentum 30", report["rotation"])
            self.assertEqual(report["benchmark"], "NSE:NIFTY 500")
            self.assertIn("previous_session_stage", report["rotation"]["Nifty 50"])
            self.assertEqual(list(report["entry"]), ["NSE:INFY"])
            self.assertIn("reversal_trend_confirmed", report["entry"]["NSE:INFY"])
            self.assertIn("entry_zone_low", report["entry"]["NSE:INFY"])
            self.assertIn("reversal_trend_context", (run / "entry.csv").read_text().splitlines()[0])
            self.assertTrue((run / "rotation.png").is_file())
            self.assertTrue((run / "NSE_INFY.png").is_file())

    def test_entry_summary_explains_zone_with_low_volume(self):
        close = np.r_[np.linspace(100, 180, 235), np.linspace(180, 164, 9),
                      [165, 166, 167, 168, 169, 174]]
        result = assess(fixture(close))
        output = io.StringIO()
        with redirect_stdout(output):
            print_entry_summary({"NSE:EXAMPLE": result})
        self.assertIn("Watch zone", output.getvalue())
        self.assertIn("NSE:EXAMPLE", output.getvalue())
        self.assertIn("(needs 1.2×)", output.getvalue())

    def test_entry_summary_shows_medium_term_weakness_even_without_a_reversal(self):
        close = np.r_[np.linspace(100, 180, 249), 155]
        result = assess(fixture(close))
        self.assertTrue(result["trend_intact"])
        self.assertFalse(result["above_50"])
        self.assertFalse(result["qualifying_pullback"])
        self.assertEqual(result["status"], "Long-term uptrend intact, close at or below 50-day SMA")
        output = io.StringIO()
        with redirect_stdout(output):
            print_entry_summary({"NSE:EXAMPLE": result})
        summary = output.getvalue()
        self.assertIn("1 at or below the 50-day", summary)
        self.assertIn("Below or at the 50-day, above a rising 200-day", summary)
        self.assertIn("NSE:EXAMPLE | No qualifying reversal", summary)
        self.assertIn("Close 155.00", summary)
        self.assertNotIn("momentum check pending", summary)
        self.assertIn("No qualifying reversal", summary)

    def test_entry_summary_lists_a_weak_pullback_once(self):
        close = np.r_[np.linspace(100, 180, 249), 155]
        result = assess(fixture(close))
        pending = dict(result, qualifying_pullback=True, breakout=False, rsi_confirmation=False)
        output = io.StringIO()
        with redirect_stdout(output):
            print_entry_summary({"NSE:PENDING": pending, "NSE:WEAK": result})
        summary = output.getvalue()
        self.assertEqual(summary.count("NSE:PENDING"), 1)
        self.assertIn("NSE:PENDING | Waiting for a close above", summary)
        self.assertIn("NSE:WEAK | Close 155.00", summary)

    def test_terminal_rotation_displays_stage_change(self):
        history = pd.DataFrame({"rs": [3.0] * 19 + [0.86, -0.59],
                                "mom": [7.0] * 19 + [9.86, 9.17]})
        chart = terminal_rotation({"Defence electronics": history}, 40, 10)
        self.assertIn("40-session relative return", chart)
        self.assertIn("Defence electronics  Leading → Improving", chart)
        self.assertNotIn("\x1b[", chart)
        wide = terminal_rotation({"Defence electronics": history}, 40, 10,
                                 columns=120, color=True, trails=True)
        self.assertIn("\x1b[", wide)
        header = ANSI.sub("", wide).splitlines()[0]
        self.assertIn("ROTATION MAP", header)
        self.assertIn("LATEST SESSION", header)

    def test_compare_rotates_individual_indices_and_keeps_entry_selection(self):
        with tempfile.TemporaryDirectory() as output:
            lab = Path(__file__).with_name("lab.py")
            result = subprocess.run(
                [sys.executable, str(lab), "rotation", "entry", "--demo",
                 "--as-of", "2025-11-28", "--config", str(lab.parent / "universes/banks.json"),
                 "--compare", "NSE:NIFTY BANK", "NSE:NIFTY IT", "--benchmark", "NSE:NIFTY 50",
                 "--symbols", "NSE:SBIN", "--terminal-chart", "--color", "always",
                 "--output", output],
                check=True, capture_output=True, text=True,
            )
            run = Path(result.stdout.splitlines()[0])
            report = json.loads((run / "report.json").read_text())
            self.assertEqual(report["benchmark"], "NSE:NIFTY 50")
            self.assertEqual(list(report["entry"]), ["NSE:SBIN"])
            self.assertIn("ROTATION MAP", result.stdout)
            self.assertIn("NSE:NIFTY IT", result.stdout)
            self.assertIn("NSE:NIFTY BANK", result.stdout)
            self.assertNotIn("Dots trace", result.stdout)
            self.assertIn("\x1b[", result.stdout)
            self.assertEqual({name: row["members"] for name, row in report["rotation"].items()},
                             {"NSE:NIFTY BANK": ["NSE:NIFTY BANK"], "NSE:NIFTY IT": ["NSE:NIFTY IT"]})


    def test_focus_expands_members_unless_basket_is_requested(self):
        with tempfile.TemporaryDirectory() as output:
            lab = Path(__file__).with_name("lab.py")
            command = [
                sys.executable, str(lab), "rotation", "--demo",
                "--config", str(lab.parent / "universe.json"),
                "--focus", "defence electronics", "--output", output,
            ]
            basket = subprocess.run([*command, "--basket"], check=True, capture_output=True, text=True)
            basket_run = Path(basket.stdout.splitlines()[0])
            basket_report = json.loads((basket_run / "report.json").read_text())
            self.assertEqual(list(basket_report["rotation"]), ["Defence electronics"])
            self.assertIn("Defence electronics  |  NSE:CENTUM, NSE:AXISCADES", basket.stdout)

            individual = subprocess.run(
                command, check=True, capture_output=True, text=True,
            )
            run = Path(individual.stdout.splitlines()[0])
            report = json.loads((run / "report.json").read_text())
            self.assertEqual(list(report["rotation"]), ["NSE:CENTUM", "NSE:AXISCADES"])
            self.assertIn("Dots trace the past 20 trading sessions.", individual.stdout)
            self.assertEqual(report["benchmark"], "NSE:NIFTY 500")
            self.assertTrue((run / "rotation.png").is_file())


    def test_direct_reports_without_menus(self):
        with tempfile.TemporaryDirectory() as output:
            lab = Path(__file__).with_name("lab.py")
            for strategy, heading in (
                ("entry", "ENTRY | MEDIUM- AND LONG-TERM VIEW"),
                ("reversal", "REVERSAL | RECOVERY STAGES"),
            ):
                with self.subTest(strategy=strategy):
                    result = subprocess.run(
                        [sys.executable, str(lab), strategy, "--symbols", "NSE:INFY",
                         "--demo", "--interactive", "--output", output],
                        stdin=subprocess.DEVNULL, check=True, capture_output=True, text=True,
                    )
                    self.assertIn(heading, result.stdout)
                    self.assertNotIn("Choose an option", result.stdout)
                    self.assertIn("Momentum" if strategy == "reversal" else "40 sessions", result.stdout)


if __name__=="__main__": unittest.main()
