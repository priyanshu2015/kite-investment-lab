"""Assess long-term trend in the context of pullback and reversal evidence."""
import re
from textwrap import wrap

import matplotlib.pyplot as plt
import pandas as pd

from strategies.indicators import indicators
from strategies.reversal.strategy import detect_reversal
from strategies.terminal import INK, PALETTE, paint


def ma_regime(c, a):
    z=a.iloc[-1]
    above50=bool(c.iloc[-1]>z.sma50)
    above200=bool(c.iloc[-1]>z.sma200)
    rising50=bool(z.sma50>a.sma50.iloc[-21])
    rising200=bool(z.sma200>a.sma200.iloc[-21])
    spread=a.sma50-a.sma200
    prev=spread.shift()
    crosses=((spread>0)&(prev<=0)) | ((spread<0)&(prev>=0))
    recent=spread.loc[crosses].tail(1)
    event=None
    if not recent.empty:
        event={"type":"Golden cross" if recent.iloc[0]>0 else "Death cross",
               "date":str(recent.index[-1].date()),
               "sessions_ago":int(len(spread)-1-spread.index.get_loc(recent.index[-1]))}
    if above50 and above200:
        regime="Above both averages"
    elif above200:
        regime="Above 200 / below or at 50"
    elif above50:
        regime="Above 50 / below or at 200"
    else:
        regime="At or below both averages"
    return {"ma_regime":regime,"above_50":above50,"above_200":above200,"sma50_rising":rising50,
            "sma200_rising":rising200,"ma_alignment":"Bullish (50 > 200)" if spread.iloc[-1]>0 else "Bearish (50 < 200)" if spread.iloc[-1]<0 else "Equal",
            "ma_spread_pct":float(spread.iloc[-1]/z.sma200*100),"latest_observed_cross":event,
            "reclaimed_50_today":bool(above50 and c.iloc[-2]<=a.sma50.iloc[-2]),
            "reclaimed_200_today":bool(above200 and c.iloc[-2]<=a.sma200.iloc[-2])}

