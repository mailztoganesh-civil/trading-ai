"""Writes docs/meta.json, so the dashboard always offers exactly the markets, strategies and settings in the code."""
import json
from .data import CFG, ROOT
from .strategies import LIB, default

NAMES = dict(XAUUSD="Gold", NSXUSD="Nasdaq 100", SPXUSD="S&P 500", BTCUSD="Bitcoin", NIFTY="Nifty 50")
SETTINGS = dict(stop="Stop size", trend="Trend filter", rr="Target", buffer="Stop buffer", fast="Fast average", n="Candles looked at", width="Band width", size="Candle size", move="Move needed")


def build():
    return dict(
        markets=[dict(id="ALL", name="All markets", short=False, years="")] + [dict(id=k, name=NAMES.get(k, f"{k[:3]}/{k[3:]}"), short=k in ("NSXUSD", "SPXUSD", "NIFTY"), years=f"{m['years'][0]} to {m['years'][1]}") for k, m in CFG["markets"].items()],
        strategies=[dict(id=k, name=s["name"], why=s["why"], grid=s["grid"], default=default(k)) for k, s in LIB.items()], settings=SETTINGS)


def write():
    (ROOT / "docs" / "meta.json").write_text(json.dumps(build(), indent=1))
