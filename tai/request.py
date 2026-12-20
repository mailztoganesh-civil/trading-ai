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
    for k, ok in dict(task=["develop", "backtest"], market=list(CFG["markets"]), tf=["5", "15", "30", "60"], strategy=list(LIB), video=["true", "false"]).items():
        if r[k] not in ok: raise ValueError(f"{k} must be one of: {', '.join(ok)}")
    try: p = json.loads(r["params"])
    except json.JSONDecodeError: raise ValueError('params must look like {"stop": 2, "rr": 3}')
    if not isinstance(p, dict): raise ValueError('params must look like {"stop": 2, "rr": 3}')
    return r


def argv(r):
    a = [r["task"], "--market", r["market"], "--tf", r["tf"]]
    if r["task"] == "backtest": a += ["--strategy", r["strategy"], "--params=" + r["params"]]
    return a + (["--video"] if r["video"] == "true" else [])


if __name__ == "__main__":
    body = os.environ.get("BODY") or "\n".join(f"{k}: {os.environ.get(k.upper(), '')}" for k in DEFAULT)
    try: r = parse(body)
    except ValueError as e: sys.exit(f"Request not understood. {e}")
    print("Request:", " ".join(argv(r)), flush=True)
    sys.exit(subprocess.run([sys.executable, str(ROOT / "run.py"), *argv(r)]).returncode)
