"""Rebuilds the dashboard lists from each run's own card.json, so runs that overlap can never clash."""
import json
from .data import ROOT

DOCS = ROOT / "docs"


def rebuild():
    c = sorted((json.loads(p.read_text()) for p in (DOCS / "runs").glob("*/card.json")), key=lambda r: r["id"], reverse=True)
    (DOCS / "runs.json").write_text(json.dumps(c, separators=(",", ":")))
    log = [dict(run=r["id"], market=r["market"], tf=r["tf"], strategy=r["strategy"], params=r["params"]) for r in reversed(c) if r["opened"]]
    (DOCS / "final_test_log.json").write_text(json.dumps(log, indent=1))


if __name__ == "__main__":
    rebuild()
