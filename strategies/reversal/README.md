# Pullback reversal

```sh
python lab.py reversal --cache
python lab.py reversal --symbols NSE:LAURUSLABS --min-dip 5 --max-dip 20
```

The CLI reports reversal evidence alongside the long-term assessment in `entry.csv` and `report.json`. It therefore requires 220 complete daily candles and uses the same calculation as `entry`. A universe scan charts qualifying technical reversal candidates. Passing `--symbols` charts each successfully assessed selection.

`detect_reversal(candles, min_dip=5, max_dip=20)` in [strategy.py](strategy.py) returns reversal evidence independently of the primary trend. The function accepts at least 21 complete daily candles with open, high, low, close and volume columns ordered by session date. RSI uses the entire supplied history, so pass the same candle history to reproduce the entry report.

## Choose instruments and benchmark

Use the guide with `python lab.py --guide` and choose **5 → 2** to set your own symbols, benchmark, or watchlist file.

```sh
# Compare selected banks with their sector index.
python lab.py reversal --symbols NSE:SBIN NSE:HDFCBANK --benchmark "NSE:NIFTY BANK"

# Scan the whole saved banking watchlist.
python lab.py reversal --config universes/banks.json
```

- **Instruments.** `--symbols` accepts space-separated Kite symbols. Quote an index with spaces, such as `"NSE:NIFTY 50"`. In the guide, separate symbols with commas. Leave the selection blank in the custom guide to scan the setup’s watchlist.
- **Watchlist.** Use `--config` for a file you’ll reuse. Copy [the banking setup](../../universes/banks.json) to get started. The scanner uses the individual members of its groups. The default watchlist is [universe.json](../../universe.json).
- **Benchmark.** `--benchmark` overrides the setup’s benchmark for one run. It changes the reported 40-session relative strength when comparable candles are available. The reversal and entry-zone rules use the instrument’s own prices and volume.
- **Date and data.** Use `--as-of YYYY-MM-DD` for an earlier cutoff or `--demo` to practice with made-up prices. For a single external instrument, use `--csv` and `--label`. The [CSV format](../../README.md#external-instruments-eg-sp-500) runs without Kite and reports only the instrument’s own technical setup.

Use `--min-dip` and `--max-dip` to test different pullback bounds. The defaults are 5% and 20%.

## Browse an interactive report

Run `python lab.py reversal --interactive` to see the overall trend and entry zones, then select **1. Review an instrument**. Pick a number or type part of a symbol, such as `MAHABANK`. The detail shows the moving averages, dip, breakout, momentum, volume, benchmark comparison, and entry-zone status.

## Read the overall trend

The terminal counts stocks above both moving averages in an intact uptrend, stocks at or below the 50-day within an intact uptrend, and stocks whose long-term uptrend is unconfirmed. Price at or below the 50-day is a sign of medium-term weakness in this summary. A stock can still be above a rising 200-day average.

For those weaker stocks, the summary shows the close and both averages, the pullback size, RSI, volume versus its recent average, the breakout level, and the 40-session return relative to the benchmark when available. It gives the same detail for a single-instrument review. In `entry.csv`, filter for `trend_intact = True` and `above_50 = False` to find this group. A move below the 50-day alone does not trigger a reversal or an entry zone.

## Method

**Objective:** Flag potential turning points in instruments the investor already wants to enter or accumulate. **Focus:** correction, breakout, momentum and volume. **Timeframe:** daily candles over the recent 5–20 sessions, with RSI14. **Output:** reversal classification and confirmation quality, without requiring an intact 200-SMA trend.

Detect reversals even below the 200 SMA. A reversal candidate is distinct from an intact primary trend.

| Core criterion | Current definition |
|---|---|
| Qualifying dip | 5–20% from the highest high of the prior 20 sessions to the lowest low of the prior 10, peak occurring before trough; current session excluded |
| Price confirmation | Latest close strictly above the high of the previous five sessions |
| Momentum confirmation | RSI14 > 50 and higher than three sessions earlier |
| Volume confirmation | Latest volume >= 1.2x mean of preceding 20 sessions, if volume is available |

A qualifying reversal requires the dip, price and RSI criteria. Volume grades the strength of the signal; unavailable volume is distinguished from insufficient volume. Hammer and bullish engulfing flags are supplemental information, never required. The report also includes the recent swing low as context. The 5-day breakout is a simple proxy, not a validated higher-high/higher-low or neckline detector.

| Reversal output | Meaning |
|---|---|
| Volume-confirmed dip reversal | Qualifying dip + price and RSI confirmation + volume |
| Dip reversal; volume unavailable | Same price/momentum setup but no meaningful volume data |
| Dip reversal; volume confirmation incomplete | Same setup but volume below threshold |
| Momentum breakout; no qualifying dip | Price + RSI confirmation without qualifying dip |
| Pullback; confirmation incomplete | Qualifying dip without both price and RSI conditions |
| No qualifying reversal | No defined setup |

These defaults are heuristic, not backtested. `--min-dip` and `--max-dip` adjust the 5–20% bounds. Large corrections outside the range or prolonged basing patterns may be missed.

## Illustrated reversal outcomes

These six examples use made-up daily candles and the default reversal rules. The upper chart shows the closes and the breakout level. The lower strip shows volume when available. The readout below each chart shows which checks passed.

### Volume-confirmed dip reversal

![Synthetic price rebounds above the breakout level after a qualifying dip, with RSI confirmation and volume at 1.5 times average](../../docs/images/reversal/volume-confirmed.png)

### Dip reversal with volume unavailable

![Synthetic price and momentum qualify for a reversal, with an empty volume panel because usable volume is missing](../../docs/images/reversal/volume-unavailable.png)

### Dip reversal with volume below the threshold

![Synthetic price and momentum qualify while latest volume falls below the dashed confirmation line](../../docs/images/reversal/volume-below-threshold.png)

### Momentum breakout without a qualifying dip

![Synthetic price breaks above the recent high with improving RSI after a dip smaller than five percent](../../docs/images/reversal/breakout-without-dip.png)

### Pullback awaiting confirmation

![Synthetic price has a qualifying dip and stays below its breakout level with weak RSI](../../docs/images/reversal/pullback-pending.png)

### No qualifying reversal

![Synthetic price moves sideways with a small dip and closes below the breakout level](../../docs/images/reversal/no-reversal.png)

The six labels describe the reversal checks. The moving-average and extension checks determine whether a qualifying reversal also gets a potential entry zone.

## How the reversal fits the trend

Read `reversal_signal` for the setup and its volume evidence. For each qualifying setup, `reversal_trend_context` describes how far the price has recovered.

| What the report says | What it means |
|---|---|
| Above both averages with a rising 200-day | The close is above both the 50-day and 200-day simple moving averages. The 200-day average is higher than it was 20 sessions ago. |
| Long-term trend intact, 50-day still to reclaim | The close is above a rising 200-day average and at or below the 50-day average. |
| Early reversal, long-term trend unconfirmed | The setup qualifies while price is at or below the 200-day average, or the 200-day average is flat or falling. |

To see the stricter shortlist, filter `entry.csv` for `reversal_trend_confirmed` set to true. Use `reclaimed_50_today` if you specifically want a fresh move above the 50-day. Review volume and extension separately. A stock can meet the moving-average rule even if volume is weak or price is already stretched.

## Potential entry zone

For a stock you’ve already researched, look for `entry_zone_low` and `entry_zone_high` in the report. The lab fills them in when the reversal meets the stricter trend rule and the close is at most 8% above the 20-day EMA with RSI at or below 75.

- The **lower edge** is the highest of the prior five-session high, the 50-day average and the 200-day average. This is the level to watch on a retest.
- The **upper edge** is the close of the session that triggered the reversal. It marks the price that was observed when the setup qualified.
- A later close below the lower edge calls for a fresh assessment. Check the original report’s candle date and use the chart to see how price behaves when it returns to the band. The recent swing low gives a separate reference for where the broader recovery could fail.

Volume confirmation is reported separately. The price band is a research reference for a potential retest. Its effectiveness has not been backtested.
