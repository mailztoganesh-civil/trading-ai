"""Phone-friendly HTML report, PDF copy and trade list."""
import base64, html, io, json
import numpy as np, pandas as pd
import matplotlib, matplotlib.transforms; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from .data import CFG
from .develop import cut, periods
from .engine import stats
from .strategies import LIB, rules_for

UP, DN, INK, MUT = "#1f5fd0", "#d03030", "#1a1a1a", "#777777"
plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999", "figure.facecolor": "white"})


def equity_fig(t, d):
    fig, (a, b) = plt.subplots(2, 1, figsize=(8, 5.6), height_ratios=[3, 1], sharex=True, layout="constrained")
    eq = np.r_[0, t.R.cumsum()]; x = [d.index[0], *t.exit_time]
    a.plot(x, eq, color=UP, lw=1.5); a.axhline(0, color="#999999", lw=.8)
    a.set_title("Total result in R (1 R = amount risked per trade)", loc="left", fontsize=11, pad=22)
    b.fill_between(x, eq - np.maximum.accumulate(eq), 0, color=DN, alpha=.45, lw=0); b.set_title("Drawdown in R", loc="left", fontsize=11)
    p = periods(d)
    for s, e, n in zip(p[:-1], p[1:], ("Learning", "Check", "Final test")):
        a.text(s + (e - s) / 2, 1.02, n, transform=a.get_xaxis_transform(), ha="center", color=MUT, fontsize=10)
    for s in p[1:3]:
        a.axvline(s, color="#999999", ls="--", lw=.9); b.axvline(s, color="#999999", ls="--", lw=.9)
    return fig


def year_fig(t):
    y = t.groupby(t.time.dt.year).R.sum()
    fig, a = plt.subplots(figsize=(8, 2.9), layout="constrained")
    r = a.bar(y.index.astype(str), y, color=[UP if v >= 0 else DN for v in y], width=.6)
    a.bar_label(r, [f"{v:+.0f}" for v in y], padding=3); a.axhline(0, color="#999999", lw=.8); a.margins(y=.2)
    a.set_title("Result by year in R", loc="left", fontsize=11)
    return fig


def pick_examples(t, d):
    """Latest win, latest loss and latest other trade: never only winners."""
    z = cut(t, d)[2]; z = z if len(z) >= 10 else t
    ids = [g.index[-1] for g in (z[z.R > 0], z[z.R <= 0]) if len(g)]
    rest = z.drop(ids)
    return t.loc[sorted(ids + ([rest.index[-1]] if len(rest) else []))]


def window(r, d, tf, before=24, after=10):
    return int(max(0, r.ent - before)), int(min(len(d), r.ext + after))


