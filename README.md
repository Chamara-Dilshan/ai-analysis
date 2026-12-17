# <img src="Docs/images/logo.svg" width="40" height="40" align="top" alt=""> Crypto Futures Setup Monitor

[![tests](https://github.com/Chamara-Dilshan/ai-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/Chamara-Dilshan/ai-analysis/actions/workflows/tests.yml)

A trading assistant for Binance USDT-M perpetual futures. It runs 24/7 on a cloud VM: every hour it reads market
structure on five coins, sends an alert to Telegram when a complete, rule-based setup appears, manages any trade
you take, and keeps an honest forward record that is checked every week against what the backtests predicted.

The interesting part is not the strategy — **the strategy has no measurable edge, and this project is the
record of proving that.** It's the method: a backtester rebuilt after finding a look-ahead bug, every strategy
idea tested out of sample and rejected, rules fixed *before* the data was looked at, fifteen silent production
bugs fixed with tests that fail on the old code, and a stopping rule honoured when obeying it cost the project
its own premise. **→ [Read the case study](Docs/CASE_STUDY.md)**

> **Status, December 2026 — paper only, not for real money.** The continuation gate's edge decayed after 2023
> (+0.603R/trade in sustained trends 2021-23 against +0.020R in 2023-26, with *more* trending entries in the
> later era); the reversal gate never had one (1,158 trades, t = −0.45); and five further hypothesis families
> were pre-registered and tested. The monitor keeps running because the forward record is the only
> evidence that would show anything changing. See [Docs/09](Docs/09_screening_plan.md) and Docs/10–15.
>
> **One of the five passed, on the seventh attempt.** A 30-day time-series momentum signal
> ([Docs/15](Docs/15_preregistration_short_horizon_momentum.md)) cleared every pre-registered bar on five
> instruments it had never touched: net Sharpe +0.92, t = +2.24 over 2,173 days, against +0.45 for simply
> holding them. Read it with the discount it deserves — it is the seventh hypothesis tested here (roughly a 30%
> chance one of seven passes on luck alone), its 2023-26 half is t = +0.88 on its own, and it was found by
> looking at a robustness table, which its pre-registration says in its first paragraph. It is now in a
> **three-month paper trial** (`trend_paper.py`), scored daily against that figure. No money, and it would need
> about $2,241 to place at all ([Docs/13](Docs/13_risk_sizing_review.md)).

> **Not financial advice.** This is a personal research and engineering project. It does not place orders, and
> nothing here is a recommendation to trade. Futures trading with leverage can lose more than you expect.

**📈 [Live dashboard](https://chamara-dilshan.github.io/ai-analysis-dashboard/)**: the forward record, rebuilt every day by the monitor itself.

[![Weekly dashboard: paper record inside the backtest range, drawdown against review and stop lines](Docs/images/dashboard.png)](https://chamara-dilshan.github.io/ai-analysis-dashboard/)

## What it does

- **Two setup gates, every hour, on BTC, ETH, SOL, BNB and XRP.**
  *Reversal*: a pullback into a 4H demand/supply zone, triggered by a 1H break, inside the London or New York session.
  *Continuation*: a fresh 4H break of structure in the direction of the daily trend.
  Both also check news blackouts, fees as a share of the risk, and that the trade fits within 2% risk.
- **Alerts with a copy-ready order**: quantity rounded to Binance's lot size, stop, take-profit and dollar risk.
- **Trade management**: hourly messages to move the stop to breakeven, trail it behind new 4H swings, or exit on
  an opposing signal.
- **Two journals**: a *paper* record of every setup the system fires (taken or not), and a *real* record of the
  trades actually taken, logged from Telegram.
- **A weekly scorecard** that compares the live record with the 5–95% range of every run of the same number of
  consecutive backtest trades, plus a stop rule that was decided in advance.
- **A Telegram bot** with one-tap **✅ Took it / ❌ Skipped / 📝 Log exit** buttons, plus `/status`, `/positions`
  (live P&L), `/chart BTC` (zones and trade levels as an image), `/alert BTC 62000` (price alerts), `/scorecard`,
  `/month`, `/dashboard`, `/pause`.
- **One settings file** (`config.toml`) for capital, risk, leverage, coins and limits; the tested strategy rules
  are deliberately not settings.
- **An MCP server** with 14 market-data and analysis tools for Claude Desktop (structure, funding, open interest,
  order book, position sizing, session clock, economic calendar).

## Architecture

```mermaid
flowchart TB
    B[Binance futures API] --> S[server.py<br/>fetch + retry + cache]
    S --> ST[structure.py<br/>swings, BOS/CHoCH, FVG, order blocks]
    ST --> G[gates.py<br/>reversal + continuation]
    N[news.py<br/>economic calendar] --> G
    G --> M[standalone_monitor.py<br/>hourly run, state, locking]
    M --> J[journal.py<br/>paper trades, drawdown,<br/>position management]
    M --> A[alerts.py<br/>alert + order block]
    A --> T[Telegram]
    T <--> BOT[bot.py<br/>/took /closed /status ...]
    BOT --> J
    J --> SC[scorecard.py + dashboard.py]
    SC --> T
    S --> MCP[MCP tools for Claude Desktop]
```

| Runs where | What |
|---|---|
| Oracle Cloud VM (Mumbai) | `cron` hourly monitor, `systemd` Telegram bot, daily backups, daily public dashboard |
| GitHub Actions | lint + 346 tests on every push |
| `update.sh` on the VM | tests the new commit in a throwaway worktree and only deploys it if every test passes |

Why Mumbai: Binance refuses US IP addresses (HTTP 451), and GitHub's runners are in the US. The tests mock
Binance, so CI still works; the monitor itself cannot run there.

## Results, honestly

Backtests replay the live rules hour by hour, rebuilding each 4H/1D candle from the 1H bars printed *so far* (no
look-ahead), then run a portfolio replay with at most 2 open trades on $200, fees included, slippage not.

| Period | Market | Trades | Total | On $200 | Worst drop |
|---|---|---|---|---|---|
| 2019-09 → 2021-01 | untouched until the final test | 215 | +44.7R | +$179 | −$54 |
| 2021-01 → 2023-01 | trending | 366 | +93.9R | +$376 | −$79 |
| 2023-01 → 2025-02 | choppy | 402 | +43.8R | +$175 | −$87 |
| 2025-02 → 2026-10 | recent | 338 | +6.4R | +$26 | −$77 |

What that means:
- The edge is **small** (about +0.13R per trade) and depends on the market: trend-following earns in trends, the
  reversal gate earns in chop, and the most recent period is close to break-even.
- **A 40% drawdown that lasts many months is normal** for this system, with a 29% win rate and losing streaks of
  20+. The risk rules were rewritten around that ([trading plan](Docs/02_trading_plan.md), Section 7) after
  testing showed daily/weekly loss limits did not reduce it.
- **Forward record** (live paper journal, since August 2026): 18 trades, −7.0R, inside the backtest range of
  −9.5R to +15.0R for 18 trades. Too few to judge; the stop rule applies from 50.

## Example alert

```
SETUP READY — ETHUSDT SHORT
All gates passed (London kill zone).

ORDER - SELL / SHORT ETHUSDT
Qty 0.052  (~$136)
Stop-market 2692.46
Take-profit 2463.98 on the FULL qty
Risk if stopped: $3.96

Manage: breakeven stop at 2540.14 (1R), then take the FULL position off at 1:2 ...
Took it? Reply /took ETHUSDT
```

## Project layout

| File | Role |
|---|---|
| `server.py` | Binance/CoinGecko/alternative.me client and the MCP server's tools |
| `structure.py` | ICT/SMC market structure from candles, pure Python |
| `risk.py` | Position sizing, Binance minimums, fees, liquidation estimate |
| `news.py` | High-impact economic calendar for news blackouts |
| `zones.py`, `gates.py` | Zone picking and the two setup gates |
| `alerts.py` | Alert text and the order block |
| `journal.py` | Paper trades, the drawdown rule, position management |
| `standalone_monitor.py` | The hourly run: state, file locking, Telegram, CLI |
| `bot.py` | The Telegram command bot (long-polling service) |
| `scorecard.py`, `dashboard.py` | Weekly scorecard, monthly report and the HTML dashboard |
| `chart.py` | The `/chart` image (matplotlib) |
| `config.py`, `config.example.toml` | Settings, with validation and safe defaults |
| `backtest.py` | Walk-forward replay of the live gates on Binance history |
| `trend_backtest.py` | The Docs/14 and Docs/15 trend screens: daily signal, vol-targeted, fees and funding |
| `trend_paper.py` | The Docs/15 three-month paper trial, scored daily against the registered figure |
| `risk_sizing_review.py` | Docs/13: what position size the measured expectancy supports |
| `screen.py` | The Docs/16-17 bench: many candidates, one cost model, a corrected threshold |
| `collect.py` | Docs/18: stores open interest and positioning daily, since Binance keeps only 30 days |
| `update.sh`, `backup.sh`, `publish-dashboard.sh`, `run-*.sh`, `trading-bot.service` | Deploy, backup, publishing and service scripts for the VM |
| `Dockerfile`, `docker-compose.yml` | Run the monitor and bot anywhere with `docker compose up -d` |
| `Docs/` | Trading plan, the pre-registered test, the case study |

## Running it

**Your own copy:** follow [Docs/SETUP.md](Docs/SETUP.md) (Telegram bot in 2 minutes, then `docker compose up -d`
or a Linux VM).

**Development:**

```bash
python -m venv venv && venv/bin/pip install -r requirements-dev.txt
venv/bin/python -m pytest -q          # 346 tests, Binance mocked
venv/bin/ruff check .
venv/bin/python backtest.py --mode continuation --exit trailing --start 2023-01-01 --end 2025-02-01
venv/bin/python standalone_monitor.py # one hourly check (needs Binance access from a non-US IP)
```

Telegram alerts need `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `monitor.env` (gitignored; `set-token.sh`
stores the token without echoing it). The MCP server setup for Claude Desktop is in
[Docs/mcp_server_setup.si.md](Docs/mcp_server_setup.si.md) (Sinhala).

**Stack:** Python 3.12, httpx, FastMCP, matplotlib, pytest + respx, ruff, Docker, GitHub Actions, Oracle Cloud
(Ubuntu, cron, sandboxed systemd), Telegram Bot API.

## License

[MIT](LICENSE)
