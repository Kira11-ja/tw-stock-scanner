"""Colab 上行。各條件依序判斷，只取第一個命中。"""
MACD = ["1. 信號反轉-底背離", "2. 信號反轉-回升", "3. 機會入場", "4. 重新起漲", "5. 空中加油"]


def ema(series, span):
    return series.ewm(span=span, adjust=False).mean()


def dif(close):
    return ema(close, 12) - ema(close, 26)


def liquid(df, strict=False):
    if len(df) < 3:
        return False
    last = df.tail(3)
    volume = last.Volume >= 1_000_000
    value = last.Volume * last.Close >= 30_000_000
    return (volume & value).all() if strict else (volume | value).any()


def main_category(df, h4):
    c = df.Close
    month = c.resample("ME").last().dropna()
    if len(c) < 100 or len(month) < 26 or dif(month).iat[-1] <= 0:
        return None
    week = dif(c.resample("W-FRI").last().dropna()).iat[-1]
    line = dif(c)
    d, prev = line.iat[-1], line.iat[-2]
    signal = ema(line, 9).iat[-1]
    limit = c.iat[-1] * .015
    if week < 0 and d > -limit and d > signal:
        if (c.tail(3).min() <= c.tail(20).min() * 1.005
                and line.tail(3).min() > line.tail(20).min()):
            return MACD[0]
        if prev < d < 0:
            return MACD[1]
    if week > 0 and d > 0:
        if d > signal and len(h4) > 26:
            fast = dif(h4.Close)
            h, slow = fast.iat[-1], ema(fast, 9).iat[-1]
            hl = h4.Close.iat[-1] * .015
            if h > fast.iat[-2]:
                if h > 0 and (h > slow or (h < slow and h <= hl)):
                    return MACD[2]
                if -hl < h < 0 and h > slow:
                    return MACD[3]
        if d > prev and (d > signal or (d < signal and d <= limit)):
            return MACD[4]
    return None
