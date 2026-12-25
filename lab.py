"""Read-only Kite research tool. Run with Python 3.10+."""
import argparse
import json
import sys
from datetime import datetime, date, timedelta
from pathlib import Path
from shutil import get_terminal_size

import matplotlib
import pandas as pd

matplotlib.use("Agg")

from market_data import IST, Data, load_all, parse_candles
from strategies.entry.strategy import (
    assess, ma_regime, plot_entry, print_entry_summary, print_reversal_summary, run_entry,
)
from strategies.indicators import indicators
from strategies.rotation.strategy import rotation, run_rotation, stage
from strategies.rotation.terminal import terminal_rotation
from strategies.terminal import terminal_color

ROOT = Path(__file__).resolve().parent
WATCHLIST = ROOT / "universe.json"
MARKET_OVERVIEW = ROOT / "universes" / "market-overview.json"

# Each command declares its runner, symbol scope, and report key.
STRATEGIES = {
    "rotation": (run_rotation, True, "rotation"),
    "reversal": (run_entry, False, "entry"),
    "entry": (run_entry, False, "entry"),
}
ALL_STRATEGIES = ("rotation", "reversal")


def load_universe(path, parser):
    path = path.expanduser()
    try:
        config = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        parser.error(f"Could not read setup file {path} ({error})")
    if not isinstance(config, dict) or not isinstance(config.get("sectors"), dict):
        parser.error(f"Setup file {path} needs a sectors object")
    if any(not isinstance(members, list) or not all(isinstance(s, str) for s in members)
           for members in config["sectors"].values()):
        parser.error(f"Each sector in {path} needs a list of symbol strings")
    return config

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "strategies", metavar="STRATEGY", nargs="+", choices=[*STRATEGIES, "all"],
        help="One or more of rotation, reversal, entry, or all on its own",
    )
    parser.add_argument("--config", type=Path, help="Use a saved universe for the whole run")
    parser.add_argument("--symbols",nargs="+",help="Exact symbols for reversal/entry; default: configured universe")
    parser.add_argument("--compare", nargs="+",
                        help="Compare these stocks or indices individually in rotation")
    parser.add_argument("--benchmark",help="Benchmark symbol override")
    parser.add_argument("--terminal-chart", action="store_true",
                        help="Draw the rotation chart in the terminal as well as saving the PNG")
    parser.add_argument("--trail", action="store_true",
                        help="Show 20-session terminal trails for every rotation series")
    parser.add_argument("--focus", nargs="+", metavar="GROUP",
                        help="Show individual instrument trails for the selected rotation groups")
    focus_mode = parser.add_mutually_exclusive_group()
    focus_mode.add_argument("--basket", action="store_true",
                            help="Use each selected group’s combined trail with --focus")
    focus_mode.add_argument("--members", action="store_true",
                            help="Use individual instrument trails with --focus (the default)")
    parser.add_argument("--color", choices=("auto", "always", "never"), default="auto",
                        help="Control color in terminal reports")
    parser.add_argument("--as-of",type=date.fromisoformat,default=datetime.now(IST).date()-timedelta(days=1),help="Last fully completed IST calendar date")
    parser.add_argument("--csv",type=Path,help="Analyze supplied daily OHLCV CSV (entry/reversal only, no Kite)")
    parser.add_argument("--label",default="EXTERNAL",help="Label for external CSV instrument")
    parser.add_argument("--demo",action="store_true",help="Synthetic data only; never contacts Kite")
    parser.add_argument("--cache",action="store_true",help="Reuse local raw daily candles for same as-of date")
    parser.add_argument("--output",type=Path,default=ROOT/"output")
    parser.add_argument("--long",type=int,default=40)
    parser.add_argument("--short",type=int,default=10)
    parser.add_argument("--min-dip",type=float,default=5)
    parser.add_argument("--max-dip",type=float,default=20)
    # Old commands still work, but reports always print without a menu.
    parser.add_argument("--interactive", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--guide", action="help", help=argparse.SUPPRESS)
    if len(sys.argv) == 1:
        parser.print_help()
        return
    args = parser.parse_args()
    if "all" in args.strategies:
        if len(args.strategies) != 1:
            parser.error("Use all on its own")
        args.strategies = ALL_STRATEGIES
    scans = dict.fromkeys(STRATEGIES[name] for name in args.strategies)
    reversal_view = "entry" not in args.strategies
    print_summary = print_reversal_summary if reversal_view else print_entry_summary
    if args.compare and "rotation" not in args.strategies:
        parser.error("--compare requires the rotation strategy")
    if (args.terminal_chart or args.trail or args.focus) and "rotation" not in args.strategies:
        parser.error("--terminal-chart, --trail, and --focus require the rotation strategy")
    if (args.members or args.basket) and not args.focus:
        parser.error("--members and --basket require --focus with at least one group name")
    if args.as_of>=datetime.now(IST).date(): parser.error("Use a past IST date; partial daily candles are excluded")
    if not 0<args.short<args.long or not 0<args.min_dip<args.max_dip: parser.error("Invalid lookbacks or dip bounds")
    if args.csv:
        if any(scan != run_entry for scan, _, _ in scans) or args.demo: parser.error("--csv works only with entry/reversal and without --demo")
        d=pd.read_csv(args.csv)
        d.columns=[str(x).strip().lower() for x in d.columns]
        if "date" not in d or not set(["open","high","low","close"]).issubset(d.columns): parser.error("CSV requires date, open, high, low, close; volume optional")
        if "volume" not in d: d["volume"]=0
        # Date column is the instrument's local market session date, not UTC timestamps.
        dates=pd.to_datetime(d["date"],format="%Y-%m-%d",errors="raise")
        rows=d[["open","high","low","close","volume"]].copy()
        rows["time"]=dates.dt.strftime("%Y-%m-%d")+"T12:00:00+05:30"
        df=parse_candles(rows.to_dict("records")).loc[:pd.Timestamp(args.as_of)]
        if df.empty: parser.error("No candles at or before as-of date")
        result=assess(df,None,args.min_dip,args.max_dip)
        run=args.output/f"external_{args.as_of}_{datetime.now(IST).strftime('%H%M%S_%f')}"
        run.mkdir(parents=True)
        report={"source":"External user-supplied CSV (not independently verified)","requested_as_of":str(args.as_of),"latest_data_stale":(args.as_of-df.index[-1].date()).days>7,"entry":{args.label:result}}
        (run/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
        pd.DataFrame(report["entry"]).T.to_csv(run/"entry.csv")
        plot_entry(df,result,run/"entry.png",f"{args.label} • external CSV • {result['date']}")
        print(run)
        print(f"{report['source']} | Requested cutoff {args.as_of} | Candle {result['date']}")
        if report["latest_data_stale"]:
            print("Latest candle is more than seven days before the requested cutoff.")
        print_summary(report["entry"], color=terminal_color(args.color), columns=get_terminal_size().columns)
        return
    uses_rotation = "rotation" in args.strategies
    uses_watchlist = any(not uses_rotation_members for _, uses_rotation_members, _ in scans)
    config_path = args.config or (WATCHLIST if uses_watchlist else MARKET_OVERVIEW)
    config = load_universe(config_path, parser)
    rotation_config = config
    if uses_rotation and uses_watchlist and not args.config:
        rotation_config = load_universe(MARKET_OVERVIEW, parser)
    bench = args.benchmark or rotation_config.get("benchmark")
    if not isinstance(bench, str) or not bench:
        parser.error("Choose a benchmark with --benchmark or set one in your setup file")
    symbols = args.symbols or list(dict.fromkeys(
        symbol for members in config["sectors"].values() for symbol in members
    ))
    if args.compare:
        sectors = {symbol: [symbol] for symbol in args.compare}
    else:
        sectors = rotation_config["sectors"]
    focus = {name.casefold() for name in (args.focus or [])}
    unknown = focus.difference(name.casefold() for name in sectors)
    if unknown:
        parser.error("Unknown rotation group " + ", ".join(sorted(unknown))
                     + ". Use a name from your setup or --compare.")
    focused_groups = {name: members for name, members in sectors.items() if name.casefold() in focus}
    if focus:
        sectors = focused_groups if args.basket else {
            symbol: [symbol] for members in focused_groups.values() for symbol in members
        }
    rotation_members = [symbol for members in sectors.values() for symbol in members]
    needed = [bench]
    for _, uses_rotation_members, _ in scans:
        needed.extend(rotation_members if uses_rotation_members else symbols)
    args.output.mkdir(parents=True,exist_ok=True)
    data=Data(args.as_of,args.demo,args.cache,args.output)
    frames, errors=load_all(data,needed)
    mode="DEMO synthetic" if args.demo else "Kite historical"
    run=args.output/f"{'demo' if args.demo else 'kite'}_{args.as_of}_{datetime.now(IST).strftime('%H%M%S_%f')}"
    run.mkdir()
    report={"source":mode,"requested_as_of":str(args.as_of),"benchmark":bench,"data_errors":errors,"rotation":{},"entry":{}}
    rotation_history = {}
    for scan, _, report_key in scans:
        report.setdefault(report_key, {})
        result = scan(frames, bench, sectors, symbols, args, run, mode, report)
        if report_key == "rotation":
            rotation_history = result
    (run/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(run)
    print(f"{mode} | Requested cutoff {args.as_of} | Benchmark {bench}")
    has_results = any(report[report_key] for _, _, report_key in scans)
    if errors or report.get("rotation_errors"):
        print("\nIssues to check")
        for symbol, reason in errors.items():
            print(f"  {symbol}  |  {reason}")
        for group, reason in report.get("rotation_errors", {}).items():
            print(f"  Rotation group {group}  |  {reason}")
    if report["entry"]:
        latest_dates = sorted({result["date"] for result in report["entry"].values()})
        print(f"Instruments assessed {len(report['entry'])}")
        print("Candle dates " + (latest_dates[0] if len(latest_dates) == 1
                                       else f"{latest_dates[0]} to {latest_dates[-1]}"))
        print_summary(report["entry"], color=terminal_color(args.color), columns=get_terminal_size().columns)
    if report["rotation"]:
        candle_date = next(iter(report["rotation"].values()))["date"]
        print(f"\nRotation relative to {bench} | Candle {candle_date}")
        if args.terminal_chart or args.trail or focus:
            print(terminal_rotation(
                rotation_history, args.long, args.short, columns=get_terminal_size().columns,
                color=terminal_color(args.color), trails=args.trail or bool(focus),
            ))
            if focused_groups:
                print("\nInstruments in the selected groups")
                for name, members in focused_groups.items():
                    print(f"  {name}  |  {', '.join(members)}")
        else:
            for name, result in report["rotation"].items():
                prior = result["previous_session_stage"]
                change = f" (was {prior})" if prior != result["stage"] else ""
                print(f"{name:22} {result['stage']:12} RS {result['rs_pct']:+6.2f}%  "
                      f"MOM {result['momentum_pct']:+6.2f}%{change}")
    if not has_results:
        raise SystemExit(1)

if __name__=="__main__": main()
