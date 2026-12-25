"""Compare indices, individual stocks, and baskets with a benchmark."""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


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


def run_rotation(frames, bench, sectors, symbols, args, run, mode, report):
    long, short = args.long, args.short
    if bench not in frames:
        report["rotation_errors"] = {"benchmark": "Unavailable"}
        return {}
    histories, errors = rotation(frames, bench, sectors, long, short)
    report["rotation_errors"] = errors
    for name, series in histories.items():
        x, y = series.iloc[-1]
        report["rotation"][name] = {
            "date": str(series.index[-1].date()),
            "rs_pct": float(x),
            "momentum_pct": float(y),
            "stage": stage(x, y),
            "previous_week_stage": stage(*series.iloc[-6]),
            "members": sectors[name],
            "previous_session_stage": stage(*series.iloc[-2]),
        }
    if histories:
        title = f"Rotation vs {bench} • {mode} • {frames[bench].index[-1].date()}"
        plot_rotation(histories, run / "rotation.png", title, long, short)
        pd.DataFrame(report["rotation"]).T.to_csv(run / "rotation.csv")
    return histories
