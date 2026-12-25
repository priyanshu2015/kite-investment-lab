# Kite Investment Lab

A read-only **Long-Term Entry & Accumulation Engine** for investors who already know the stocks, sectors or ETFs they want to invest in and want to identify potential opportunities to enter or accumulate more. Python handles repeatable analytics; Kite CLI supplies market data; your local Codex / Claude Code agent interprets the results. No paid market data connector or API key is configured by this project, and the project contains no executable order paths.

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

Open your coding agent from this directory (e.g. launch `codex` or `claude`). Ask it to install the official Kite skill using the setup instructions from https://raw.githubusercontent.com/zerodha/kite-cli/main/skills/prompt.md. Review those instructions before approving installation. Codex skill path: ~/.agents/skills/kite/SKILL.md; Claude Code: ~/.claude/skills/kite/SKILL.md. The project AGENTS.md sets stricter read-only rules; for Claude Code use the same contents in CLAUDE.md (included).

Kite itself is not a conversational AI. Your coding agent is the prompt interface; it invokes Kite and Python tools on the machine. Run it from the correct working directory with access to the existing session; do not grant unrestricted shell permissions. The strategy works without an AI after setup.

## Run

```sh
python lab.py rotation
python lab.py reversal
python lab.py entry --symbols NSE:LAURUSLABS NSE:AEROFLEX
python lab.py all --cache
python lab.py rotation --long 40 --short 10 --cache
python lab.py entry --symbols NSE:NIFTY\ 50 --benchmark "NSE:NIFTY 500"
```
Every run creates a dated output directory containing report.json and CSV reports; rotation includes a PNG chart and entry produces charts for selected symbols. Use --demo for offline synthetic data, --cache to reuse same-date data, --as-of YYYY-MM-DD for a past cutoff. By default uses yesterday in India to avoid unfinished daily candles; run the next morning for the previous session. Actual candle dates can be earlier due to holidays. Local raw market data is cached in output/cache; use it personally and follow exchange/broker data terms. Do not publish or redistribute without authorization.

Edit universe.json to change segments or benchmark. The initial mapping is illustrative and based on your watchlist, not a verified index or current holding list. Cross-theme overlaps are intentional. Check exact symbols with `kite --json market search QUERY`. If a member is missing or stale, the group is excluded with a warning instead of silently dropping it. Water and battery chemicals are single-stock proxies, not representative industry indices. All constituent prices must align with the benchmark over the calculation window; baskets are equal-weighted and daily rebalanced, not investable portfolios net of costs.

## Strategy framework — long-term investing and phased entries

The objective is to identify **where and when to investigate deploying more capital** into an already researched investment, not to predict every short-term move. Fundamentals, forward valuation, allocation limits, risk tolerance and available cash remain separate gates. There is no automatic order execution or recommended allocation percentage.

### Intended audience and time horizon

- **Primary audience:** active long-term investors with a three-year or longer holding horizon (including investors with a researched watchlist, target allocations and existing holdings).
- **Use case:** identify potential opportunities within instruments or themes they already want exposure to, and assess when prices and technical conditions justify revisiting entry or accumulation. It is not a stock-picking or intrinsic-value engine.
- **Analysis timeframe:** completed daily candles only. Lookbacks range from 5 trading sessions for recent reversal confirmation to 200 sessions for the primary trend; sector rotation uses 10 and 40 sessions. These are analysis windows, not the expected holding period. Weekly analysis is not implemented.
- **Not designed for:** intraday trading, leveraged trading or short-term automated execution.

### Strategy summary

| Strategy | Objective | Focus / timeframe | Output |
|---|---|---|---|
| Sector rotation | Identify potential opportunities among tracked sectors and themes | Relative performance over 2 and 8 weeks (10/40 sessions); weekly-spaced trails | Rotation graph, quadrant and changes in relative strength |
| Overall technical assessment | Understand broader technical health and entry context, including reversals | Daily price relative to the 50/200 SMA, MA direction, reclaim/crossover, relative strength, extension and reversal evidence | Trend intact, early recovery, recovery watch, extended or weak; supporting indicators |
| Reversal detection | Identify potential entry timing after a meaningful correction | Recent 5-session breakout, prior 10–20-session pullback, RSI14 and volume vs 20-session average | Reversal candidate and confirmation quality, irrespective of primary trend |

### How to use the strategies together

**For a known instrument:** overall technical assessment first to understand its trend and context, then examine the reversal signal to locate potential entry opportunities. The overall assessment incorporates the reversal result; it is not independent of it. A reversal can occur below either moving average, even if the primary trend is still unconfirmed.

**For a watchlist:** use sector rotation to contextualize where relative strength is moving, scan for reversals to shortlist candidate instruments, then use the overall technical assessment to evaluate the quality and context of each recovery. Rotation is not a mandatory filter for a qualifying reversal.

In either workflow, combine the technical evidence with the existing investment thesis, forward valuation, risk and allocation room before evaluating phased deployment. No single indicator or quadrant automatically determines entry size or timing.

### 1. Relative strength and rotation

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

`--benchmark` overrides the benchmark in Kite mode. The individual-stock assessment calculates 40-session RS from aligned closes, if both latest candle dates match. Only one benchmark is supported at a time; simultaneous market and sector RS is not yet implemented. External CSV mode has no benchmark-relative return calculation. Price returns exclude dividends unless adjusted source data is supplied.

### 2. Overall technical assessment (primary trend and entry context)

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
| Pullback and reversal | Read the separate reversal signal and confirmation evidence below |

