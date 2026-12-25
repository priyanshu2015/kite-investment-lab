# Long-term entry assessment

```sh
python lab.py entry --symbols NSE:LAURUSLABS NSE:INFY
python lab.py entry --csv /path/to/ohlcv.csv --label EXTERNAL
```

Use at least 220 complete daily candles. The runner writes `entry.csv` and a chart per successfully assessed instrument. `assess(candles, benchmark=None, min_dip=5, max_dip=20)` in [strategy.py](strategy.py) combines the trend assessment with evidence from the [reversal strategy](../reversal/README.md).

## Choose instruments and benchmark

Use the guide with `python lab.py --guide` and choose **5 → 3** to set your own symbols, benchmark, or watchlist file.

```sh
# Compare selected banks with their sector index.
python lab.py entry --symbols NSE:SBIN NSE:HDFCBANK --benchmark "NSE:NIFTY BANK"

# Scan the whole saved banking watchlist.
python lab.py entry --config universes/banks.json
```

- **Instruments.** `--symbols` accepts space-separated Kite symbols. Quote an index with spaces, such as `"NSE:NIFTY 50"`. In the guide, separate symbols with commas. Leave the selection blank in the custom guide to scan the setup’s watchlist.
- **Watchlist.** Use `--config` for a file you’ll reuse. Copy [the banking setup](../../universes/banks.json) to get started. The scanner uses the individual members of its groups. The default watchlist is [universe.json](../../universe.json).
- **Benchmark.** `--benchmark` overrides the setup’s benchmark for one run. It changes the reported 40-session relative strength when comparable candles are available. The reversal and entry-zone rules use the instrument’s own prices and volume.
- **Date and data.** Use `--as-of YYYY-MM-DD` for an earlier cutoff or `--demo` to practice with made-up prices. For a single external instrument, use `--csv` and `--label`. The [CSV format](../../README.md#external-instruments-eg-sp-500) runs without Kite and reports only the instrument’s own technical setup.

To explore individual scan results, run `python lab.py entry --interactive` and choose **1. Review an instrument**.

## Read the overall trend

The terminal counts stocks above both moving averages in an intact uptrend, stocks at or below the 50-day within an intact uptrend, and stocks whose long-term uptrend is unconfirmed. Price at or below the 50-day is a sign of medium-term weakness in this summary. A stock can still be above a rising 200-day average.

For those weaker stocks, the summary shows the close and both averages, the pullback size, RSI, volume versus its recent average, the breakout level, and the 40-session return relative to the benchmark when available. It gives the same detail for a single-instrument review. In `entry.csv`, filter for `trend_intact = True` and `above_50 = False` to find this group. A move below the 50-day alone does not trigger a reversal or an entry zone.

## Method

**Objective:** Assess whether a selected instrument is technically healthy, recovering or deteriorating, and whether an entry setup is early, stronger or extended. **Focus:** primary/medium-term trend and reversal context. **Timeframe:** daily candles, primarily 50 and 200 sessions, with shorter timing indicators. **Output:** overall technical status and supporting evidence.

This is the broader technical picture, independent of whether the latest session fulfills a reversal setup.

| Core indicator | Implemented definition |
|---|---|
| 200-day SMA | Primary trend; intact when close is above it and it is rising |
| 50-day SMA | Medium-term recovery and support/resistance context |
| MA direction | Each SMA compared with its value 20 trading sessions ago; strictly higher means rising, otherwise not rising (flat and down are not separated yet) |
| MA reclaim | Latest close above the relevant SMA after prior close was at or below it |
| Golden/death cross | 50 SMA crosses above/below 200 SMA; report type, date and sessions since most recent observed event |
| Relative strength | 40-session relative performance, when a comparable benchmark is available |
| Extension | Price > 8% above 20 EMA or RSI14 > 75 flags potential extension |
| Pullback and reversal | See the [reversal criteria](../reversal/README.md) |

| Price location | Technical context (not a trading instruction) |
|---|---|
| Above 50 and 200 SMA | Stronger structure, especially if averages are rising |
| Above 200 but below 50 SMA | Potential pullback within primary trend if the 200 SMA is rising |
| Above 50 but below 200 SMA | Early recovery; primary trend is not established by this alone |
| Below both | Weak long-term context; a price reversal can still occur |

Golden/death crosses describe the relationship between the averages, not a price crossing an average. They lag price action. A positive or negative alignment is not necessarily a recent cross; no observed cross is recorded as null. Do not treat either cross as a mandatory condition for a reversal.

## Status priority

The overall `status` field uses explicit priority: extension first; then early recovery when primary trend is unconfirmed and a qualifying reversal exists; recovery watch if price is above at least one MA; trend failure otherwise; then volume-confirmed/volume-unavailable reversal in an intact trend; incomplete pullback; otherwise intact trend without a qualifying dip. Consult `reversal_signal` independently because the overall status describes trend context and can mask the reversal label.

For a qualifying reversal, `reversal_trend_context` explains whether it occurred above both averages, inside an intact long-term trend with the 50-day still to reclaim, or while the long-term trend was unconfirmed. See the [reversal guide](../reversal/README.md#how-the-reversal-fits-the-trend) for the stricter spreadsheet filter and potential entry zone.
