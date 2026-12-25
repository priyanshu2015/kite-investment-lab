"""Shared daily candle loading for Kite, cached data, and demos."""
import json
import re
import subprocess
import time
from datetime import timedelta
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

IST = ZoneInfo("Asia/Kolkata")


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
                    resolved = resolved.get("matches", resolved.get("instruments", [resolved]))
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