def assess(d, benchmark=None, min_dip=5, max_dip=20):
    if len(d)<220: raise ValueError("Need at least 220 complete daily candles for long-term assessment")
    c=d.close; a=indicators(d); z=a.iloc[-1]
    reversal = detect_reversal(d, min_dip, max_dip, rsi=a.rsi)
    qualifying = reversal["technical_reversal_candidate"]
    pullback = reversal["qualifying_pullback"]
    volume_ok = reversal["volume_confirmation"]
    regime=ma_regime(c,a)
    trend=regime["above_200"] and regime["sma200_rising"]
    reversal_trend_confirmed = qualifying and trend and regime["above_50"]
    reversal_trend_context = None
    if reversal_trend_confirmed:
        reversal_trend_context = "Above both averages with a rising 200-day"
    elif qualifying and trend:
        reversal_trend_context = "Long-term trend intact, 50-day still to reclaim"
    elif qualifying:
        reversal_trend_context = "Early reversal, long-term trend unconfirmed"
    extension=float((c.iloc[-1]/z.ema20-1)*100)
    stretched=bool(extension>8 or z.rsi>75)
    entry_zone_low = entry_zone_high = None
    if reversal_trend_confirmed and not stretched:
        # Keep the watch band above the breakout and both trend references.
        entry_zone_low = max(reversal["prior_5day_high"], float(z.sma50), float(z.sma200))
        entry_zone_high = float(c.iloc[-1])
    rs=None
    if benchmark is not None:
        p=pd.concat([c.rename("c"),benchmark.close.rename("b")],axis=1).dropna()
        if len(p)>=41 and p.index[-1]==d.index[-1]==benchmark.index[-1]:
            rel=p.c/p.b
            rs=float((rel.iloc[-1]/rel.iloc[-41]-1)*100)
    if stretched: status="Extended; review chase risk"
    elif not trend and qualifying:
        status="Early recovery candidate; primary trend unconfirmed"
    elif not trend and (regime["above_50"] or regime["above_200"]):
        status="Recovery watch; primary trend unconfirmed"
    elif not trend: status="Long-term trend not intact"
    elif qualifying and volume_ok is True: status="Pullback reversal candidate"
    elif qualifying and volume_ok is None: status="Reversal candidate; volume unavailable"
    elif pullback: status="Pullback; confirmation incomplete"
    elif not regime["above_50"]: status="Long-term uptrend intact, close at or below 50-day SMA"
    else: status="Trend intact; no qualifying dip setup"
    return {"date":str(d.index[-1].date()),"close":float(c.iloc[-1]),"sma50":float(z.sma50),
            "sma200":float(z.sma200),"ema20":float(z.ema20),"rsi14":float(z.rsi),
            "trend_intact":trend,**regime,
            "reversal_signal":reversal["reversal_signal"],
            "technical_reversal_candidate":qualifying,"pullback_pct":reversal["pullback_pct"],
            "qualifying_pullback":pullback,"prior_5day_high":reversal["prior_5day_high"],
            "breakout":reversal["breakout"],"rsi_confirmation":reversal["rsi_confirmation"],
            "volume_ratio":reversal["volume_ratio"],"volume_confirmation":volume_ok,
            "down_day_volume_change_pct":reversal["down_day_volume_change_pct"],
            "selling_pressure_easing":reversal["selling_pressure_easing"],
            "ema20_extension_pct":extension,"extended":stretched,"relative_strength_40d_pct":rs,
            "hammer":reversal["hammer"],"bullish_engulfing":reversal["bullish_engulfing"],
            "status":status,"recent_swing_low":reversal["recent_swing_low"],
            "reversal_trend_context":reversal_trend_context,
            "reversal_trend_confirmed":reversal_trend_confirmed,
            "entry_zone_low":entry_zone_low,"entry_zone_high":entry_zone_high}

def plot_entry(d, result, file, title):
    a=indicators(d); p=d.tail(120); a=a.reindex(p.index)
    fig,axes=plt.subplots(3,1,figsize=(11,8),sharex=True,gridspec_kw={"height_ratios":[3,1,1]},layout="constrained")
    ax=axes[0]; ax.plot(p.index,p.close,label="Close",color="#0f766e",lw=2)
    for k,color in [("ema20","#7c3aed"),("sma50","#ea580c"),("sma200","#475569")]:
        ax.plot(a.index,a[k],label=k,color=color,lw=1.2)
    ax.axhline(result["prior_5day_high"],ls="--",color="#2563eb",label="Prior 5-day high")
    if result.get("entry_zone_low") is not None:
        ax.axhspan(result["entry_zone_low"], result["entry_zone_high"],
                   color="#0f766e", alpha=.13, label="Potential entry zone")
    ax.set_title(title+" | "+result["status"]); ax.legend(ncol=3,fontsize=9)
    axes[1].bar(p.index,p.volume,color="#94a3b8"); axes[1].set_ylabel("Volume")
    axes[2].plot(a.index,a.rsi,color="#7c3aed"); axes[2].axhline(50,ls="--",color="#64748b"); axes[2].set(ylabel="RSI 14",ylim=(0,100))
    fig.savefig(file,dpi=150); plt.close(fig)



def volume_label(result):
    if result["volume_confirmation"] is True:
        return "Volume confirmed"
    if result["volume_confirmation"] is None:
        return "Volume unavailable"
    return f"Volume {result['volume_ratio']:.2f}× average (needs 1.2×)"


def timing_label(result):
    low = result["entry_zone_low"]
    if low is not None:
        return f"Watch zone {low:,.2f}–{result['entry_zone_high']:,.2f} | {volume_label(result)}"
    if result["extended"]:
        return "Extended above its recent trend"
    if result["technical_reversal_candidate"]:
        return result["reversal_trend_context"]
    if result["qualifying_pullback"]:
        return pending_confirmation(result)
    if result["trend_intact"] or result["above_50"] or result["above_200"]:
        return "No qualifying reversal"
    return "Below both moving averages"