| Price location | Technical context (not a trading instruction) |
|---|---|
| Above 50 and 200 SMA | Stronger structure, especially if averages are rising |
| Above 200 but below 50 SMA | Potential pullback within primary trend if the 200 SMA is rising |
| Above 50 but below 200 SMA | Early recovery; primary trend is not established by this alone |
| Below both | Weak long-term context; a price reversal can still occur |

Golden/death crosses describe the relationship between the averages, not a price crossing an average. They lag price action. A positive or negative alignment is not necessarily a recent cross; no observed cross is recorded as null. Do not treat either cross as a mandatory condition for a reversal.

### 3. Reversal detection (timing a pullback)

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

### 4. Combined interpretation for phased accumulation

Use the outputs as evidence, not an automatic allocation formula. The research process should distinguish these stages:

| Stage | What to look for | Context for reviewing allocation |
|---|---|---|
| Initial recovery | Selling pressure eases, price starts recovering, RSI improves | Early evidence; uncertainty remains high |
| Reclaim / reversal | Price reclaims key averages or breaks recent resistance with momentum confirmation | Revisit the entry thesis; trend may still be unconfirmed |
| Sustained recovery | Higher high and higher low, 50 SMA flattening or rising, important reclaimed levels hold | Stronger confirmation for evaluating additional phased deployment |
| Extension | Sharp rally away from recent averages | Check chasing risk, valuation and remaining allocation room |
| Failed recovery | Breakdown of the recent swing low or reclaimed support; deteriorating momentum | Reassess rather than treating a lower price alone as a reason to allocate more |

The current script implements the MA and reversal rules, extension and swing-low reporting, **not** automated higher-high/higher-low detection, support-zone retests, bottom patterns or allocation sizing. A double bottom and neckline breakout can offer extra evidence, but are not mandatory, and their presence must be checked from the actual chart. A neckline is the intervening swing high between two lows; reclaiming it is a distinct event from crossing a moving average. Do not assume a historical support level remains valid without current price evidence.

The overall `status` field uses explicit priority: extension first; then early recovery when primary trend is unconfirmed and a qualifying reversal exists; recovery watch if price is above at least one MA; trend failure otherwise; then volume-confirmed/volume-unavailable reversal in an intact trend; incomplete pullback; otherwise intact trend without a qualifying dip. Consult `reversal_signal` independently because the overall status describes trend context and can mask the reversal label.

### 5. Minimal next steps (not implemented)

Prioritize only features that materially improve long-term entry timing:

1. Objective swing highs/lows: higher high + higher low, resistance/neckline breakout and failed recovery, using confirmed pivots without look-ahead bias.
2. Meaningful 50 SMA flattening/rising classification and price retest/hold of important levels.
3. Validate the existing and new signals on historical data, comparing phased/dip-reversal entries with simple immediate and calendar-based entries. Evaluate missed opportunities, drawdown and total return without assuming better results.

MACD, RSI divergence, ATR, double-bottom pattern models, breadth and additional benchmarks may be considered later only if they add evidence beyond the core rules. For diversified index ETFs, use the index for market context and the ETF's own price and currency basis for assessing execution levels. No indicator estimates fair value.

### Implementation boundary

`rotation` is separate. `reversal` and `entry` currently share `assess()` with distinct outputs (`reversal_signal` and `status`); they are not independent code modules yet. Entry charts requested instruments; reversal scans the configured universe and charts candidates. At least 220 complete daily candles are required. No futures rolls/expired contracts, market breadth, historical corporate-action verification, external data fetcher or automatic allocation sizing is implemented. Check adjusted prices, data date and liquidity before interpreting output.

## AI prompts
- Run rotation and show the sectors that shifted quadrants since five sessions ago. Cite as-of date and failures; identify improving relative performance rather than treating it as a buy signal.
- Run reversal on my configured universe. Group by status and show each criterion, volume, and date. Find reversal candidates in improving/leading segments. Do not trade.
- Run entry on NSE:LAURUSLABS and NSE:AEROFLEX. Explain 200-day trend, dip, breakout, momentum, volume, extension and relative strength. Identify which evidence would invalidate the technical setup.
- Use the latest rotation and entry report, then separately research actual earnings revisions, forward PEG, news, and portfolio allocation before presenting possible scenarios. Never infer fair valuation from price action alone.

## Validation / limitations
Unit tests cover candle normalization, relative performance and deterministic entry-state transitions. The demo run uses synthetic candles; none of its numerical outputs are market research. Live account/session and data schema compatibility have not been tested against a logged-in Kite account. Use kite doctor and run a single-symbol scan before scanning the universe. Backtesting with point-in-time universes, adjusted prices, transaction costs, slippage, walk-forward validation and out-of-sample results is required before relying on signals. No portfolio execution or alerts, live streaming, or automatic scheduler are included. 

## External instruments (e.g. S&P 500)

For SPX or a non-Kite ETF, supply real daily market-session OHLC prices from an authorized data source (CSV columns: date YYYY-MM-DD, open, high, low, close, optional volume). Export at least 250 completed daily sessions. If meaningful volume is unavailable, omit the column or set it to zero. This mode does not contact Kite or retrieve external data itself.

```sh
python lab.py entry --csv /path/to/sp500.csv --label SPX
```

External data is user supplied and not independently verified. Relative strength against a benchmark is not available in CSV mode. Check actual candle dates, currency, adjustment basis and index versus ETF pricing.

Version 2 has 11 unit tests, including below-200-SMA reversals, price between averages, and crossover detection. Example outputs contain only synthetic data.
