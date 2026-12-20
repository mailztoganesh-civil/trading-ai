# Trading AI

Develops strategies, backtests them, and makes reports and strategy videos. Runs free on GitHub, from a phone.

**Reports:** https://mailztoganesh-civil.github.io/trading-ai/

## Run it
Open the dashboard, tap **New run**, choose your options, then **Continue on GitHub** and **Create**. The request closes itself when the report is ready.

**By voice:** tap the mic and say, for example, "backtest SMA pullback on gold 15 minutes" or "backtest everything". Connect once under Help to start runs without opening GitHub.

You can also use Actions → **Run Trading AI** → Run workflow. Only the repo owner can start runs.

## One-time setup
Settings → Pages → Deploy from a branch → `main`, folder `/docs` → Save.

## With Claude
Ask Claude to open this repo. It reads `CLAUDE.md` and can add new strategy types, write bots and explain results.

## Video sound
English narration, music and sound cues are made on GitHub with no API. Change `voice` in `config.json` (0 to 10) for another speaker. The voice model is Kokoro (Apache 2.0).

## What the results mean
- **PASSED**: good enough for demo testing
- **WATCH**: positive, but could be luck
- **FAILED / NOTHING PASSED**: do not trade it

Costs per market are in `config.json`. Backtests use free data and do not promise future profit.
