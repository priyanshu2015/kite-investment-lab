"""Read-only Kite research tool. Run with Python 3.10+."""
import argparse
import json
import re
import subprocess
import time
from datetime import datetime, date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

IST = ZoneInfo("Asia/Kolkata")
ROOT = Path(__file__).resolve().parent

def kite(*args):
    try:
        p = subprocess.run(["kite", "--json", *args], capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        raise ValueError("Kite CLI not found; install it and check PATH.") from None
    if p.returncode:
        raise ValueError(f"Kite command failed ({p.returncode}): {' '.join(args[:2])}. Check kite doctor, session, symbol or rate limit.")
    obj = json.loads(p.stdout)
    if isinstance(obj, dict) and obj.get("status") == "error":
        raise ValueError("Kite returned an error; check session and command.")
    return obj.get("data", obj) if isinstance(obj, dict) else obj

def parse_candles(raw):
    if isinstance(raw, dict):
        raw = raw.get("candles")
    if not isinstance(raw, list) or not raw:
        raise ValueError("No candle rows")
    if isinstance(raw[0], dict):
        df = pd.DataFrame(raw).rename(columns={"date":"time","timestamp":"time"})
        df = df[["time","open","high","low","close","volume"]]
    else:
        df = pd.DataFrame([r[:6] for r in raw], columns=["time","open","high","low","close","volume"])
    stamps = pd.to_datetime(df.pop("time"), utc=True, errors="raise", format="mixed").dt.tz_convert(IST)
    df.index = pd.DatetimeIndex(stamps.dt.date, name="date")
    df = df.astype(float).sort_index()
    if df.index.has_duplicates or not np.isfinite(df.to_numpy()).all():
        raise ValueError("Duplicate timestamps or nonfinite candles")
    if (df[["open","high","low","close"]] <= 0).any().any() or (df.volume < 0).any():
        raise ValueError("Invalid price or volume")
    if (df.high < df[["open","close","low"]].max(axis=1)).any() or (df.low > df[["open","close","high"]].min(axis=1)).any():
        raise ValueError("Inconsistent OHLC")
    return df

class Data:
    def __init__(self, end, demo, cache, out):
        self.end, self.demo, self.cache, self.out = end, demo, cache, out
        self.memo = {}
    def get(self, symbol):
        if symbol in self.memo:
            return self.memo[symbol]
        if not re.fullmatch(r"[A-Z]+:[A-Za-z0-9 &._+\-]+", symbol):
            raise ValueError("Use an exact exchange-qualified symbol, such as NSE:INFY")
        if self.demo:
            import hashlib
            rng = np.random.default_rng(int.from_bytes(hashlib.sha256(symbol.encode()).digest()[:4],"little"))
            idx = pd.bdate_range(end=self.end, periods=285, name="date")
            r = rng.normal(.0005, .012, len(idx))
            close = 100 * np.exp(np.cumsum(r))
            op = close * rng.uniform(.99,1.01,len(idx))
            df = pd.DataFrame({"open":op,"high":np.maximum(op,close)*1.01,"low":np.minimum(op,close)*.99,"close":close,"volume":rng.integers(100000,500000,len(idx))},index=idx)
        else:
            import hashlib
            key = hashlib.sha256(symbol.encode()).hexdigest()[:16]
            path = self.out / "cache" / f"{key}_{self.end}.json"
            if self.cache and path.exists():
                raw = json.loads(path.read_text())
                df = parse_candles(raw)
            else:
                resolved = kite("market","resolve",symbol,"--limit","0")
                if isinstance(resolved, dict):
                    resolved = resolved.get("instruments", [resolved])
                ex, sym = symbol.split(":",1)
                matches = [r for r in resolved if r.get("exchange")==ex and r.get("tradingsymbol")==sym]
                if len(matches) != 1:
                    raise ValueError(f"Exact symbol resolution returned {len(matches)} matches")
                token = str(matches[0]["instrument_token"])
                time.sleep(.4)
                start = self.end - timedelta(days=440)
                raw = kite("historical","candles","--instrument-token",token,"--interval","day","--from",f"{start} 00:00:00","--to",f"{self.end} 23:59:59")
                df = parse_candles(raw)
                path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(json.dumps(raw))
        df = df.loc[:pd.Timestamp(self.end)]
        if df.empty or (self.end-df.index[-1].date()).days > 7:
            raise ValueError("Missing or stale data (>7 calendar days)")
        self.memo[symbol] = df
        return df

def load_all(data, symbols):
    frames, errors = {}, {}
    for symbol in dict.fromkeys(symbols):
        try:
            frames[symbol] = data.get(symbol)
        except (ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
            errors[symbol] = str(e)
    return frames, errors

def rotation(frames, benchmark, sectors, long=40, short=10):
    b = frames[benchmark].close
    histories, errors = {}, {}
    for name, syms in sectors.items():
        try:
            if not syms or len(set(syms))!=len(syms):
                raise ValueError("Empty group or duplicate constituent")
            p = pd.concat([frames[s].close.rename(s) for s in syms],axis=1).reindex(b.index)
            # Refuse gaps in the most recent window rather than forward-fill.
            # Older gaps may be due to IPOs; use only the contiguous suffix.
            bad = p.isna().any(axis=1)
            if bad.any():
                p = p.iloc[np.flatnonzero(bad.to_numpy())[-1]+1:]
            if len(p)<long+21:
                raise ValueError("Insufficient aligned candles (need long window + 21)")
            basket = (1+p.pct_change(fill_method=None).mean(axis=1)).fillna(1).cumprod()
            ratio = basket / b.reindex(basket.index)
            h = pd.DataFrame({"rs":(ratio/ratio.shift(long)-1)*100,
                              "mom":(ratio/ratio.shift(short)-1)*100}).dropna()
            histories[name] = h
        except (KeyError,ValueError) as e:
            errors[name] = str(e)
    return histories, errors

def stage(x,y):
    if x>=0: return "Leading" if y>=0 else "Weakening"
    return "Improving" if y>=0 else "Lagging"

def plot_rotation(histories, file, title, long, short):
    fig,ax=plt.subplots(figsize=(12,8),layout="constrained")
    ax.axhline(0,color="#64748b",lw=1); ax.axvline(0,color="#64748b",lw=1)
    for i,(name,h) in enumerate(histories.items()):
        tail=h.iloc[-21::5]
        color=plt.get_cmap("tab20")(i%20)
        ax.plot(tail.rs,tail.mom,"o-",color=color,alpha=.67,ms=4)
        ax.scatter(tail.rs.iloc[-1],tail.mom.iloc[-1],s=75,color=color,label=name,zorder=5)
        ax.annotate("",xy=(tail.rs.iloc[-1],tail.mom.iloc[-1]),xytext=(tail.rs.iloc[-2],tail.mom.iloc[-2]),arrowprops={"arrowstyle":"->","color":color})
    for x,y,t in [(0.02,.97,"IMPROVING"),(.98,.97,"LEADING"),(.02,.03,"LAGGING"),(.98,.03,"WEAKENING")]:
        ax.text(x,y,t,transform=ax.transAxes,ha="left" if x<.5 else "right",va="top" if y>.5 else "bottom",color="#64748b",fontweight="bold")
    ax.set(xlabel=f"{long}-session relative performance (%)",ylabel=f"{short}-session relative performance (%)",title=title)
    ax.legend(loc="upper left",bbox_to_anchor=(1,1),frameon=False)
    ax.grid(alpha=.15); fig.savefig(file,dpi=160); plt.close(fig)

def indicators(d):
    c=d.close
    g=c.diff().clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    l=(-c.diff().clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+g/l.replace(0,np.nan))
    rsi=rsi.mask((l==0)&(g>0),100).mask((l==0)&(g==0),50)
    return pd.DataFrame({"sma50":c.rolling(50).mean(),"sma200":c.rolling(200).mean(),"ema20":c.ewm(span=20,adjust=False).mean(),"rsi":rsi})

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
    prior_peak=d.high.iloc[-21:-1].max()
    dip=(1-d.low.iloc[-11:-1].min()/prior_peak)*100
    # Ensure peak occurred before the trough, using high/low dates.
    peak_time=d.high.iloc[-21:-1].idxmax()
    trough_time=d.low.iloc[-11:-1].idxmin()
    pullback=min_dip<=dip<=max_dip and peak_time<trough_time
    breakout_level=d.high.iloc[-6:-1].max()
    breakout=bool(c.iloc[-1]>breakout_level)
    rsi_ok=bool(z.rsi>50 and z.rsi>a.rsi.iloc[-4])
    avg_volume=d.volume.iloc[-21:-1].mean()
    vol_ratio=float(d.volume.iloc[-1]/avg_volume) if avg_volume>0 else None
    volume_ok=None if vol_ratio is None else vol_ratio>=1.2
    regime=ma_regime(c,a)
    trend=regime["above_200"] and regime["sma200_rising"]
    extension=float((c.iloc[-1]/z.ema20-1)*100)
    stretched=bool(extension>8 or z.rsi>75)
    rs=None
    if benchmark is not None:
        p=pd.concat([c.rename("c"),benchmark.close.rename("b")],axis=1).dropna()
        if len(p)>=41 and p.index[-1]==d.index[-1]==benchmark.index[-1]:
            rel=p.c/p.b
            rs=float((rel.iloc[-1]/rel.iloc[-41]-1)*100)
    today, prev = d.iloc[-1], d.iloc[-2]
    body=abs(today.close-today.open)
    span=today.high-today.low
    lower=min(today.open,today.close)-today.low
    upper=today.high-max(today.open,today.close)
    hammer=bool(span>0 and body>0 and lower>=2*body and upper<=body and body/span<=.35)
    engulfing=bool(prev.close<prev.open and today.close>today.open and today.open<=prev.close and today.close>=prev.open)
    # Detect recovery independently of primary trend and distinguish quality of evidence.
    price_momentum=bool(breakout and rsi_ok)
    qualifying=bool(pullback and price_momentum)
    if qualifying and volume_ok is True: reversal="Volume-confirmed dip reversal"
    elif qualifying and volume_ok is None: reversal="Dip reversal; volume unavailable"
    elif qualifying: reversal="Dip reversal; volume confirmation incomplete"
    elif price_momentum: reversal="Momentum breakout; no qualifying dip"
    elif pullback: reversal="Pullback; confirmation incomplete"
    else: reversal="No qualifying reversal"
    if stretched: status="Extended; review chase risk"
    elif not trend and qualifying:
        status="Early recovery candidate; primary trend unconfirmed"
    elif not trend and (regime["above_50"] or regime["above_200"]):
        status="Recovery watch; primary trend unconfirmed"
    elif not trend: status="Long-term trend not intact"
    elif qualifying and volume_ok is True: status="Pullback reversal candidate"
    elif qualifying and volume_ok is None: status="Reversal candidate; volume unavailable"
    elif pullback: status="Pullback; confirmation incomplete"
    else: status="Trend intact; no qualifying dip setup"
    return {"date":str(d.index[-1].date()),"close":float(c.iloc[-1]),"sma50":float(z.sma50),
            "sma200":float(z.sma200),"ema20":float(z.ema20),"rsi14":float(z.rsi),
            "trend_intact":trend,**regime,"reversal_signal":reversal,"technical_reversal_candidate":qualifying,"pullback_pct":float(dip),"qualifying_pullback":bool(pullback),
            "prior_5day_high":float(breakout_level),"breakout":breakout,"rsi_confirmation":rsi_ok,
            "volume_ratio":vol_ratio,"volume_confirmation":volume_ok,"ema20_extension_pct":extension,
            "extended":stretched,"relative_strength_40d_pct":rs,"hammer":hammer,"bullish_engulfing":engulfing,"status":status,
            "recent_swing_low":float(d.low.iloc[-11:].min())}

def plot_entry(d, result, file, title):
    a=indicators(d); p=d.tail(120); a=a.reindex(p.index)
    fig,axes=plt.subplots(3,1,figsize=(11,8),sharex=True,gridspec_kw={"height_ratios":[3,1,1]},layout="constrained")
    ax=axes[0]; ax.plot(p.index,p.close,label="Close",color="#0f766e",lw=2)
    for k,color in [("ema20","#7c3aed"),("sma50","#ea580c"),("sma200","#475569")]:
        ax.plot(a.index,a[k],label=k,color=color,lw=1.2)
    ax.axhline(result["prior_5day_high"],ls="--",color="#2563eb",label="Prior 5-day high")
    ax.set_title(title+" | "+result["status"]); ax.legend(ncol=3,fontsize=9)
    axes[1].bar(p.index,p.volume,color="#94a3b8"); axes[1].set_ylabel("Volume")
    axes[2].plot(a.index,a.rsi,color="#7c3aed"); axes[2].axhline(50,ls="--",color="#64748b"); axes[2].set(ylabel="RSI 14",ylim=(0,100))
    fig.savefig(file,dpi=150); plt.close(fig)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("strategy",choices=["rotation","reversal","entry","all"])
    parser.add_argument("--config",type=Path,default=ROOT/"universe.json")
    parser.add_argument("--symbols",nargs="+",help="Exact symbols for reversal/entry; default: configured universe")
    parser.add_argument("--benchmark",help="Benchmark symbol override")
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
    args=parser.parse_args()
    if args.as_of>=datetime.now(IST).date(): parser.error("Use a past IST date; partial daily candles are excluded")
    if not 0<args.short<args.long or not 0<args.min_dip<args.max_dip: parser.error("Invalid lookbacks or dip bounds")
    if args.csv:
        if args.strategy not in ("entry","reversal") or args.demo: parser.error("--csv works only with entry/reversal and without --demo")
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
        print(run); print(result["status"],"|",result["ma_regime"],"|",result["reversal_signal"])
        return
    config=json.loads(args.config.read_text()); sectors=config["sectors"]
    bench=args.benchmark or config["benchmark"]
    universe=list(dict.fromkeys(s for ss in sectors.values() for s in ss))
    symbols=args.symbols or universe
    needed=[bench]+(universe if args.strategy in ["rotation","all"] else [])+(symbols if args.strategy!="rotation" else [])
    args.output.mkdir(parents=True,exist_ok=True)
    data=Data(args.as_of,args.demo,args.cache,args.output)
    frames, errors=load_all(data,needed)
    mode="DEMO synthetic" if args.demo else "Kite historical"
    run=args.output/f"{'demo' if args.demo else 'kite'}_{args.as_of}_{datetime.now(IST).strftime('%H%M%S_%f')}"
    run.mkdir()
    report={"source":mode,"requested_as_of":str(args.as_of),"benchmark":bench,"data_errors":errors,"rotation":{},"entry":{}}
    if args.strategy in ["rotation","all"]:
        if bench not in frames:
            report["rotation_errors"]={"benchmark":"Unavailable"}
        else:
            h,errs=rotation(frames,bench,sectors,args.long,args.short)
            report["rotation_errors"]=errs
            for name,series in h.items():
                x,y=series.iloc[-1]
                px,py=series.iloc[-6]
                report["rotation"][name]={"date":str(series.index[-1].date()),"rs_pct":float(x),"momentum_pct":float(y),"stage":stage(x,y),"previous_week_stage":stage(px,py),"members":sectors[name]}
            if h:
                plot_rotation(h,run/"rotation.png",f"Sector rotation • {mode} • {frames[bench].index[-1].date()}",args.long,args.short)
                pd.DataFrame(report["rotation"]).T.to_csv(run/"rotation.csv")
    if args.strategy!="rotation":
        for sym in symbols:
            if sym not in frames: continue
            try:
                result=assess(frames[sym],frames.get(bench),args.min_dip,args.max_dip)
                report["entry"][sym]=result
                if args.symbols or args.strategy=="entry" or result["technical_reversal_candidate"]:
                    safe=re.sub(r"[^A-Za-z0-9_-]","_",sym)
                    plot_entry(frames[sym],result,run/f"{safe}.png",f"{sym} • {mode} • {result['date']}")
            except ValueError as e: errors[sym]=str(e)
        if report["entry"]: pd.DataFrame(report["entry"]).T.to_csv(run/"entry.csv")
    (run/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(run)
    for name,r in report["rotation"].items(): print(f"{name:22} {r['stage']:12} RS {r['rs_pct']:+6.2f}%  MOM {r['momentum_pct']:+6.2f}%")
    for sym,r in report["entry"].items(): print(f"{sym:22} {r['status']}")
    if errors or report.get("rotation_errors"): print("Warnings: inspect report.json for missing or invalid data.")
    if not (report["rotation"] or report["entry"]): raise SystemExit(1)

if __name__=="__main__": main()
