"""初稿。強勢股優先，其次底背離、持續走升。頂背離獨立保留。"""
import numpy as np
from scan_stocks import ema, dif, liquid

MOM = ["強勢+站穩+大量", "開漲+站穩", "開漲+大量", "開漲", "底背離", "持續走升", "頂背離"]


def pattern(df):
    c, o = df.Close, df.Open
    x, y, z = c.iat[-1], c.iat[-2], c.iat[-3]
    a = x < o.iat[-2] > z and o.iat[-1] > max(y, o.iat[-2])
    b = x > y < z and x > z
    k = x < y < z and c.iat[-4] > c.iat[-5] > c.iat[-6]
    return x > y > z or a or b or k


def divergence(df, top):
    prices = df.High if top else df.Low
    win = prices.rolling(11, center=True)
    pivots = np.flatnonzero(prices.eq(win.max() if top else win.min()))
    if len(pivots) < 2:
        return False
    a, b = pivots[-2:]
    line = dif(df.Close)
    if top:
        return prices.iat[b] > prices.iat[a] and 0 < line.iat[b] < line.iat[a]
    return prices.iat[b] < prices.iat[a] and line.iat[a] < line.iat[b] < 0


def falling(df, minimum):
    if len(df) < minimum:
        return False
    df = df.tail(200)
    c = df.Close
    return (c.iat[-1] < c.iat[-2] < c.iat[-3]
            and c.iat[-1] < ema(c, 5).iat[-1] and divergence(df, True))


def draft(symbol, daily, h4, cap):
    listed = symbol.endswith(".TW")
    if len(daily) < 60 or (listed and not liquid(daily, strict=True)):
        return []
    df = daily.tail(200)
    c = df.Close
    e5, e10, e20 = [ema(c, n) for n in (5, 10, 20)]
    bull = (e5 > e10) & (e10 > e20)
    result = []
    if bull.tail(3).all() and pattern(df):
        stable = (c > ema(c, 52)).tail(3).all()
        heavy = df.Volume.iat[-1] > df.Volume.iloc[-11:-1].mean()
        result.append(MOM[(0 if stable else 2) + (0 if heavy else 1)])
    elif listed:
        if len(df) >= 200 and pattern(df) and c.iat[-1] > e5.iat[-1]*1.01 and divergence(df, False):
            result.append(MOM[4])
        elif (bull & (c > e5*1.01)).tail(5).all():
            result.append(MOM[5])
    if listed and (falling(df, 200) or falling(h4, 80)) and cap(symbol) > 100_000_000_000:
        result.append(MOM[6])
    return result
