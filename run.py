#!/usr/bin/env python3
"""Trading AI command line.
  python run.py develop  --market XAUUSD --tf 15
  python run.py backtest --market NSXUSD --strategy session_momentum --params '{"move":3,"stop":3,"rr":3}'
Add --video for a strategy video. Results go to docs/runs/ and the dashboard."""
import argparse, datetime as dt, json, pathlib, sys
from tai.data import CFG, ROOT, load
from tai.develop import cut, develop, run
from tai.engine import stats
from tai.strategies import LIB, default
from tai import meta, report

ap = argparse.ArgumentParser(); ap.add_argument("task", choices=["develop", "backtest"])
ap.add_argument("--market", choices=list(CFG["markets"]), required=True); ap.add_argument("--tf", type=int, choices=[5, 15, 30, 60], default=15)
ap.add_argument("--strategy", choices=list(LIB), default="session_momentum"); ap.add_argument("--params", default=""); ap.add_argument("--video", action="store_true")
a = ap.parse_args()
if a.market == "NIFTY" and a.tf > 30: sys.exit("NIFTY's opening range is 30 minutes: use 5, 15 or 30-minute candles.")
if a.market in ("NSXUSD", "SPXUSD") and a.tf > 30: sys.exit("Index opening range is 30 minutes: use 5, 15 or 30-minute candles.")

d = load(a.market, a.tf); research = None
if a.task == "develop":
    research = develop(d); top = research[0][0]; name, params, ver = top["strategy"], top["params"], top["verdict"]
    if not top["final"]: ver = "NOTHING PASSED: no idea was good enough on this market and timeframe"
else:
    name, params = a.strategy, default(a.strategy)
    try: extra = json.loads(a.params or "{}")
    except json.JSONDecodeError: sys.exit('Settings must look like {"stop": 2, "rr": 3}')
    if not isinstance(extra, dict) or set(extra) - set(params) or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and x >= 0 for x in extra.values()):
        sys.exit(f"{name} accepts these number settings: {list(params)}")
    params |= extra
    ver = None
t = run(d, name, params)
if research and not top["final"]:      # keep periods this idea did not reach closed
    t = t[t.time < report.periods(d)[2 if top["check"] else 1]].reset_index(drop=True)
ver = ver or report.verdict(t, d)
if len(t) < 5: sys.exit("Fewer than 5 trades: nothing to report. Loosen the settings.")

rid = f"{dt.datetime.now(dt.timezone.utc):%Y%m%d-%H%M%S}-{a.task}-{a.market}-{a.tf}m"; out = ROOT / "docs" / "runs" / rid; out.mkdir(parents=True)
ex = report.build(out, a.market, a.tf, name, params, t, d, ver, research, a.video)
if a.video:
    from tai import video; video.make(out / "video.mp4", a.market, a.tf, name, params, t, d, ex, ver)
f = ROOT / "docs" / "runs.json"; runs = json.loads(f.read_text()) if f.exists() else []
u = stats(t[t.time >= report.periods(d)[1]])
runs.insert(0, dict(id=rid, date=f"{dt.date.today()}", task=a.task, market=a.market, tf=a.tf, strategy=LIB[name]["name"], params=params, verdict=ver, trades=u["n"], pf=round(u["pf"], 2), dd=round(u["dd"], 1), video=a.video, **report.card(t, research)))
f.write_text(json.dumps(runs, indent=1)); meta.write()
# every look at the final period is logged, because repeated looks make it less trustworthy
lg = ROOT / "docs" / "final_test_log.json"; log = json.loads(lg.read_text()) if lg.exists() else []
if not research or any(r['final'] for r in research[0]): log.append(dict(run=rid, market=a.market, tf=a.tf, strategy=name, params=params)); lg.write_text(json.dumps(log, indent=1))
print(f"{ver}\n{LIB[name]['name']} {params}")
for n, x in zip(("Learning", "Check", "Final"), cut(t, d)): print(f"{n:9}", {k: round(v, 3) for k, v in stats(x).items()})
print("Report:", out.relative_to(ROOT) / "index.html")
