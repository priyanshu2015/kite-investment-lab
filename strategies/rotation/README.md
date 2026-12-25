# Sector rotation

Use rotation to see which parts of the market are gaining or losing strength compared with a benchmark.

## Choose what to compare

| Goal | How to run it |
|---|---|
| See market, sector, and strategy indices | Run `python lab.py rotation --terminal-chart`. The [default setup](../../universes/market-overview.json) compares 19 indices against Nifty 500. |
| See broad-market indices only | Add `--config universes/broad-market.json` for the [broad-market setup](../../universes/broad-market.json). |
| Use your saved sectors or stocks | Add `--config universe.json` for [your custom universe](../../universe.json), or pass another saved file such as [the banking setup](../../universes/banks.json). |
| Pick individual instruments for one run | Use `--compare` with stocks or indices. Add `--trail` for their history. |
| Change the benchmark for one run | Add `--benchmark "NSE:NIFTY 50"`. If the benchmark is also among your selected trails, its relative return is zero on both axes. |

```sh
# Custom themes against Nifty 50, with a chart in the terminal.
python lab.py rotation --config universe.json --benchmark "NSE:NIFTY 50" --terminal-chart

# Two sector indices and one stock on separate trails.
python lab.py rotation --compare "NSE:NIFTY BANK" "NSE:NIFTY IT" NSE:INFY \
  --benchmark "NSE:NIFTY 50" --trail
```

With the guide, choose **5 → 1**. Enter a saved file, or press Enter for the default market overview. Enter comma-separated symbols for a one-off comparison, or press Enter to use the groups from the setup. The benchmark prompt lets you override the saved value.

The default overview includes four broad-market indices, nine sector and theme indices including Nifty Capital Markets, and six strategy indices. Nifty 500 appears as the benchmark in the dashboard header and serves as zero on both axes.

## Save a mixed universe

Copy [the banking setup](../../universes/banks.json) and edit its `benchmark` and `sectors`. Each named group gets one trail. A group can be a single sector index, one stock, or a basket with several symbols. For example, save this as `universes/my-rotation.json`.

```json
{
  "benchmark": "NSE:NIFTY 50",
  "sectors": {
    "Banking index": ["NSE:NIFTY BANK"],
    "Infosys": ["NSE:INFY"],
    "Private bank basket": ["NSE:HDFCBANK", "NSE:ICICIBANK"]
  }
}
```

Run it with `python lab.py rotation --config universes/my-rotation.json --terminal-chart`. Edit the saved `benchmark` to change the default for future runs. Every member of a basket needs enough data on matching dates. Check `rotation_errors` and `data_errors` in `report.json` if a group is missing.

## Read the chart and report

Run `python lab.py rotation --interactive` and choose **2. Review a rotation group and its trail** to inspect its current quadrant, members, and 20-session trail.

Rotation saves `rotation.csv` and `rotation.png` when at least one group succeeds. The guide opens a terminal dashboard automatically. From the command line, use `--terminal-chart`.

The map and table use the same four quadrant colors. Match a letter or number on the map with its row in the table. The two columns show relative return over the long and short lookbacks. The movement list shows what changed since the previous session. The table appears beside the chart in a wide terminal and below it in a narrow one.

Use `--terminal-chart` for the latest positions. Use `--trail` to open the dashboard with a 20-session trail for every rotation series, drawn in five-session steps. It works with the default setup, a custom universe, a one-off `--compare` list, and combined runs such as `all`.

```sh
# Trails for the default overview.
python lab.py rotation --trail

# Trails for the custom universe plus a reversal scan.
python lab.py all --config universe.json --trail
```

Use `--focus` to select one or more groups and show separate trails for their instruments. Add `--basket` to show the group’s combined trail instead. The PNG, CSV and JSON reflect the chosen rotation selection. The benchmark comes from the same setup or the `--benchmark` override.

```sh
# Individual trails for the stocks in Defence electronics.
python lab.py rotation --config universe.json --focus "Defence electronics"

# One combined trail for Defence electronics.
python lab.py rotation --config universe.json --focus "Defence electronics" --basket
```

Colors appear automatically in a color terminal. Use `--color never` for plain text or `--color always` to keep colors when piping the output. The saved PNG shows every trail, and the CSV includes each group’s quadrant five sessions ago.

Use `--long` and `--short` to set the chart lookbacks. The defaults are 40 and 10 trading sessions. Use `--as-of YYYY-MM-DD` for an earlier cutoff or `--demo` to try the workflow with made-up prices.

The importable function is `rotation(frames, benchmark, sectors, long=40, short=10)` in [strategy.py](strategy.py). It returns relative-performance histories and group-level errors.

## Method

**Objective:** Identify where relative market strength is moving among themes the investor already tracks. **Focus:** broad market context, not an individual entry signal. **Timeframe:** daily closes over 40 and 10 trading sessions. **Output:** sector rotation graph and quadrant classification.

Default benchmark: **Nifty 500 (`NSE:NIFTY 500`)**.
Relative strength here means relative price performance, not RSI.

For asset/basket price index P and benchmark B:

`RS_n = 100 * ((P_today / B_today) / (P_n_sessions_ago / B_n_sessions_ago) - 1)`

- X = RS over 40 sessions (approximately 8 weeks).
- Y = RS over 10 sessions (approximately 2 weeks). This measures short-window relative return, not acceleration of a normalized RRG indicator.
- Baskets compound equally weighted daily constituent price returns; the graph displays five-session steps across the last 20 sessions.
- Positive relative returns can occur even if both the instrument and benchmark decline.

| Quadrant | 40-session RS | 10-session RS |
|---|---:|---:|
| Leading | >= 0 | >= 0 |
| Weakening | >= 0 | < 0 |
| Lagging | < 0 | < 0 |
| Improving | < 0 | >= 0 |

The rotation graph is a custom relative-return chart, not proprietary normalized RRG. A quadrant alone is not an entry signal.

Benchmark choice depends on the question:

| Instrument or comparison | Relevant benchmark |
|---|---|
| Indian stocks / thematic baskets vs broad market | Nifty 500 (default) |
| Indian banking stock vs its industry | Nifty Bank |
| Indian small-cap stock vs peers | Nifty Smallcap 250 |
| US single stocks vs broad market | S&P 500 |
| S&P 500 vs global equities | A global index, e.g. MSCI World, on comparable currency/return bases; optional, not needed for absolute trend assessment |

Rotation uses one benchmark for all groups in a run. Run it twice with different benchmarks if you want to compare results. Price returns exclude dividends unless adjusted source data is supplied.
