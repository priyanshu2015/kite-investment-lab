"""Detect pullback reversals independently of the long-term trend."""
from strategies.indicators import rsi14


def detect_reversal(d, min_dip=5, max_dip=20, *, rsi=None):
    if len(d) < 21:
        raise ValueError("Need at least 21 complete daily candles for reversal detection")
    c = d.close
    if rsi is None:
        rsi = rsi14(c)
    prior_peak=d.high.iloc[-21:-1].max()
    dip=(1-d.low.iloc[-11:-1].min()/prior_peak)*100
    # Ensure peak occurred before the trough, using high/low dates.
    peak_time=d.high.iloc[-21:-1].idxmax()
    trough_time=d.low.iloc[-11:-1].idxmin()
    pullback=min_dip<=dip<=max_dip and peak_time<trough_time
    breakout_level=d.high.iloc[-6:-1].max()
    breakout=bool(c.iloc[-1]>breakout_level)
    rsi_ok=bool(rsi.iloc[-1] > 50 and rsi.iloc[-1] > rsi.iloc[-4])
    avg_volume=d.volume.iloc[-21:-1].mean()
    vol_ratio=float(d.volume.iloc[-1]/avg_volume) if avg_volume>0 else None
    volume_ok=None if vol_ratio is None else vol_ratio>=1.2
    # Compare volume on down-close sessions in two equal windows.
    recent_volume = d.volume.iloc[-10:]
    down_volume = recent_volume.where(c.diff().iloc[-10:] < 0, 0)
    previous_down_volume = down_volume.iloc[:5].sum()
    down_day_volume_change = None
    if recent_volume.gt(0).all() and previous_down_volume > 0:
        down_day_volume_change = float((down_volume.iloc[5:].sum() / previous_down_volume - 1) * 100)
    selling_pressure_easing = bool(
        pullback and down_day_volume_change is not None and down_day_volume_change < 0
        and rsi.iloc[-1] > rsi.iloc[-4]
    )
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
    return {
        "reversal_signal": reversal,
        "technical_reversal_candidate": qualifying,
        "pullback_pct": float(dip),
        "qualifying_pullback": bool(pullback),
        "prior_5day_high": float(breakout_level),
        "breakout": breakout,
        "rsi_confirmation": rsi_ok,
        "volume_ratio": vol_ratio,
        "volume_confirmation": volume_ok,
        "down_day_volume_change_pct": down_day_volume_change,
        "selling_pressure_easing": selling_pressure_easing,
        "hammer": hammer,
        "bullish_engulfing": engulfing,
        "recent_swing_low": float(d.low.iloc[-11:].min()),
    }
