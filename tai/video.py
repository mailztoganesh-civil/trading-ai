"""Vertical 1080x1920 strategy video: idea, rules, real example trades playing out, results."""
import math, subprocess, textwrap
import cairocffi as cairo
from . import audio
from .develop import cut, periods
from .engine import stats
from .report import window
from .strategies import rules_for, LIB

W, H, FPS = 1080, 1920, 30
BG, INK, MUT, UP, DN, LINE = (.965, .97, .975), (.09, .12, .16), (.40, .44, .49), (.12, .37, .82), (.82, .19, .19), (.80, .83, .86)
ease = lambda x: 1 - (1 - min(max(x, 0), 1)) ** 3


class V:
    def __init__(s, path):
        s.sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H); s.c = cairo.Context(s.sf); s.n = 0; s.cues = []
        s.p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                                "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)

    def clear(s): s.c.set_source_rgb(*BG); s.c.paint()

    def text(s, t, x, y, size, col=INK, bold=False, a=1.0, right=False, maxw=None):
        c = s.c; c.select_font_face("DejaVu Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL); c.set_font_size(size)
        w = c.text_extents(t)[4]
        if maxw and w > maxw: c.set_font_size(size * maxw / w); w = maxw
        c.move_to(x - w if right else x, y); c.set_source_rgba(*col, a); c.show_text(t); return w

    def line(s, x1, y1, x2, y2, col, w=3, dash=(), a=1.0):
        c = s.c; c.set_source_rgba(*col, a); c.set_line_width(w); c.set_dash(list(dash)); c.move_to(x1, y1); c.line_to(x2, y2); c.stroke(); c.set_dash([])

    def emit(s, n=1):
        b = bytes(s.sf.get_data())
        for _ in range(n): s.p.stdin.write(b)
        s.n += n

    def cue(s, clip, after=0.0, speech=True): s.cues.append((s.n / FPS + after, clip, speech))

    def close(s):
        s.p.stdin.close()
        if s.p.wait(): raise RuntimeError("ffmpeg failed")


def intro(v, L, market, tf):
    title = textwrap.wrap(L["name"], 15); why = textwrap.wrap(L["why"], 34)
    a = audio.say(f"{L['name']}, on {audio.NAMES[market]}, using {tf} minute candles. {L['why']}"); v.cue(a, .4)
    for f in range(int(max(3.6, len(a) / audio.SR + 1) * FPS)):
        t = f / FPS; v.clear(); y = 620
        v.text(f"{market}  {tf}-minute", 90, y - 130, 46, MUT, a=ease(t * 2))
        for i, x in enumerate(title): v.text(x, 90, y + i * 118, 100, bold=True, a=ease(t * 2 - .3 * i), maxw=900)
        for i, x in enumerate(why): v.text(x, 90, y + len(title) * 118 + 40 + i * 64, 46, a=ease(t * 2 - 1.4), maxw=900)
        v.emit()


def rules(v, rs):
    wr = [textwrap.wrap(r, 31) for r in rs]; head = audio.say("The rules."); clips = [audio.say(f"{i}. {x}.") for i, x in enumerate(rs, 1)]
    v.cue(head, .2); at = []; z = max(.2, len(head) / audio.SR + .5)
    for a in clips: at.append(z); v.cue(a, z); z += max(1.1, len(a) / audio.SR + .3)
    n = int((z + .8) * FPS)
    for f in range(n):
        t = f / FPS; v.clear(); v.text("The rules", 90, 420, 76, bold=True); y = 580
        for i, ls in enumerate(wr):
            a = ease((t - at[i]) * 2.5)
            v.text(str(i + 1), 90, y, 60, UP, True, a)
            for k, x in enumerate(ls): v.text(x, 175, y + k * 62, 46, a=a, maxw=820)
            y += len(ls) * 62 + 66
        v.emit()


def trade(v, k, r, d, tf):
    i, j = window(r, d, tf, 26, 5); j = min(j, i + 110); w = d.iloc[i:j]; n = len(w); e, q = int(r.ent - i), min(int(r.ext - i), n - 1)
    lo, hi = min(w.low.min(), r.sl, r.tp if r.why == "TP" else r.entry), max(w.high.max(), r.sl, r.tp if r.why == "TP" else r.entry)
    pad = (hi - lo) * .06; lo -= pad; hi += pad; X0, X1, Y0, Y1 = 60, 1020, 560, 1390
    sx = (X1 - X0) / n; X = lambda z: X0 + (z + .5) * sx; Y = lambda p: Y1 - (p - lo) / (hi - lo) * (Y1 - Y0)
    o, h, l, c = (w[z].values for z in ("open", "high", "low", "close"))
    dg = 5 if r.entry < 10 else 3 if r.entry < 500 else 1
    ts = e / 14; speed = max(7, (q - e + 1) / 6)      # candles per second before / after entry
    T1 = ts; T2 = T1 + .9; T3 = T2 + (q - e + 1) / speed; T4 = T3 + 2.2
    verb = "buy" if r.side > 0 else "sell"; size = abs(r.R)
    a1 = audio.say(f"Example {k}. A {verb}."); a2 = audio.say({"TP": "The target is hit.", "SL": "The stop is hit.", "Time": "The trade is closed at the session end."}[r.why] + (" Almost break even." if size < .1 else f" A {'gain' if r.R > 0 else 'loss'} of {size:.1f} times the risk."))
    T1 = max(T1, len(a1) / audio.SR + .4); T2 = T1 + .9; T3 = T2 + (q - e + 1) / speed; T4 = T3 + max(2.2, len(a2) / audio.SR + .9)
    v.cue(a1, .2); v.cue(audio.ENTRY, T1, False); v.cue(audio.WIN if r.R > 0 else audio.LOSS, T3, False); v.cue(a2, T3 + .35)
    side = "Buy" if r.side > 0 else "Sell"; res = {"TP": "Target hit", "SL": "Stop hit", "Time": "Closed at session end"}[r.why]
    for f in range(int(T4 * FPS)):
        t = f / FPS; v.clear()
        pos = min(t * 14, e) if t < T1 else e if t < T2 else min(e + (t - T2) * speed, q + 1)
        if t >= T3: pos = min(q + 1 + (t - T3) * 14, n)
        v.text(f"Example {k}", 60, 300, 70, bold=True); v.text(f"{side}, {r.time:%d %b %Y}", 60, 372, 44, MUT)
        for g in range(5): v.line(X0, Y0 + (Y1 - Y0) * g / 4, X1, Y0 + (Y1 - Y0) * g / 4, LINE, 1.5)
        for z in range(min(n, math.ceil(pos))):
            p = min(pos - z, 1); cc, hh, ll = (o[z] + (c[z] - o[z]) * p, o[z] + (h[z] - o[z]) * min(1, p * 1.6), o[z] + (l[z] - o[z]) * min(1, p * 1.6))
            col = UP if cc >= o[z] else DN; x = X(z); v.line(x, Y(max(hh, cc)), x, Y(min(ll, cc)), col, max(2, sx * .13))
            v.c.set_source_rgb(*col); v.c.rectangle(x - sx * .34, min(Y(o[z]), Y(cc)), sx * .68, max(2.5, abs(Y(o[z]) - Y(cc)))); v.c.fill()
        if t >= T1:
            a = ease((t - T1) * 3); xe = X(e); end = xe + (X(min(max(pos, e + 1), q)) - xe + 40) * a
            v.c.save(); v.c.rectangle(X0, Y0 - 4, X1 - X0, Y1 - Y0 + 8); v.c.clip()
            v.line(xe, Y(r.sl), max(end, xe + 110 * a), Y(r.sl), DN, 4, (14, 9)); v.line(xe, Y(r.tp), max(end, xe + 110 * a), Y(r.tp), UP, 4, (14, 9)); v.c.restore()
            s = r.side; y = Y(l[e] if s > 0 else h[e]) + 14 * s; v.c.set_source_rgba(*INK, a)
            v.c.move_to(xe, y - 4 * s); v.c.line_to(xe - 20, y + 32 * s); v.c.line_to(xe + 20, y + 32 * s); v.c.close_path(); v.c.fill()
            v.text(str(k), xe - 12, y + (76 if s > 0 else -46), 38, bold=True, a=a)
            for z, (n1, val, col) in enumerate((("Entry", r.entry, INK), ("Stop", r.sl, DN), ("Target", r.tp, UP))):
                v.text(n1, 60 + z * 330, 1500, 38, MUT, a=a); v.text(f"{val:.{dg}f}", 60 + z * 330, 1556, 48, col, True, a, maxw=300)
        if t >= T3:
            v.c.new_path(); v.c.set_source_rgb(*INK); v.c.arc(X(q), Y(r.exit), 13, 0, 7); v.c.fill(); a = ease((t - T3) * 3)
            v.text(res, 60, 1670, 48, a=a); v.text(f"{r.R:+.2f} R", 1020, 1670, 64, UP if r.R > 0 else DN, True, a, right=True)
        v.emit()


def results(v, t, d, ver, start):
    u = t[t.time >= start]; later = len(u) > 1; u = u if later else t; s = stats(u); eq = [0, *u.R.cumsum()]; lo, hi = min(eq), max(eq); hi = hi if hi > lo else lo + 1
    X = lambda i: 90 + i / (len(eq) - 1) * 900; Y = lambda q: 1080 - (q - lo) / (hi - lo) * 440
    head = textwrap.wrap(ver.split(":")[0].capitalize(), 20); sub = textwrap.wrap(ver.split(": ")[-1].capitalize(), 36) if ":" in ver else []
    a = audio.say(f"{'On later data' if later else 'On the learning data'}, after costs: {s['n']} trades, a win rate of {s['win']:.0f} percent, and a profit factor of {s['pf']:.2f}. "
                  f"The worst drawdown was {s['dd']:.1f} times the risk per trade. Verdict: {ver.split(':')[0].lower()}. {ver.split(': ')[-1].capitalize()}. This is a backtest only, not financial advice."); v.cue(a, .4)
    for f in range(int(max(6.5, len(a) / audio.SR + 1.6) * FPS)):
        z = f / FPS; v.clear(); v.text("Later data, after costs" if later else "Learning data, after costs", 90, 380, 64, bold=True, maxw=900); v.text(f"{u.time.iloc[0]:%b %Y} to {u.time.iloc[-1]:%b %Y}", 90, 450, 44, MUT)
        v.line(90, Y(0), 990, Y(0), MUT, 2, (8, 8)); v.text("Result in R", 90, 575, 34, MUT)
        k = max(1, int(ease(z / 2.2) * (len(eq) - 1))); c = v.c; c.set_source_rgb(*UP); c.set_line_width(5); c.set_line_join(cairo.LINE_JOIN_ROUND); c.move_to(X(0), Y(0))
        for i in range(1, k + 1): c.line_to(X(i), Y(eq[i]))
        c.stroke(); a = ease((z - 1.6) * 2)
        for i, (n, x) in enumerate((("Trades", str(s["n"])), ("Win rate", f"{s['win']:.0f}%"), ("Profit factor", f"{s['pf']:.2f}"), ("Total", f"{s['total']:+.1f} R"), ("Max drawdown", f"{s['dd']:.1f} R"), ("Losing streak", str(s["streak"])))):
            x0, y0 = 90 + i % 3 * 310, 1190 + i // 3 * 150; v.text(n, x0, y0, 34, MUT, a=a); v.text(x, x0, y0 + 62, 54, bold=True, a=a, maxw=280)
        a = ease((z - 2.6) * 2)
        for i, x in enumerate(head): v.text(x, 90, 1520 + i * 62, 50, bold=True, a=a, maxw=900)
        for i, x in enumerate(sub): v.text(x, 90, 1520 + len(head) * 62 + i * 50, 40, a=a, maxw=900)
        v.text("Backtest only. Not financial advice.", 90, 1760, 34, MUT, a=a); v.emit()


def make(path, market, tf, name, params, t, d, ex, ver):
    import pathlib
    raw = pathlib.Path(str(path) + ".raw.mp4"); v = V(raw); L = LIB[name]
    intro(v, L, market, tf); rules(v, rules_for(name, params))
    for k, (_, r) in enumerate(ex.iterrows(), 1): trade(v, k, r, d, tf)
    results(v, t, d, ver, periods(d)[1]); v.close()
    audio.mux(raw, v.cues, v.n / FPS, path); raw.unlink(); pathlib.Path(str(raw) + ".wav").unlink()
