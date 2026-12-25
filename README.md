# Kite Investment Lab

Kite Investment Lab is a reusable repository for running investment research strategies with Kite CLI. Ask Codex or Claude Code to write and test a custom strategy in the [strategies folder](strategies/) when you need a new check. Run the same script whenever the task comes up so repeated scans apply the same rules.

## Who this is for

This is for long-term investors who already have a list of stocks or themes they follow. It helps you see where strength is changing, whether a stock is starting to recover after a drop, and how that recovery fits into its longer-term trend.

Use the results to decide what deserves a closer look. You still make the investment decision based on the business, its price, and how much exposure you already have. The lab reads market data and saves research files.

For the business and valuation review, see [Setting up Zerodha Kite CLI and Codex for investment research](https://priyanshu.one/blog/zerodha-kite-cli-codex-investing/). It explains how the research skill and the lab fit together. For the sources used to research businesses and valuations, see [Data sources I tell AI to prioritise for stock research](https://priyanshu.one/blog/ai-stock-research-data-sources/).

## Start here

If you already set up Python for this project, open a terminal in the project folder and run:

```sh
source .venv/bin/activate
python lab.py --guide
```

The guide asks what you want to look at and which data to use. Press Enter at both prompts for a market rotation chart and watchlist overview using made-up prices. You can try it without signing in to Kite. Choose historical market data when you want to use your Kite session. Choose **5. Set up a custom run** to pick your own symbols, sector groups, or benchmark. See the [quick reference](#customize-a-run) for the equivalent commands.

In an interactive terminal, the guide opens a report menu after the run. Pick an instrument or rotation group to see its details, review data issues, or find the saved files. To open the same menu from a direct command, add `--interactive`.

```sh
python lab.py reversal --interactive
python lab.py all --demo --interactive
```

The first line of the results shows the path to your run folder. Entry and reversal runs show the overall trend picture before the potential entry zones. The summary calls out stocks at or below the 50-day average even when their long-term trend is intact. The terminal shows the watch zone or the main check still missing. Use the saved reports to see indicator values and benchmark comparisons. Open a CSV in Excel or Sheets to browse the numbers, or open a PNG to see the chart. The JSON file contains the full results and any data warnings.

### Rotation dashboard

![Terminal rotation dashboard showing the four quadrants, relative returns, and changes since the prior session](docs/images/rotation-dashboard.png)

Default market rotation against Nifty 500 using Kite historical data for December 24, 2026. Run `python lab.py rotation --terminal-chart` to open this view.

## Install on macOS / Linux

Review the official release instructions at https://github.com/zerodha/kite-cli/ before installing. The official installer is:
```sh
curl -fsSL https://raw.githubusercontent.com/zerodha/kite-cli/main/scripts/install.sh | sh
kite --version
kite auth login
kite doctor
```
Login in your own terminal. Never paste passwords or TOTP into an AI agent. Sessions expire around 06:00 IST the following morning. If Kite is not found, follow the installer PATH guidance and reopen the terminal.

Install Python 3.10+ and a coding agent, e.g. Codex or Claude Code. In the extracted project:
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m unittest -v
python lab.py all --demo --symbols NSE:LAURUSLABS NSE:INFY
```

The repo includes the official [Kite skill](.agents/skills/kite/SKILL.md) for reading holdings, quotes, and historical prices through Kite CLI. Open Codex or a compatible coding agent from the project folder and ask it to use the Kite skill.

Kite itself is not a conversational AI. Your coding agent is the prompt interface; it invokes Kite and Python tools on the machine. Run it from the correct working directory with access to the existing session; do not grant unrestricted shell permissions. The strategy works without an AI after setup.

## Choose or combine strategies

Use the guide for common tasks or run the commands below to choose your own combination, symbols, and date.

| Research question | Strategy | Where to look |
|---|---|---|
| Which parts of the market are gaining relative strength? | [Rotation](strategies/rotation/README.md) | `rotation.csv`, `rotation.png` |
| Which watchlist names are recovering from a pullback? | [Reversal](strategies/reversal/README.md) | `reversal_signal` and `reversal_trend_context` in `entry.csv` |
| What is the trend and setup for a stock I already follow? | [Entry](strategies/entry/README.md) | `status`, trend and reversal evidence in `entry.csv` and the symbol chart |

```sh
# Try the combined workflow with synthetic data.
python lab.py rotation entry --demo --symbols NSE:LAURUSLABS NSE:INFY

# Compare market, sector, and strategy indices and scan the custom watchlist.
python lab.py rotation reversal --cache

# Review one instrument against a chosen benchmark.
python lab.py entry --symbols NSE:INFY --benchmark "NSE:NIFTY 500"
```

Put strategy names before the options. `all` is shorthand for `rotation reversal`. Entry and reversal share one calculation per symbol when you select both.

For a **watchlist review**, use `rotation reversal --config universe.json` to see your themes and their stocks in the same run. The rotation output notes changes since the prior trading session. The report also includes the quadrant from five sessions ago.

For a **known instrument**, start with the entry assessment. Read `status` for the overall technical picture and `reversal_signal` for timing evidence. An early recovery below the 200-day SMA can qualify as a reversal while the primary trend remains unconfirmed.

For a **watchlist you’ve already researched**, look for rows in `entry.csv` with an `entry_zone_low` and `entry_zone_high`. The lab marks this price band when a reversal closes above both moving averages, the 200-day average is rising, and the move passes the existing extension check. If price comes back into the band, watch whether it holds above the lower edge. Use `reversal_trend_context` to follow earlier recoveries that haven’t reached this stage.

## Customize a run

In the guide, choose **5. Set up a custom run**, then pick a strategy. Enter comma-separated symbols or a saved setup file. Press Enter to keep a default.

| Applies to | Flags | What they control |
|---|---|---|
| Any strategy | `--config`, `--benchmark` | Choose a saved setup or override its benchmark for one run. CSV input uses the instrument’s own data. |
| Any strategy | `--demo`, `--as-of`, `--cache`, `--output` | Pick demo data, a cutoff date, cached Kite data, or where reports are saved. |
| Any strategy | `--interactive` | Browse the completed report, instrument details, rotation trails, and data issues. |
| Rotation | `--compare`, `--long`, `--short` | Choose individual instruments or change the relative-return lookbacks. |
| Rotation | `--terminal-chart`, `--trail`, `--color` | Show the latest positions or 20-session trails. Use `--color never` for plain text. |
| Rotation | `--focus`, `--basket` | Focus on a named group’s instruments. Add `--basket` to see the group’s combined trail. |
| Entry and reversal | `--symbols`, `--min-dip`, `--max-dip` | Choose instruments or change the pullback bounds. |
| Entry and reversal | `--csv`, `--label` | Analyze a supplied OHLCV file and choose its report label. |

Use rotation flags with any command that includes `rotation`, including `all`. In a combined run, `--trail` and `--focus` control the rotation part, while `--symbols` controls the entry or reversal scan.

By default, rotation compares 19 [market, sector, and strategy indices](universes/market-overview.json), against Nifty 500. Use `--config universes/broad-market.json` for the [broad-market-only setup](universes/broad-market.json). Entry and reversal use [your custom watchlist](universe.json). A [saved setup](universes/banks.json) can mix sector indices, individual stocks and equal-weight baskets. Its `benchmark` field sets the default for that setup, and `--benchmark` overrides it for one run.

See the [rotation guide](strategies/rotation/README.md#choose-what-to-compare) for chart examples and a mixed setup, or the [entry](strategies/entry/README.md#choose-instruments-and-benchmark) and [reversal guides](strategies/reversal/README.md#choose-instruments-and-benchmark) for watchlist examples.

## Data and reports

- Edit `universe.json` to change your custom themes and watchlist, or pass `--config /path/to/universe.json`. Verify exact symbols with `kite --json market search QUERY`. The sample baskets are illustrative, with intentional overlaps.
- Set an earlier cutoff with `--as-of YYYY-MM-DD`. The default cutoff is yesterday in India. Check the actual latest candle date, which can be earlier due to holidays.
- Each run writes a dated directory under `output/` with `report.json` and available CSVs and charts. Combined runs share one candle load per symbol and one report. Check `source`, `data_errors` and `rotation_errors` before using the results.
- Use `--cache` to reuse candles for the same cutoff date. Raw candles live under `output/cache/`. Follow your exchange and broker’s terms for their use. Use `--demo` for synthetic data that never contacts Kite.

## Phased accumulation research

The research process should distinguish these stages:

| Stage | What to look for | Context for reviewing allocation |
|---|---|---|
| Initial recovery | Selling pressure eases, price starts recovering, RSI improves | Early evidence; uncertainty remains high |
| Reclaim / reversal | Price reclaims key averages or breaks recent resistance with momentum confirmation | Revisit the entry thesis; trend may still be unconfirmed |
| Sustained recovery | Higher high and higher low, 50 SMA flattening or rising, important reclaimed levels hold | Stronger confirmation for evaluating additional phased deployment |
| Extension | Sharp rally away from recent averages | Check chasing risk, valuation and remaining allocation room |
| Failed recovery | Breakdown of the recent swing low or reclaimed support; deteriorating momentum | Reassess rather than treating a lower price alone as a reason to allocate more |

The current script implements the MA and reversal rules, extension and swing-low reporting, **not** automated higher-high/higher-low detection, support-zone retests, bottom patterns or allocation sizing. A double bottom and neckline breakout can offer extra evidence, but are not mandatory, and their presence must be checked from the actual chart. A neckline is the intervening swing high between two lows; reclaiming it is a distinct event from crossing a moving average. Do not assume a historical support level remains valid without current price evidence.

Review any technical evidence alongside the investment thesis, earnings, forward valuation, risk and portfolio exposure. The existing signals are heuristic. The lab records technical evidence and leaves allocation decisions to the investor.

## Add a strategy

1. Create a folder such as `strategies/my_strategy/` with `__init__.py`, `strategy.py` and `README.md`. Keep the calculation callable with daily candle frames so it can also be used from Python.
2. To expose it on the CLI, register its command in `STRATEGIES` in `lab.py`, specifying its runner, whether it uses rotation’s instrument list, and the key for its results in `report.json`. Runners receive the shared frames, benchmark, baskets, selected symbols, CLI arguments, run directory, source label and report. Include it in `ALL_STRATEGIES` if it belongs in the default combined workflow.
3. Document its data requirements, parameters, outputs and limits in its README. Link it from the table above and check its behavior with `--demo` and the relevant unit tests.

`market_data.py` handles candles and caching. `strategies/indicators.py` contains the shared indicators. Entry calls the reversal strategy directly, so the two views use one set of timing rules.

## Validation and limitations
Unit tests cover candle normalization, relative performance and deterministic entry-state transitions. The demo run uses synthetic candles; none of its numerical outputs are market research. Verify your session and run a single-symbol scan before scanning the universe. Backtesting with point-in-time universes, adjusted prices, transaction costs, slippage, walk-forward validation and out-of-sample results is required before relying on signals. No portfolio execution or alerts, live streaming, or automatic scheduler are included.

## External instruments (e.g. S&P 500)

For SPX or a non-Kite ETF, supply real daily market-session OHLC prices from an authorized data source (CSV columns: date YYYY-MM-DD, open, high, low, close, optional volume). Export at least 250 completed daily sessions. If meaningful volume is unavailable, omit the column or set it to zero. This mode does not contact Kite or retrieve external data itself.

```sh
python lab.py entry --csv /path/to/sp500.csv --label SPX
```

External data is user supplied and not independently verified. Relative strength against a benchmark is not available in CSV mode. Check actual candle dates, currency, adjustment basis and index versus ETF pricing.
