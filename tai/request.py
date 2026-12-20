"""Turns a phone request (dashboard issue or Actions form) into a run.py command. Blank values get safe defaults."""
import json, os, re, subprocess, sys
from .data import CFG, ROOT
from .strategies import LIB

DEFAULT = dict(task="develop", market="XAUUSD", tf="15", strategy="session_momentum", params="{}", video="true")


def parse(body):
    """Only known keys are read, and every value is checked against a fixed list."""
    r = dict(DEFAULT)
    for k, v in re.findall(r"^[ \t]*(\w+)[ \t]*:[ \t]*(.*?)[ \t]*$", (body or "").replace("\r", ""), re.M):
        if k in r and v: r[k] = v
    for k, ok in dict(task=["develop", "backtest"], market=[*CFG["markets"], "ALL"], tf=["5", "15", "30", "60"], strategy=list(LIB), video=["true", "false"]).items():
        if r[k] not in ok: raise ValueError(f"{k} must be one of: {', '.join(ok)}")
    try: p = json.loads(r["params"])
    except json.JSONDecodeError: raise ValueError('params must look like {"stop": 2, "rr": 3}')
    if not isinstance(p, dict): raise ValueError('params must look like {"stop": 2, "rr": 3}')
    return r


def commands(r):
    """One command, or one per market for ALL (index markets stop at 30 minutes; videos are skipped to keep it quick)."""
    if r["market"] != "ALL": return [argv(r)]
    return [argv({**r, "market": m, "video": "false"}) for m in CFG["markets"] if not (r["tf"] == "60" and m in ("NSXUSD", "SPXUSD", "NIFTY"))]


def argv(r):
    a = [r["task"], "--market", r["market"], "--tf", r["tf"]]
    if r["task"] == "backtest": a += ["--strategy", r["strategy"], "--params=" + r["params"]]
    return a + (["--video"] if r["video"] == "true" else [])


if __name__ == "__main__":
    body = os.environ.get("BODY") or "\n".join(f"{k}: {os.environ.get(k.upper(), '')}" for k in DEFAULT)
    try: r = parse(body)
    except ValueError as e: sys.exit(f"Request not understood. {e}")
    codes = []
    for c in commands(r):
        print("\nRequest:", " ".join(c), flush=True)
        codes.append(subprocess.run([sys.executable, str(ROOT / "run.py"), *c]).returncode)
    if len(codes) > 1: print(f"\n{codes.count(0)} of {len(codes)} markets finished. More markets tried means a single good result is more likely to be luck.")
    sys.exit(0 if 0 in codes else 1)
