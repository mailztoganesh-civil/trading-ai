"""Loads candles from GR's forex-data and nifty-data repos and adds session columns."""
import json, os, pathlib
import numpy as np, pandas as pd

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config.json").read_text())
RAW = "https://raw.githubusercontent.com/mailztoganesh-civil"


def _src(repo, path):
    """Local clone if TAI_DATA points to one, otherwise straight from GitHub."""
    base = os.environ.get("TAI_DATA")
    if base and (p := pathlib.Path(base) / repo / path).exists():
        return str(p)
    return f"{RAW}/{repo}/HEAD/{path}"


def mins(hhmm):
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def load(market, tf=15):
    m = CFG["markets"][market]
    if market == "NIFTY":
        d = pd.read_csv(_src("nifty-data", "data/futures/NIFTY_FUT_1min_all.csv"))
        # this file stamps the END of each minute; shift to bar-open time
        d.index = (pd.to_datetime(d.pop("datetime")) - pd.Timedelta(minutes=1)).dt.tz_localize(m["tz"])
        d = d.between_time("09:15", "15:29")
    else:
        parts = [pd.read_csv(_src("forex-data", f"data/{market}/5m/{y}.csv.gz")) for y in range(m["years"][0], m["years"][1] + 1)]
        d = pd.concat(parts)
        d.index = pd.to_datetime(d.pop("Datetime")).dt.tz_localize("UTC").dt.tz_convert(m["tz"])
    d.columns = [c.lower() for c in d.columns]
    d = d[["open", "high", "low", "close"]].astype(float).sort_index()
    d = d[~d.index.duplicated()]
    return prepare(d, market, tf)


def prepare(d, market, tf):
    m = CFG["markets"][market]
    d = d.resample(f"{tf}min", origin="start_day", label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    bad = (d.high < d[["open", "close"]].max(axis=1)) | (d.low > d[["open", "close"]].min(axis=1)) | (d.low <= 0)
    d = d[~bad].copy()
    t = d.index
    d["min"] = t.hour * 60 + t.minute
    d["day"] = (t.tz_localize(None).normalize() - pd.Timestamp("2000-01-01")).days
    pc = d.close.shift()
    tr = np.maximum(d.high - d.low, np.maximum((d.high - pc).abs(), (d.low - pc).abs()))
    d["atr"] = tr.ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    end = d["min"] + tf  # a bar's signal is known at its close
    d["can"] = (end >= mins(m["trade"][0])) & (end <= mins(m["trade"][1]))
    d["flat"] = end >= mins(m["flat"])
    d["inrange"] = (d["min"] >= mins(m["range"][0])) & (end <= mins(m["range"][1]))
    d["cost"] = m["cost"] if "cost" in m else d.close * m["cost_pct"] / 100
    return d
