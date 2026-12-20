"""Strategy library. Each strategy: fn(d, **params) -> (side, stop). Use only data up to and including the current bar.
Add a new one by writing a function and an entry in LIB. Keep to 3-4 settings."""
import numpy as np, pandas as pd


def _first_per_day(d, sig):
    """Keep only the day's first signal inside trading hours."""
    s = pd.Series(np.where(d.can, sig, 0), d.index)
    seen = (s != 0).astype(int).groupby(d.day.values).cumsum()
    return np.where(seen == 1, s, 0)


def _range(d):
    """Session range high/low, available only after the range window has closed."""
    g = d.day.values
    hi = d.high.where(d.inrange).groupby(g).cummax().groupby(g).ffill()
    lo = d.low.where(d.inrange).groupby(g).cummin().groupby(g).ffill()
    return hi.where(~d.inrange), lo.where(~d.inrange)


def _trend(d, n):
    if not n:
        return np.ones(len(d), bool), np.ones(len(d), bool)
    e = d.close.ewm(span=n, adjust=False, min_periods=n).mean()
    return (d.close > e).values, (d.close < e).values


def range_breakout(d, stop, trend, rr):
    hi, lo = _range(d); up, dn = _trend(d, trend)
    s = _first_per_day(d, np.where((d.close > hi) & up, 1, np.where((d.close < lo) & dn, -1, 0)))
    w = (hi - lo) * stop
    return s, np.where(s == 1, hi - w, lo + w)


def range_sweep(d, buffer, trend, rr):
    hi, lo = _range(d); up, dn = _trend(d, trend); g = d.day.values
    a = d.where(~d.inrange)
    dh, dl = a.high.groupby(g).cummax(), a.low.groupby(g).cummin()   # extreme made since the range closed
    long = (d.low < lo) & (d.close > lo) & up
    short = (d.high > hi) & (d.close < hi) & dn
    s = _first_per_day(d, np.where(long & ~short, 1, np.where(short & ~long, -1, 0)))
    return s, np.where(s == 1, dl - buffer * d.atr, dh + buffer * d.atr)


def sma_pullback(d, fast, trend, stop, rr):
    f, w = d.close.rolling(fast).mean(), d.close.rolling(fast * 2).mean(); up, dn = _trend(d, trend)
    long = (f > w) & (d.low <= f) & (d.close > f) & (d.close > d.open) & up
    short = (f < w) & (d.high >= f) & (d.close < f) & (d.close < d.open) & dn
    s = np.where(long, 1, np.where(short, -1, 0))
    return s, d.close - s * stop * d.atr


def channel_trend(d, n, stop, rr):
    hi, lo = d.high.rolling(n).max().shift(), d.low.rolling(n).min().shift()
    s = np.where(d.close > hi, 1, np.where(d.close < lo, -1, 0))
    return s, d.close - s * stop * d.atr


def band_reversal(d, n, width, stop, rr):
    m, sd = d.close.rolling(n).mean(), d.close.rolling(n).std()
    z = (d.close - m) / sd; p = z.shift()
    s = np.where((p < -width) & (z > -width), 1, np.where((p > width) & (z < width), -1, 0))
    return s, d.close - s * stop * d.atr


def candle_range(d, size, trend, rr):
    """CRT: big candle, next candle sweeps one side and closes back inside."""
    up, dn = _trend(d, trend); ph, pl = d.high.shift(), d.low.shift()
    big = (ph - pl) > size * d.atr.shift()
    long = big & (d.low < pl) & (d.close > pl) & (d.high <= ph) & up
    short = big & (d.high > ph) & (d.close < ph) & (d.low >= pl) & dn
    s = np.where(long, 1, np.where(short, -1, 0))
    return s, np.where(s == 1, d.low, d.high)


def session_momentum(d, move, stop, rr):
    g = d.day.values
    start = d.open.where(d.can).groupby(g).transform("first")   # masked below until it exists
    start = start.where(d.can.groupby(g).cummax())
    x = (d.close - start) / d.atr
    s = _first_per_day(d, np.where(x > move, 1, np.where(x < -move, -1, 0)))
    return s, d.close - s * stop * d.atr


