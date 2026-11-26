# Pre-registration: three exit tests on never-used coins

Written and committed **before** any data for these coins was fetched. As with
`05_preregistration_2pct_strict.md`, the commit order in git is the proof.

## Why a new test bed
Every BTC/ETH/SOL/BNB/XRP window from 2019-09 to 2026-10 has been used, most
of them many times. Any idea tested there now is partly fitted to it. So these
tests run on **five coins this project has never touched**:

**ADAUSDT, DOGEUSDT, LINKUSDT, LTCUSDT, AVAXUSDT** (Binance USDT-M perpetuals),
window **2021-01-01 → 2026-11-01**. Both gates run on all five; nothing about
the gates changes.

## Harness
Current `backtest.py` (look-ahead fixed, fees charged as taker on both sides),
2% strict sizing, then the chronological portfolio replay used for every
recent decision: max 2 open, $200, non-compounding, P&L at exit. Each variant
is compared with the live rule on the same coins and window.

## The tests

**T1. Breakeven on reversal trades.** The alerts tell the trader to move the
stop to breakeven at 1R, but the backtest and the paper journal never do: they
walk to the stop or the 1:2. The advice has never been tested.
- Baseline: no breakeven (current backtest/paper).
- Variant: stop to entry once price reaches +1R.

**T2. Breakeven timing on continuation trades.** Trailing currently moves the
stop to breakeven at 1R.
- Baseline: breakeven at 1R (live).
- Variants: breakeven at 1.5R; no early breakeven (the stop still moves to
  entry when half is taken at 1:2, which is part of the 1:2 rule).

**T3. Time stop on reversal trades.** A reversal bounce should work quickly.
- Baseline: no time stop.
- Variant: if the trade has not reached +0.5R after N hours, exit at that
  hour's close. N is tested at **6, 8, 10 and 12 hours**.

## Pass rules (fixed now, not after)
A variant passes only if, on the five new coins:
1. it earns **more USD** than the baseline, AND
2. its **max drawdown is no worse than the baseline's by more than $10**.

T2 passes only if a variant passes on its own terms; if both pass, the one
with more USD is adopted.

T3 passes only if **at least 3 of the 4 N values pass**. A rule that works at
one lucky N is noise. If it passes, **N = 8 is adopted** (chosen now, before
seeing results).

**Veto on the old coins:** a passing variant is still rejected if it lowers the
combined USD of the original five coins across the four used windows by more
than 10%. Old data cannot confirm anything any more, but it can still veto.

## What each outcome means
- T1 passes: paper journal and backtest adopt breakeven at 1R for reversal,
  matching the advice already in the alerts.
- **T1 fails: the alert's "move the stop to breakeven at 1R" advice for
  reversal trades is removed**, because it would be untested advice that
  measurably hurts.
- T2 / T3 pass: adopted in the backtest, paper journal, alerts and position
  management. Fail: nothing changes, and the idea is not re-tested.

## Result
Run 2026-11-27. Portfolio replay on ADA, DOGE, LINK, LTC, AVAX, 2021-01 → 2026-11
(both gates, max 2 open, 2% strict, $200):

| Variant | Trades | Win % | Total | USD | Max drawdown | Verdict |
|---|---|---|---|---|---|---|
| **Baseline (live rules)** | 1,238 | 28% | +28.0R | **+$112** | −$220 | — |
| T1: reversal breakeven at 1R | 1,257 | 25% | +24.0R | +$96 | −$175 | ❌ less USD |
| T3: time stop 6h | 1,258 | 28% | +64.9R | +$260 | −$178 | ✅ |
| **T3: time stop 8h** | 1,255 | 29% | +46.5R | **+$186** | −$209 | ✅ |
| T3: time stop 10h | 1,252 | 29% | +41.2R | +$165 | −$199 | ✅ |
| T3: time stop 12h | 1,250 | 28% | +31.7R | +$127 | −$199 | ✅ |
| T2: continuation breakeven at 1.5R | 1,189 | 31% | +21.2R | +$85 | −$259 | ❌ |
| T2: no early breakeven | 1,172 | 32% | +16.6R | +$67 | −$286 | ❌ |

**Veto check for T3 (8h) on the original coins**, both gates, same replay:

| Window | Baseline | 8h time stop |
|---|---|---|
| 2019-09 → 2021-01 | +$92 | +$83 |
| 2021-01 → 2023-01 | +$444 | +$464 |
| 2023-01 → 2025-02 | +$129 | +$136 |
| 2025-02 → 2026-11 | +$20 | +$26 |
| **Combined** | **+$685** | **+$709 (+3.5%)** — no veto |

**Decisions, exactly as pre-registered:**
- **T1 failed** → the alerts no longer advise a breakeven move on reversal trades,
  and the monitor no longer sends one for them. Reversal trades keep their
  original stop until the 1:2 or the time stop.
- **T2 failed** (both variants) → continuation keeps breakeven at 1R. Not re-tested.
  Note the lesson again: both variants won *more often* (31-32% vs 28%) and made
  *less* money.
- **T3 passed** (4 of 4 N values) → **8-hour time stop adopted** for reversal trades
  in the paper journal, the real-position management, the alerts and the plan.
  6h scored higher than 8h; N=8 is used anyway because it was fixed in advance.

The five test coins are now used. The next idea needs fresh coins or the
forward record.
