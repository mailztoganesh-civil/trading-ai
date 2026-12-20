"""Trade simulator. Deliberately pessimistic:
signal on bar close -> entry at NEXT bar open; if SL and TP are both inside one bar the SL is taken;
a gap through the stop fills at the worse open price; costs are charged on every trade;
one position at a time; everything is closed at the session's flat time."""
import numpy as np, pandas as pd
from numba import njit


@njit(cache=True)
def _sim(o, h, l, c, day, flat, cost, side, sl, rr):
    out = []
    n = len(o); i = 0
    while i < n - 1:
        s = side[i]
        if s == 0 or not np.isfinite(sl[i]) or flat[i] or day[i + 1] != day[i] or flat[i + 1]:
            i += 1; continue
        e = i + 1
        entry = o[e]; risk = s * (entry - sl[i])
        if risk < 3 * cost[i]:      # stop too close: costs would eat the trade
            i += 1; continue
        tp = entry + s * rr * risk
        j = e; why = 0
        while True:
            if j > e and day[j] != day[j - 1]:     # no data at flat time: leave at last price seen
                j -= 1; x = c[j]; why = 2; break
            if j > e and s * (o[j] - sl[i]) <= 0:
                x = o[j]; why = 0; break
            if (s == 1 and l[j] <= sl[i]) or (s == -1 and h[j] >= sl[i]):
                x = sl[i]; why = 0; break
            if (s == 1 and h[j] >= tp) or (s == -1 and l[j] <= tp):
                x = tp; why = 1; break
            if flat[j] or j == n - 1:
                x = c[j]; why = 2; break
            j += 1
        out.append((i, e, j, s, entry, sl[i], tp, x, (s * (x - entry) - cost[i]) / risk, why))
        i = max(j, i + 1)
    return out


COLS = ["sig", "ent", "ext", "side", "entry", "sl", "tp", "exit", "R", "why"]


def simulate(d, side, sl, rr):
    side = np.where(d.can.values, np.asarray(side, float), 0).astype(np.int64)
    r = _sim(*(d[k].values.astype(np.float64) for k in ("open", "high", "low", "close")), d.day.values.astype(np.int64),
             d.flat.values, d.cost.values.astype(np.float64), side, np.asarray(sl, np.float64), float(rr))
    t = pd.DataFrame(r, columns=COLS)
    t["time"] = d.index[t.ent.values.astype(int)] if len(t) else pd.Series(dtype="datetime64[ns]")
    t["exit_time"] = d.index[t.ext.values.astype(int)] if len(t) else pd.Series(dtype="datetime64[ns]")
    t["why"] = t.why.map({0: "SL", 1: "TP", 2: "Time"})
    return t


def stats(t):
    R = t.R.values if len(t) else np.array([])
    n = len(R)
    if n < 2:
        return dict(n=n, win=0.0, pf=0.0, exp=0.0, total=float(R.sum()), dd=0.0, t=0.0, streak=0)
    g, b = R[R > 0].sum(), -R[R < 0].sum()
    eq = np.r_[0, R.cumsum()]
    streak = k = 0
    for r in R:
        k = k + 1 if r < 0 else 0
        streak = max(streak, k)
    return dict(n=n, win=float((R > 0).mean() * 100), pf=float(g / b) if b else 99.0, exp=float(R.mean()), total=float(R.sum()),
                dd=float((np.maximum.accumulate(eq) - eq).max()), t=float(R.mean() / R.std(ddof=1) * n ** .5), streak=streak)