def trend_label(result):
    if result["trend_intact"]:
        return "Above both averages" if result["above_50"] else "Below or at the 50-day, above a rising 200-day"
    return "Long-term uptrend unconfirmed"


def print_entry_context(symbol, result):
    print(f"  {symbol} | {timing_label(result)}")
    print(f"    {trend_label(result)}")
    print(f"    Close {result['close']:,.2f} | 50-day {result['sma50']:,.2f} | 200-day {result['sma200']:,.2f}")
    rising_50 = "rising" if result["sma50_rising"] else "flat or falling"
    rising_200 = "rising" if result["sma200_rising"] else "flat or falling"
    print(f"    50-day {rising_50} | 200-day {rising_200}")
    relative = result["relative_strength_40d_pct"]
    if relative is not None:
        print(f"    {relative:+.2f}% vs benchmark over 40 sessions")


def print_section(heading, rows, tone, *, color, columns):
    foreground, background = PALETTE[tone]
    width = max(40, min(columns, 104))
    label = f"{heading}  {len(rows)}"
    print()
    print(paint(label.ljust(width) if color else label, color, foreground, background, bold=True))
    for row in rows:
        symbol, separator, detail = row.partition(" | ")
        prefix = f"  {symbol}"
        if not separator:
            print(prefix)
            continue
        chunks = wrap(detail, width=max(20, width - len(prefix) - 3),
                      break_long_words=False, break_on_hyphens=False)
        print(f"{prefix} | {chunks[0]}")
        for chunk in chunks[1:]:
            print(" " * (len(prefix) + 3) + chunk)


def print_entry_summary(entries, *, color=False, columns=80):
    print()
    print(paint("ENTRY | MEDIUM- AND LONG-TERM VIEW", color, INK, bold=True))
    above_both = sum(result["trend_intact"] and result["above_50"] for result in entries.values())
    below_50 = sum(result["trend_intact"] and not result["above_50"] for result in entries.values())
    unconfirmed_count = len(entries) - above_both - below_50
    print(paint("Overall trend", color, INK, bold=True))
    print(f"  Uptrend: {above_both} above both averages, {below_50} at or below the 50-day"
          f" | Long-term uptrend unconfirmed: {unconfirmed_count}")

    if len(entries) == 1:
        symbol, result = next(iter(entries.items()))
        print_entry_context(symbol, result)
        return

    zones, rebounds, pullbacks, weak, extended, intact, unconfirmed = [], [], [], [], [], [], []
    for symbol, result in entries.items():
        under_50 = result["trend_intact"] and not result["above_50"]
        if result["entry_zone_low"] is not None:
            zones.append(f"{symbol} | {timing_label(result)}")
        elif result["extended"]:
            extended.append(symbol)
        elif result["technical_reversal_candidate"]:
            rebounds.append(f"{symbol} | {timing_label(result)}")
        elif result["qualifying_pullback"]:
            trend = f" | {trend_label(result)}" if under_50 or not result["trend_intact"] else ""
            pullbacks.append(f"{symbol} | {timing_label(result)}{trend}")
        elif under_50:
            weak.append(f"{symbol} | Close {result['close']:,.2f}, 50-day {result['sma50']:,.2f}")
        elif result["trend_intact"]:
            intact.append(symbol)
        else:
            unconfirmed.append(symbol)

    if not zones:
        print("\nPotential entry zones: none on the latest completed session.")

    for heading, rows, tone in (
        ("Potential entry zones", zones, "Leading"),
        ("Early reversals", rebounds, "Improving"),
        ("Pullbacks still waiting for confirmation", pullbacks, "Weakening"),
        ("At or below the 50-day in a long-term uptrend", weak, "Weakening"),
        ("Extended moves", extended, "Weakening"),
        ("Above both averages, no qualifying reversal", intact, "Improving"),
        ("Long-term uptrend unconfirmed", unconfirmed, "Lagging"),
    ):
        if rows:
            print_section(heading, rows, tone, color=color, columns=columns)


