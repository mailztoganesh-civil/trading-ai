# Trading AI

Develops strategies, backtests them, and makes reports and strategy videos. Runs free on GitHub, from a phone.

**Reports:** https://mailztoganesh-civil.github.io/trading-ai/

## Run it
Actions → **Run Trading AI** → Run workflow.

- **develop**: tries 7 strategy types with 297 setting combinations and reports every one
- **backtest**: tests one strategy with your settings

The report appears on the dashboard a few minutes after the run finishes.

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
