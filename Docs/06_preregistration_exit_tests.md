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
_To be filled in after the runs, without editing anything above this line._
