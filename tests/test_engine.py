import numpy as np, pandas as pd, pytest
from tai.data import prepare
from tai.engine import simulate, stats
from tai.strategies import LIB, default, signals


def frame(rows, start="2024-01-02 08:00"):
    i = pd.date_range(start, periods=len(rows), freq="15min", tz="Europe/London")
    d = prepare(pd.DataFrame(rows, columns=["open", "high", "low", "close"], index=i, dtype=float), "XAUUSD", 15)
    d["cost"] = 0.1
    return d


def one(rows, side=1, sl=98, rr=2, **k):
    d = frame(rows, **k); s = np.zeros(len(d)); s[0] = side
    return simulate(d, s, np.full(len(d), float(sl)), rr)


def test_entry_next_open_and_target():
    t = one([(99, 101, 99, 100), (100, 101, 99.5, 100), (100, 105, 100, 104)]).iloc[0]
    assert t.entry == 100 and t.exit == 104 and t.why == "TP" and t.R == pytest.approx((4 - .1) / 2)

def test_stop_wins_when_both_hit():
    t = one([(99, 101, 99, 100), (100, 110, 90, 100), (100, 100, 100, 100)]).iloc[0]
    assert t.why == "SL" and t.R == pytest.approx(-2.1 / 2)

def test_gap_through_stop_fills_at_open():
    t = one([(99, 101, 99, 100), (100, 101, 99, 100), (95, 96, 94, 95)]).iloc[0]
    assert t.exit == 95 and t.R == pytest.approx(-5.1 / 2)

def test_short():
    t = one([(99, 101, 99, 100), (100, 101, 95, 96), (96, 96, 96, 96)], side=-1, sl=102).iloc[0]
    assert t.exit == 96 and t.R == pytest.approx(3.9 / 2)

def test_closed_at_flat_time():
    t = one([(100, 101, 99, 100)] * 60, start="2024-01-02 15:00").iloc[0]
    assert t.why == "Time" and t.exit_time.strftime("%H:%M") == "20:30"

def test_stats():
    s = stats(pd.DataFrame({"R": [1, -1, -1, 2.]}))
    assert s["pf"] == 1.5 and s["dd"] == 2 and s["streak"] == 2

@pytest.mark.parametrize("name", LIB)
def test_no_future_data(name):
    """Signals must not change when later candles are removed."""
    r = np.random.default_rng(1); n = 6000
    c = 2000 + r.normal(0, 2, n).cumsum(); o = np.r_[2000, c[:-1]]
    d0 = pd.DataFrame(dict(open=o, high=np.maximum(o, c) + r.exponential(1, n), low=np.minimum(o, c) - r.exponential(1, n), close=c),
                      index=pd.date_range("2024-01-02", periods=n, freq="15min", tz="Europe/London"))
    d = prepare(d0, "XAUUSD", 15); s, sl = signals(d, name, default(name))
    assert (s != 0).sum() > 5
    for k in (3000, 3037, 3051, 4444, 5020):
        s2, sl2 = signals(d.iloc[:k], name, default(name))
        assert np.array_equal(s[:k], s2)
        on = s2 != 0
        assert np.allclose(sl[:k][on], sl2[on])

@pytest.mark.parametrize("name", LIB)
def test_rules_text(name):
    from tai.strategies import rules_for
    assert not any("{" in r for r in rules_for(name, default(name)))
