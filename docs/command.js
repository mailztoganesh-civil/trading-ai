// Turns a spoken or typed sentence into a request. Plain rules, no AI service. Used by index.html and by tests/command.test.js.
(function (root) {
  const MARKETS = {
    ALL: ["all markets", "every market", "all the markets", "all pairs", "every pair", "everything", "all market"], XAUUSD: ["xauusd", "xau usd", "xau", "gold"], NSXUSD: ["nsxusd", "nasdaq 100", "nasdaq", "nas 100", "nq", "us 100"],
    SPXUSD: ["spxusd", "s and p 500", "s&p 500", "s & p 500", "snp 500", "sp 500", "s and p", "s&p", "spx", "us 500"], BTCUSD: ["btcusd", "btc usd", "bitcoin", "bit coin", "btc"], NIFTY: ["nifty 50", "nifty", "nifti"],
    EURUSD: ["eurusd", "eur usd", "euro dollar", "euro us dollar", "euro usd", "euro"], GBPUSD: ["gbpusd", "gbp usd", "pound dollar", "pound usd", "cable", "pound"], USDJPY: ["usdjpy", "usd jpy", "dollar yen", "usd yen", "yen"],
    AUDUSD: ["audusd", "aud usd", "aussie dollar", "australian dollar", "aussie"], USDCAD: ["usdcad", "usd cad", "dollar cad", "canadian dollar", "dollar canadian", "cad"], USDCHF: ["usdchf", "usd chf", "swiss franc", "dollar swiss", "swiss"], NZDUSD: ["nzdusd", "nzd usd", "new zealand dollar", "kiwi dollar", "kiwi"]
  };
  const STRATEGIES = {
    range_sweep: ["range sweep reversal", "range sweep", "sweep reversal", "liquidity sweep", "sweep"], range_breakout: ["session range breakout", "range breakout", "asian breakout", "asian range", "opening range", "session breakout", "range break out"],
    sma_pullback: ["sma pullback", "sma pull back", "moving average pullback", "moving average", "pullback", "pull back", "sma"], channel_trend: ["channel breakout", "channel break out", "channel trend", "channel", "donchian"],
    band_reversal: ["band reversal", "bollinger band", "bollinger", "mean reversion", "band"], candle_range: ["candle range theory", "candle range", "crt", "c r t"], session_momentum: ["session momentum", "momentum"]
  };
  const SET = { rr: "target|reward|risk reward|1 to|one to", stop: "stop loss|stop", trend: "trend filter|trend", move: "move needed|move", fast: "fast average|fast", width: "band width|width", size: "candle size of|big candle|size", buffer: "buffer", n: "channel length|length|lookback|look back" };
  const ONES = { zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10, fourteen: 14, fifteen: 15, twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, eighty: 80 };

  function clean(s) {
    s = " " + s.toLowerCase().replace(/[^a-z0-9.&: ]/g, " ").replace(/(\d)\.(?!\d)/g, "$1 ").replace(/(^|[^\d])\.(?!\d)/g, "$1 ") + " ";
    for (const [w, n] of Object.entries(ONES)) s = s.replace(new RegExp(`\\b${w}\\b`, "g"), n);
    return s.replace(/\b(\d+) point (\d+)\b/g, "$1.$2").replace(/\b(\d+) and a half\b/g, "$1.5").replace(/\b1 ?[:] ?(\d)/g, "1 to $1").replace(/\s+/g, " ");
  }
  // longest name wins, and matched words are removed so "range" in one name cannot trigger another
  function find(s, table) {
    let best = null;
    for (const [id, words] of Object.entries(table)) for (const w of words) if (s.includes(` ${w} `) && (!best || w.length > best.w.length)) best = { id, w };
    return best;
  }

  function parse(text, meta) {
    let s = clean(text); const notes = [], cut = w => { s = s.replace(` ${w} `, " ").replace(/\s+/g, " "); };
    if (/ (stop|cancel|never mind|nevermind) $/.test(s) && s.trim().split(" ").length < 3) return { type: "cancel" };
    const wantsRun = / (run|test|back ?test|find|develop|start|check|try|search|discover|make|create) /.test(s.replace(/ back test /g, " backtest "));
    let tf = null, m;
    if ((m = s.match(/ (\d+) ?(?:minutes?|mins?|m) /))) { tf = +m[1]; cut(m[0].trim()); }
    else if ((m = s.match(/ m ?(5|15|30) /))) { tf = +m[1]; cut(m[0].trim()); }
    else if ((m = s.match(/ (?:1 hour|an hour|hourly|1h|h1|1 hr|hour) /))) { tf = 60; cut(m[0].trim()); }
    const everyStrategy = / (all|every)( the)? strateg(y|ies) /.test(s);
    const st = everyStrategy ? null : find(s, STRATEGIES); if (st) cut(st.w);
    const all = find(s, { ALL: MARKETS.ALL }), one = find(s, { ...MARKETS, ALL: [] }), mk = one || all; if (mk) cut(mk.w);
    const video = / (no|without|skip)( a| the)? video /.test(s) ? false : / video /.test(s) ? true : null;

    if (!wantsRun && !st && / (show|open|see|list|read|tell|what|result|results|report|reports|last|latest|status) /.test(s)) {
      if (/ (status|running|finished|done) /.test(s)) return { type: "status" };
      if (/ (what|tell) /.test(s) && !/ (results?|reports?|last|latest) /.test(s)) return { type: "unknown" };
      if (/ (read|tell|what|last|latest) /.test(s)) return { type: "read", market: mk && mk.id != "ALL" ? mk.id : null };
      return { type: "show", market: mk && mk.id != "ALL" ? mk.id : null };
    }
    if (!wantsRun && !st && !mk) return { type: "unknown" };
    if (!mk) return { type: "ask", need: "market", text };
    if (tf != null && ![5, 15, 30, 60].includes(tf)) return { type: "ask", need: "tf", text, got: tf };
    const r = { type: "run", task: st ? "backtest" : "develop", market: mk.id, tf: tf || 15, video };
    if (meta.markets.find(x => x.id == mk.id).short && r.tf == 60) { r.tf = 30; notes.push("This market works up to 30 minutes, so I set 30."); }
    if (!tf) notes.push("No candle size given, so I used 15 minutes.");
    if (st) {
      const g = meta.strategies.find(x => x.id == st.id); r.strategy = st.id; r.params = { ...g.default };
      for (const k of Object.keys(g.grid)) {
        if (k == "trend" && / (no|without) trend /.test(s)) { r.params.trend = 0; continue; }
        const h = s.match(new RegExp(` (?:${SET[k]})(?: filter)?(?: of| is| at| to| =)? (\\d+(?:\\.\\d+)?) `)); if (!h) continue;
        let v = +h[1]; if (k == "stop" && st.id == "range_breakout" && v > 1) v /= 100;
        if (g.grid[k].includes(v)) r.params[k] = v; else notes.push(`${meta.settings[k]} ${h[1]} is not available, so I used ${r.params[k]}. Choices: ${g.grid[k].join(", ")}.`);
      }
    }
    r.notes = notes; return r;
  }
  const api = { parse }; if (typeof module != "undefined") module.exports = api; else root.Command = api;
})(this);
