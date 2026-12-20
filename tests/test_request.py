import json, pytest
from tai import meta
from tai.data import ROOT
from tai.request import argv, parse


def test_blank_form_uses_defaults():
    assert argv(parse("task: \nmarket: \ntf: \nstrategy: \nparams: \nvideo: ")) == ["develop", "--market", "XAUUSD", "--tf", "15", "--video"]
    assert parse(None)["task"] == "develop"

def test_dashboard_request():
    r = parse('task: backtest\r\nmarket: SPXUSD\r\ntf: 30\r\nstrategy: sma_pullback\r\nparams: {"rr":2}\r\nvideo: false')
    assert argv(r) == ["backtest", "--market", "SPXUSD", "--tf", "30", "--strategy", "sma_pullback", '--params={"rr":2}']

@pytest.mark.parametrize("bad", ["market: GOLD; rm -rf /", "task: --help", "params: [1]", "params: $(id)", "tf: 7"])
def test_bad_values_rejected(bad):
    with pytest.raises(ValueError): parse(bad)

def test_dashboard_options_match_code():
    assert json.loads((ROOT / "docs/meta.json").read_text()) == json.loads(json.dumps(meta.build()))

def test_all_markets():
    from tai.request import commands
    c = commands(parse("task: develop\nmarket: ALL\ntf: 60\nvideo: true"))
    assert len(c) == 9 and not any("--video" in x for x in c)
    assert len(commands(parse("market: ALL\ntf: 15"))) == 12