def reversal_stage(result):
    if result["reversal_trend_confirmed"]:
        return "Structural recovery"
    if result["technical_reversal_candidate"]:
        return "Early recovery"
    if result.get("selling_pressure_easing"):
        return "Selling pressure easing"
    return result["reversal_signal"]


def pending_confirmation(result):
    checks = []
    if not result["breakout"]:
        checks.append(f"a close above {result['prior_5day_high']:,.2f}")
    if not result["rsi_confirmation"]:
        checks.append("stronger momentum")
    return "Waiting for " + " and ".join(checks)


def reversal_detail(result):
    if result["technical_reversal_candidate"]:
        return f"{result['reversal_trend_context']} | {volume_label(result)}"
    if result.get("selling_pressure_easing"):
        change = result["down_day_volume_change_pct"]
        return f"Down-day volume fell {abs(change):.0f}% over the last 5 sessions, momentum rose | {pending_confirmation(result)}"
    if result["qualifying_pullback"]:
        return pending_confirmation(result)
    if result["breakout"]:
        return f"Close above {result['prior_5day_high']:,.2f} | No qualifying pullback"
    return trend_label(result)


def print_reversal_summary(entries, *, color=False, columns=80):
    print()
    print(paint("REVERSAL | RECOVERY STAGES", color, INK, bold=True))
    if len(entries) == 1:
        symbol, result = next(iter(entries.items()))
        print(f"  {symbol} | {reversal_stage(result)} | Close {result['close']:,.2f}")
        print(f"    Trend      {trend_label(result)} | 50-day {result['sma50']:,.2f} | 200-day {result['sma200']:,.2f}")
        breakout = "Cleared" if result["breakout"] else "Needs a close above"
        print(f"    Breakout   {breakout} {result['prior_5day_high']:,.2f}")
        momentum = "confirmed" if result["rsi_confirmation"] else "needs RSI above 50 and above three sessions ago"
        print(f"    Momentum   RSI {result['rsi14']:.1f} | {momentum}")
        print(f"    Volume     {volume_label(result).removeprefix('Volume ')}")
        if result.get("selling_pressure_easing"):
            change = abs(result["down_day_volume_change_pct"])
            print(f"    Pressure   Down-day volume fell {change:.0f}% vs the prior 5 sessions, momentum rose")
        return

    rows = {}
    for symbol, result in entries.items():
        rows.setdefault(reversal_stage(result), []).append(f"{symbol} | {reversal_detail(result)}")

    for label, tone in (
        ("Structural recovery", "Leading"),
        ("Early recovery", "Improving"),
        ("Selling pressure easing", "Improving"),
        ("Momentum breakout; no qualifying dip", "Improving"),
        ("Pullback; confirmation incomplete", "Weakening"),
        ("No qualifying reversal", "Lagging"),
    ):
        if label in rows:
            print_section(label, rows[label], tone, color=color, columns=columns)


def run_entry(frames, bench, sectors, symbols, args, run, mode, report):
    for sym in symbols:
        if sym not in frames: continue
        try:
            result=assess(frames[sym],frames.get(bench),args.min_dip,args.max_dip)
            report["entry"][sym]=result
            if args.symbols or "entry" in args.strategies or result["technical_reversal_candidate"]:
                safe=re.sub(r"[^A-Za-z0-9_-]","_",sym)
                plot_entry(frames[sym],result,run/f"{safe}.png",f"{sym} • {mode} • {result['date']}")
        except ValueError as e: report["data_errors"][sym]=str(e)
    if report["entry"]: pd.DataFrame(report["entry"]).T.to_csv(run/"entry.csv")
