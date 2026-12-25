"""Indicators shared by the entry and reversal strategies."""
import numpy as np
import pandas as pd


def rsi14(c):
    g=c.diff().clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    l=(-c.diff().clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+g/l.replace(0,np.nan))
    rsi=rsi.mask((l==0)&(g>0),100).mask((l==0)&(g==0),50)
    return rsi


def indicators(d):
    c = d.close
    return pd.DataFrame({"sma50":c.rolling(50).mean(),"sma200":c.rolling(200).mean(),"ema20":c.ewm(span=20,adjust=False).mean(),"rsi":rsi14(c)})
