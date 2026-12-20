"""Strategy research: every idea is reported, weak ones are dropped, and the final period is opened once."""
import itertools, math
import pandas as pd
from .data import CFG
from .engine import simulate, stats
from .strategies import LIB, signals


def periods(d):
    a, b, _ = CFG["split"]; n = len(d)
    i, j = int(n * a), int(n * (a + b))
    return d.index[0], d.index[i], d.index[j], d.index[-1]


def cut(t, d):
    _, x, y, _ = periods(d)
    return t[t.time < x], t[(t.time >= x) & (t.time < y)], t[t.time >= y]


def run(d, name, p):
    s, sl = signals(d, name, p)
    return simulate(d, s, sl, p["rr"])


def neighbours(grid, combo):
    keys = list(grid)
    for k in range(len(keys)):
        i = grid[keys[k]].index(combo[k])
        for j in (i - 1, i + 1):
            if 0 <= j < len(grid[keys[k]]):
                yield combo[:k] + (grid[keys[k]][j],) + combo[k + 1:]


def develop(d):
    q = CFG["rules"]; _, x, _, _ = periods(d)
    learn = d[d.index < x]           # the search physically cannot see later data
    rows = []; trials = 0
    for name, L in LIB.items():
        grid = L["grid"]; res = {}
        for c in itertools.product(*grid.values()):
            res[c] = stats(run(learn, name, dict(zip(grid, c)))); trials += 1
        ok = {}
        for c, s in res.items():
            nb = [res[k]["exp"] > 0 for k in neighbours(grid, c)]
            if s["n"] >= q["train_min_trades"] and s["pf"] >= q["train_min_pf"] and sum(nb) / len(nb) >= q["neighbour_share"]:
                ok[c] = s
        pool = ok or {c: s for c, s in res.items() if s["n"] >= q["train_min_trades"]} or res
        best = max(pool, key=lambda c: pool[c]["t"])
        row = dict(strategy=name, params=dict(zip(grid, best)), train=res[best], check=None, final=None, unseen_t=None,
                   verdict="Dropped: no stable edge in learning data" if not ok else "")
        if ok:
            _, c2, c3 = cut(run(d, name, row["params"]), d)
            row["check"] = v = stats(c2)
            if v["n"] < q["check_min_trades"] or v["pf"] < q["check_min_pf"]:
                row["verdict"] = "Dropped: failed the check period"
            else:
                row["final"] = f = stats(c3); row["unseen_t"] = stats(pd.concat([c2, c3]))["t"]
                if f["n"] >= q["final_min_trades"] and f["pf"] >= q["final_min_pf"] and row["unseen_t"] >= q["unseen_min_t"]:
                    row["verdict"] = "PASSED: ready for demo testing"
                elif f["pf"] > 1 and f["n"] >= q["final_min_trades"]:
                    row["verdict"] = "WATCH: positive but not proven"
                else:
                    row["verdict"] = "Dropped: failed the final test"
        rows.append(row)
    rank = lambda r: (r["verdict"].startswith("PASSED"), r["verdict"].startswith("WATCH"), r["final"] is not None, r["check"] is not None, r["train"]["t"])
    rows.sort(key=rank, reverse=True)
    return rows, trials, math.sqrt(2 * math.log(trials))
