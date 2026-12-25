"""Assess long-term trend in the context of pullback and reversal evidence."""
import re

import matplotlib.pyplot as plt
import pandas as pd

from strategies.indicators import indicators
from strategies.reversal.strategy import detect_reversal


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



def print_entry_context(symbol, result):
    price = (f"Close {result['close']:,.2f} | 50-day {result['sma50']:,.2f} | "
             f"200-day {result['sma200']:,.2f}")
    price += " (rising)" if result["sma200_rising"] else " (flat or falling)"
    relative = result["relative_strength_40d_pct"]
    benchmark = "40-session vs benchmark unavailable" if relative is None else f"{relative:+.2f}% vs benchmark over 40 sessions"
    ratio = result["volume_ratio"]
    volume = "Volume unavailable" if ratio is None else f"Volume {ratio:.2f}× recent average"
    print(f"  {symbol}  |  {price}")
    momentum = "passes momentum check" if result["rsi_confirmation"] else "momentum check pending"
    print(f"    Measured drop {result['pullback_pct']:.1f}% | RSI {result['rsi14']:.1f} ({momentum})")
    print(f"    {volume} | {benchmark}")
    breakout = "Cleared" if result["breakout"] else "Yet to close above"
    print(f"    {breakout} the five-session breakout level of {result['prior_5day_high']:,.2f} | "
          f"{result['reversal_signal']}")


def print_entry_summary(entries):
    zones, early_reversals, pending_pullbacks = [], [], []
    extended, intact, unconfirmed = [], [], []
    above_both = 0
    below_50_in_uptrend = []
    volume_note = {
        True: "Volume met the 1.2× threshold",
        False: "Volume below the 1.2× threshold",
        None: "Volume unavailable",
    }
    for symbol, result in entries.items():
        long_trend = result["trend_intact"]
        under_50 = long_trend and not result["above_50"]
        if under_50:
            below_50_in_uptrend.append((symbol, result))
        elif long_trend:
            above_both += 1
        low, high = result["entry_zone_low"], result["entry_zone_high"]
        if low is not None:
            volume = volume_note[result["volume_confirmation"]]
            if result["volume_ratio"] is not None:
                volume += f" ({result['volume_ratio']:.2f}× average)"
            zones.append(f"{symbol}  {low:,.2f}–{high:,.2f}  |  {volume}  |  {result['date']}")
        elif result["extended"]:
            extended.append(symbol)
        elif result["technical_reversal_candidate"]:
            early_reversals.append(f"{symbol}  |  {result['reversal_trend_context']}")
        elif result["qualifying_pullback"]:
            pending = []
            if not result["breakout"]:
                pending.append(f"a close above {result['prior_5day_high']:,.2f}")
            if not result["rsi_confirmation"]:
                pending.append("stronger RSI momentum")
            trend_note = "" if result["trend_intact"] else "  |  Long-term trend unconfirmed"
            pending_pullbacks.append(f"{symbol}  |  Waiting for {' and '.join(pending)}{trend_note}")
        elif long_trend:
            if not under_50:
                intact.append(symbol)
        else:
            unconfirmed.append(symbol)

    long_unconfirmed = len(entries) - above_both - len(below_50_in_uptrend)
    print("\nOverall trend")
    print(f"  {above_both} above both averages in a long-term uptrend")
    print(f"  {len(below_50_in_uptrend)} at or below the 50-day with the long-term uptrend intact")
    print(f"  {long_unconfirmed} with the long-term uptrend unconfirmed")

    print("\nPotential entry zones")
    if zones:
        print("  Watch how price behaves near the lower edge if it comes back into the band.")
        print("  Volume is compared with the average over the previous 20 sessions.")
        print("  " + "\n  ".join(zones))
    else:
        print("  No instruments met the zone rules on their latest completed session.")

    if early_reversals:
        print("\nRebounds to watch while the trend improves")
        print("  " + "\n  ".join(early_reversals))
    if pending_pullbacks:
        print("\nPullbacks waiting for a rebound")
        print("  " + "\n  ".join(pending_pullbacks))
    if below_50_in_uptrend:
        print("\nMedium-term weakness within an intact long-term uptrend")
        for symbol, result in below_50_in_uptrend:
            print_entry_context(symbol, result)
    elif len(entries) == 1:
        print("\nTechnical context")
        symbol, result = next(iter(entries.items()))
        print_entry_context(symbol, result)

    groups = (
        ("Extended moves", "Price is over 8% above its 20-day EMA or RSI is over 75.", extended),
        ("Uptrend intact without a qualifying pullback", "", intact),
        ("Long-term trend unconfirmed", "Price is at or below the 200-day average, or the average is flat or falling.", unconfirmed),
    )
    for heading, meaning, symbols in groups:
        if symbols:
            print(f"\n{heading}")
            if meaning:
                print(f"  {meaning}")
            print(f"  {', '.join(symbols)}")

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
