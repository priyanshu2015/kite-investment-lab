"""Browse a completed lab run from the terminal."""
import os
import sys
from shutil import get_terminal_size

from strategies.entry.strategy import print_entry_context, print_entry_summary
from strategies.rotation.terminal import terminal_rotation


def terminal_color(mode):
    return mode == "always" or (
        mode == "auto" and sys.stdout.isatty()
        and os.environ.get("TERM") != "dumb" and not os.environ.get("NO_COLOR")
    )


def instrument_label(result):
    low = result["entry_zone_low"]
    if low is not None:
        return f"Entry zone {low:,.2f}–{result['entry_zone_high']:,.2f}"
    if result["extended"]:
        return "Extended move"
    return result["reversal_signal"]


def instrument_details(symbol, result):
    print(f"\n{symbol} | Candle {result['date']}")
    print(f"Overall assessment  {result['status']}")
    print(f"Moving averages     {result['ma_regime']}")
    if result["reversal_trend_context"]:
        print(f"Trend context       {result['reversal_trend_context']}")
    low = result["entry_zone_low"]
    zone = "No zone on this session" if low is None else f"{low:,.2f}–{result['entry_zone_high']:,.2f}"
    print(f"Entry zone          {zone}")
    print()
    print_entry_context(symbol, result)


def browse_rows(items, label, show_details):
    names = list(items)
    for index, name in enumerate(names, 1):
        print(f"  {index:>2}. {name} | {label(items[name])}")
    while True:
        choice = input("Enter a number or part of a name. Enter returns to the report. ").strip()
        if not choice:
            return
        if choice.isdecimal() and 0 < int(choice) <= len(names):
            name = names[int(choice) - 1]
        else:
            query = choice.casefold()
            matches = [name for name in names if query in name.casefold()]
            if len(matches) != 1:
                print("Matching names  " + ", ".join(matches) if matches else "No matching names.")
                continue
            name = matches[0]
        show_details(name, items[name])


def browse_report(report, directory, *, histories=None, long=40, short=10,
                  color="auto", trails=False):
    entries = report.get("entry", {})
    groups = report.get("rotation", {})
    histories = histories or {}
    issues = [
        *(f"{symbol} | {reason}" for symbol, reason in report.get("data_errors", {}).items()),
        *(f"Rotation group {name} | {reason}" for name, reason in report.get("rotation_errors", {}).items()),
    ]
    if report.get("latest_data_stale"):
        issues.append("Latest candle is more than seven days before the requested cutoff.")

    def show_overview():
        print(f"\n{report['source']} | Requested cutoff {report['requested_as_of']}")
        if report.get("benchmark"):
            print(f"Benchmark {report['benchmark']}")
        print(f"{len(entries)} instruments assessed | {len(groups)} rotation groups | {len(issues)} data issues")
        if entries:
            print_entry_summary(entries)

    def show_rotation(name, result):
        print(f"\n{name} | Candle {result['date']} | {result['stage']}")
        print(f"Prior session {result['previous_session_stage']} | Five sessions ago {result['previous_week_stage']}")
        print("Instruments  " + ", ".join(result["members"]))
        if name in histories:
            print(terminal_rotation(
                {name: histories[name]}, long, short, columns=get_terminal_size().columns,
                color=terminal_color(color), trails=True,
            ))

    show_overview()
    while True:
        print("\nBrowse this report")
        if entries:
            print("  1. Review an instrument")
        if groups:
            print("  2. Review a rotation group and its trail")
        print(f"  3. Check data issues ({len(issues)})")
        print("  4. Show the overall view")
        print("  5. Show saved files")
        if histories:
            print("  6. Show the full rotation dashboard")
        try:
            choice = input("Choose an option or press Enter to finish. ").strip().lower()
            if choice in ("", "q"):
                return
            if choice == "1" and entries:
                browse_rows(entries, instrument_label, instrument_details)
            elif choice == "2" and groups:
                browse_rows(groups, lambda result: result["stage"], show_rotation)
            elif choice == "3":
                print("\n" + ("\n".join(issues) if issues else "No data issues reported."))
            elif choice == "4":
                show_overview()
            elif choice == "5":
                print(directory)
                for artifact in sorted(directory.iterdir()):
                    print(f"  {artifact.name}")
            elif choice == "6" and histories:
                print(terminal_rotation(
                    histories, long, short, columns=get_terminal_size().columns,
                    color=terminal_color(color), trails=trails,
                ))
            else:
                print("Choose one of the displayed options.")
        except (EOFError, KeyboardInterrupt):
            print()
            return