def trades_fig(ex, d, tf):
    fig, ax = plt.subplots(len(ex), 1, figsize=(8, 3.5 * len(ex)), layout="constrained", squeeze=False)
    for k, (a, (_, r)) in enumerate(zip(ax[:, 0], ex.iterrows()), 1):
        i, j = window(r, d, tf); w = d.iloc[i:j]; x = np.arange(len(w)); c = np.where(w.close >= w.open, UP, DN)
        a.vlines(x, w.low, w.high, color=c, lw=.9)
        a.bar(x, np.maximum((w.close - w.open).abs(), (w.high.max() - w.low.min()) * .002), bottom=w[["open", "close"]].min(axis=1), color=c, width=.68)
        e, q = r.ent - i, r.ext - i
        for v, col in ((r.sl, DN), (r.tp, UP)):
            a.hlines(v, e, q + .5, color=col, ls="--", lw=1.2)
        b = w.low.iloc[e] if r.side > 0 else w.high.iloc[e]      # marker sits outside the entry candle
        a.plot(e, b, marker="^" if r.side > 0 else "v", ms=9, color=INK, zorder=5, transform=a.transData + matplotlib.transforms.ScaledTranslation(0, -r.side * .12, fig.dpi_scale_trans))
        a.annotate(str(k), (e, b), xytext=(0, -r.side * 22), textcoords="offset points", weight="bold", ha="center", va="center")
        a.scatter(q, r.exit, s=45, color=INK, zorder=5)
        s = max(1, len(w) // 6); a.set_xticks(x[::s], [z.strftime("%H:%M") for z in w.index[::s]])
        a.set_title(f"{k}. {'Buy' if r.side > 0 else 'Sell'} {r.time:%d %b %Y %H:%M}, closed by {r.why}: {r.R:+.2f} R", loc="left", fontsize=11)
    return fig


def b64(fig):
    f = io.BytesIO(); fig.savefig(f, format="png", dpi=130); return base64.b64encode(f.getvalue()).decode()


CSS = """body{font:16px/1.5 system-ui,sans-serif;color:#1a1a1a;background:#fff;margin:0 auto;max-width:860px;padding:20px 16px 60px}
h1{font-size:1.5rem;line-height:1.25;margin:0 0 4px}h2{font-size:1.15rem;margin:32px 0 8px}.m{color:#666}.v{border:1px solid #bbb;padding:12px 14px;margin:16px 0}
.s{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:.92rem;font-variant-numeric:tabular-nums}th,td{border-bottom:1px solid #ddd;padding:7px 8px;text-align:right;white-space:nowrap}
th:first-child,td:first-child{text-align:left}td.w{white-space:normal;text-align:left;min-width:170px}img,video{width:100%;height:auto}video{max-width:340px;display:block}a{color:#1f5fd0}"""

HEAD = ["Trades", "Win %", "Profit factor", "Avg R", "Total R", "Max drawdown R", "Losing streak"]
cells = lambda s: ["closed"] + ["-"] * 6 if not s["n"] else [f"{s['n']}", f"{s['win']:.0f}", f"{s['pf']:.2f}", f"{s['exp']:+.3f}", f"{s['total']:+.1f}", f"{s['dd']:.1f}", f"{s['streak']}"]


def table(head, rows, wide=()):
    e = lambda x: html.escape(str(x))
    return "<div class=s><table><tr>" + "".join(f"<th>{e(h)}</th>" for h in head) + "</tr>" + "".join(
        "<tr>" + "".join(f"<td{' class=w' if i in wide else ''}>{e(c)}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows) + "</table></div>"


def verdict(t, d):
    """For a plain backtest. The user may have seen this data before, so it can never say more than 'worth a demo test'."""
    a, b, c = map(stats, cut(t, d)); u = stats(t[t.time >= periods(d)[1]])
    if u["n"] < 60: return "NOT ENOUGH TRADES in the later periods to judge"
    if b["pf"] > 1.05 and c["pf"] > 1.10 and u["t"] >= CFG["rules"]["unseen_min_t"]: return "PASSED the number checks: worth a demo test"
    if b["pf"] > 1 and c["pf"] > 1: return "WATCH: positive but not proven, could still be luck"
    return "FAILED: no reliable edge after costs"


def build(out, market, tf, name, params, t, d, ver, research=None, video=False):
    L = LIB[name]; m = CFG["markets"][market]; parts = cut(t, d); p = periods(d)
    ex = pick_examples(t, d) if len(t) else t
    pr = ", ".join(f"{k} {v}" for k, v in params.items())
    cost = f"{m['cost']} price units" if "cost" in m else f"{m['cost_pct']}% of price"
    title = f"{L['name']} on {market}, {tf}-minute"
    per = [[f"{n} ({a:%b %Y} to {b:%b %Y})", *cells(stats(x))] for n, x, a, b in zip(("Learning", "Check", "Final test"), parts, p[:-1], p[1:])]
    per.append(["All", *cells(stats(t))])
    unseen = t[t.time >= p[1]]
    stress = [[f"{k}x cost", *cells(stats(unseen.assign(R=unseen.R - (k - 1) * (unseen.side * (unseen.exit - unseen.entry) / (unseen.entry - unseen.sl).abs() - unseen.R))))] for k in (1, 1.5, 2)] if len(unseen) else []
    why = [[k, len(g), f"{g.R.mean():+.2f}"] for k, g in t.groupby("why")]
    figs = [("Equity curve", equity_fig(t, d)), ("By year", year_fig(t)), ("Example trades", trades_fig(ex, d, tf))] if len(t) else []
    h = [f"<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>{title}</title><style>{CSS}</style>",
         f"<p><a href='../../index.html'>All reports</a></p><h1>{title}</h1><div class=m>Settings: {pr}</div><div class=v><b>{html.escape(ver)}</b></div>"]
    if research:
        rows, trials, luck = research
        f = lambda s: "not reached" if s is None else f"{s['pf']:.2f} ({s['n']})"
        h += ["<h2>All ideas tested</h2>", f"<p>{trials} setting combinations were tried. The number shown is profit factor, with trades in brackets. Later periods stay closed for ideas that fail earlier ones. "
              f"The details below are for the top-ranked idea{'' if rows[0]['final'] else ', which did not get through, so treat them as a record and not a recommendation'}.</p>",
              table(["Idea", "Learning", "Check", "Final test", "Result"], [[LIB[r["strategy"]]["name"], f(r["train"]), f(r["check"]), f(r["final"]), r["verdict"]] for r in rows], (4,))]
    h += [f"<h2>The idea</h2><p>{L['why']}</p><ol>" + "".join(f"<li>{x}</li>" for x in rules_for(name, params)) + "</ol>",
          "<h2>Results after costs</h2>", table(["Period", *HEAD], per),
          f"<p>Cost used: {cost} per round trip.</p>"]
    if len(unseen): h += ["<h2>If your costs are higher</h2><p>Later periods only.</p>", table(["Cost", *HEAD], stress)]
    for n, g in figs: h.append(f"<h2>{n}</h2><img alt='{n}' src='data:image/png;base64,{b64(g)}'>")
    if video: h.append("<h2>Strategy video</h2><video controls playsinline preload=metadata src=video.mp4></video>")
    h += ["<h2>How trades closed</h2>", table(["Closed by", "Trades", "Avg R"], why),
          "<h2>How it was tested</h2><ul><li>Entry at the next candle's open after the signal, one position at a time, all trades closed the same day.</li><li>If a candle touches both stop and target, the stop is counted.</li>"
          "<li>Prices are from free data, not your broker. News spreads and slippage can be worse than the fixed cost used.</li><li>Past results do not promise future profit. Demo test first.</li></ul>",
          "<p><a href='trades.csv'>All trades (CSV)</a><br><a href='report.pdf'>PDF report</a></p></html>"]
    (out / "index.html").write_text("\n".join(h))
    c = t.drop(columns=["sig", "ent", "ext"]).rename(columns={"why": "closed_by"}); c["side"] = np.where(c.side > 0, "Buy", "Sell"); c["R"] = c.R.round(3)
    c[["time", "side", "entry", "sl", "tp", "exit_time", "exit", "closed_by", "R"]].to_csv(out / "trades.csv", index=False, float_format="%.6g")
    with PdfPages(out / "report.pdf") as pdf:
        fig = plt.figure(figsize=(8.27, 11.69)); fig.text(.08, .94, title, size=16, weight="bold"); fig.text(.08, .918, f"Settings: {pr}", color=MUT); fig.text(.08, .885, ver, weight="bold")
        a = fig.add_axes([.08, .70, .86, .15]); a.axis("off")
        q = a.table([[r[0].split(" (")[0], *r[1:]] for r in per], colLabels=["Period", "Trades", "Win %", "PF", "Avg R", "Total R", "Max DD R", "Streak"], loc="center", edges="horizontal"); q.auto_set_font_size(False); q.set_fontsize(10); q.scale(1, 1.6)
        body = [L["why"], ""] + [f"{i}. {x}" for i, x in enumerate(rules_for(name, params), 1)] + ["", f"Cost per round trip: {cost}. Stop counted first if both are touched.", "Past results do not promise future profit. Demo test first."]
        fig.text(.08, .67, "\n".join(body), va="top", linespacing=1.7)
        if research:
            fig.text(.08, .40, f"All ideas tested ({research[1]} setting combinations)", weight="bold")
            fig.text(.08, .385, "\n".join(f"{LIB[r['strategy']]['name']}: {r['verdict']}" for r in research[0]), va="top", linespacing=1.7, size=10)
        pdf.savefig(fig); plt.close(fig)
        for _, g in figs: pdf.savefig(g)
    plt.close("all")
    return ex