LIB = {
    "range_breakout": dict(fn=range_breakout, name="Session range breakout", why="New volume at the session open pushes price out of the quiet range.",
        rules=["Mark the high and low of the opening range", "Enter when a candle closes outside it (first one only)", "Stop at {stop} of the range width, target {rr} times the risk", "Close everything before the session ends"],
        grid=dict(stop=[0.5, 0.75, 1.0], trend=[0, 100, 200], rr=[1.0, 1.5, 2.0, 3.0])),
    "range_sweep": dict(fn=range_sweep, name="Range sweep reversal", why="Price takes the stops beyond the range, finds no follow-through and returns.",
        rules=["Mark the high and low of the opening range", "Wait for a wick beyond it that closes back inside", "Enter against the sweep, stop {buffer} ATR beyond the extreme, target {rr} times the risk", "Close everything before the session ends"],
        grid=dict(buffer=[0.1, 0.3, 0.6], trend=[0, 100, 200], rr=[1.0, 1.5, 2.0, 3.0])),
    "sma_pullback": dict(fn=sma_pullback, name="SMA pullback", why="Trends pause at the average before they continue.",
        rules=["{fast}-candle average above the one twice as long = uptrend", "Price dips to the fast average", "Enter when the candle closes back above it", "Stop {stop} ATR away, target {rr} times the risk (mirror for sells)"],
        grid=dict(fast=[9, 14, 20], trend=[0, 100, 200], stop=[1.0, 1.5, 2.0], rr=[1.0, 2.0, 3.0])),
    "channel_trend": dict(fn=channel_trend, name="Channel breakout", why="A new high or low after a long time often starts a trend.",
        rules=["Mark the highest high and lowest low of the last {n} candles", "Enter when a candle closes beyond it", "Stop {stop} ATR away, target {rr} times the risk", "Close everything before the session ends"],
        grid=dict(n=[20, 40, 80], stop=[1.0, 2.0, 3.0], rr=[1.0, 2.0, 3.0])),
    "band_reversal": dict(fn=band_reversal, name="Band reversal", why="A stretched move snaps back to the average.",
        rules=["Draw bands {width} deviations around the {n}-candle average", "Wait for a close outside the band", "Enter when price closes back inside", "Stop {stop} ATR away, target {rr} times the risk"],
        grid=dict(n=[20, 40], width=[1.5, 2.0, 2.5], stop=[1.0, 2.0, 3.0], rr=[1.0, 1.5, 2.0])),
    "candle_range": dict(fn=candle_range, name="Candle range (CRT)", why="The next candle takes liquidity beyond a big candle, then fails back inside.",
        rules=["Find a candle larger than {size} ATR and mark its high and low", "Next candle sweeps one side and closes back inside", "Enter against the sweep, stop at its extreme", "Target {rr} times the risk"],
        grid=dict(size=[1.0, 1.5, 2.0], trend=[0, 100, 200], rr=[1.0, 1.5, 2.0, 3.0])),
    "session_momentum": dict(fn=session_momentum, name="Session momentum", why="A strong early move shows which side is in control for the day.",
        rules=["Note the price when trading hours start", "Wait for a move of more than {move} ATR away from it", "Enter in the direction of that move", "Stop {stop} ATR away, target {rr} times the risk"],
        grid=dict(move=[1.0, 2.0, 3.0], stop=[1.0, 2.0, 3.0], rr=[1.0, 2.0, 3.0])),
}


def default(name):
    return {k: v[len(v) // 2] for k, v in LIB[name]["grid"].items()}


def signals(d, name, p):
    s, sl = LIB[name]["fn"](d, **p)
    return np.asarray(s), np.asarray(sl, float)


def rules_for(name, p):
    r = [x.format(**p) for x in LIB[name]["rules"]]
    if p.get("trend"):
        r.insert(-1, f"Buy only above the {p['trend']}-candle average, sell only below it")
    if not any("session ends" in x for x in r):
        r.append("Close everything before the session ends")
    return r
