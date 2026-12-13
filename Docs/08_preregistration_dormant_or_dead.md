# Pre-registration — is the continuation edge dormant or dead?

**Written 2026-12-13, BEFORE the measurement code was written or any run was made.**

## The question

Continuation measured per regime on current code:

| Window | Trades | Total R | R/trade |
|---|---|---|---|
| Trending 2021-01 → 2023-01 | 376 | +126.3R | **+0.336** |
| Choppy 2023-01 → 2025-02 | 434 | +3.6R | +0.008 |
| Recent 2025-02 → 2026-12 | 384 | −3.7R | −0.010 |

Two readings fit this equally well and they imply opposite actions:

- **DORMANT** — the edge is real and regime-conditional. The last four years simply held
  fewer sustained trends. Correct response: wait, deploy when a trend returns.
- **DEAD** — the edge existed in 2021-23 and has decayed. A 4H BOS continuation entry is one
  of the most widely known SMC setups, and crowded setups decay. Correct response: stop.

Four years of flat results is a long time to assume "dormant" without testing it.

## The test

If the edge is dormant, then **within recent data**, trades taken during sustained trends
should still earn — there were trending stretches in 2023-2026, just fewer. If the edge is
dead, trades taken during recent sustained trends should earn nothing even though the same
conditions paid in 2021-23.

**Trend persistence measure, fixed now:** at entry, the number of consecutive days the daily
trend has held the same direction, taken from `structure.analyze(..., swing_strength=2)` —
the same `trend_1d` the live gate already uses. Counted in hours and divided by 24.

**Buckets, fixed now:** `< 5 days`, `5 – 9.99 days`, `>= 10 days`.

**Eras, fixed now:** OLD `2021-01-01 → 2023-01-01`, NEW `2023-01-01 → 2026-12-04`.

**Gate:** continuation, trailing exit, all five CONTINUATION_SYMBOLS, live config otherwise.

## Verdict rule — fixed before running

Let `E_old` and `E_new` be expectancy (R per trade) in the **>= 10 days** bucket in each era.

- **DORMANT** if `E_new > 0` **and** `E_new >= 0.5 * E_old`
- **DEAD** if `E_new <= 0` **or** `E_new < 0.25 * E_old`
- **INCONCLUSIVE** otherwise, or if either bucket holds fewer than 30 trades

If `E_old <= 0` the test is **void** — the premise that the edge lived in sustained trends
would itself be false, and that result will be reported as such rather than reinterpreted.

## Declared in advance

- The bucket boundary will not be moved after seeing results. 10 days is fixed.
- No slicing by symbol, direction or session to rescue or overturn the verdict.
- All three buckets will be reported for context, but the verdict rests only on `>= 10 days`.
- Secondary, reported but **not** part of the verdict: what share of each era's trades fall in
  the `>= 10 days` bucket. That says whether recent years simply offered fewer trending days,
  which is interesting but cannot by itself decide dormant vs dead.
- Known limitation, stated now: the persistence counter starts at zero at each window's start,
  so the earliest trades in a window understate persistence. Over multi-year windows this is an
  edge effect, not a material bias.
- **Expected outcome: genuinely uncertain.** I will not pre-write a prediction I do not hold.


---

# RESULT — 2026-12-13. **VERDICT: DEAD.**

Continuation, trailing, five symbols, 1,194 resolved trades, bucketed by how many consecutive
days the daily trend had held at entry:

| Era | bucket | n | total R | **R/trade** | share of era |
|---|---|---|---|---|---|
| OLD 2021-23 | < 5d | 158 | +17.5 | +0.111 | 42.0% |
| OLD 2021-23 | 5-10d | 62 | +14.6 | +0.236 | 16.5% |
| OLD 2021-23 | **>= 10d** | 156 | +94.1 | **+0.603** | 41.5% |
| NEW 2023-26 | < 5d | 378 | +11.6 | +0.031 | 46.2% |
| NEW 2023-26 | 5-10d | 166 | −17.1 | −0.103 | 20.3% |
| NEW 2023-26 | **>= 10d** | 274 | +5.4 | **+0.020** | 33.5% |

`E_old = +0.603R` (n=156, t = +3.92). `E_new = +0.020R` (n=274, t = +0.17).
`E_new < 0.25 * E_old` → **DEAD** by the rule fixed before running.

## What makes this conclusive rather than suggestive

**1. The OLD era shows a clean dose-response.** +0.111 → +0.236 → +0.603 as trend persistence
rises. That is the signature of a genuine regime-conditional edge: more trend, more money.

**2. The NEW era has no gradient at all.** +0.031 → −0.103 → +0.020. Noise around zero,
monotonic in nothing.

**3. The "dormant" hypothesis is refuted on its own terms.** It claimed recent years simply
lacked sustained trends. They did not. The NEW era produced **274** trades in the >= 10-day
bucket against the OLD era's **156** — nearly twice as many sustained-trend entries in absolute
terms. The trends were there. They stopped paying.

## Consequence

"Wait for a trending regime" was the standing advice through this whole investigation, including
in Docs/02 after the per-regime re-measurement. **It is wrong.** The edge did not go dormant for
want of trends; it decayed while trends kept occurring. A 4H BOS continuation entry is among the
most widely known SMC setups, and crowded setups decay — that reading now fits the data and the
regime reading does not.

This does not prove the edge can never return, and it is a statement about 2021-23 versus
2023-26, not a law. But it removes the reason to hold real capital waiting.

## Honest limits

- The persistence counter resets at each window start, so the earliest trades in each window
  understate persistence. With n=156 and n=274 over multi-year windows this is an edge effect.
- 2021-23 contained the 2021 bull run and the 2022 bear — unusually sustained directional moves.
  The edge may always have been a property of that specific era rather than of "trends" generally.
  Either reading leads to the same action.
- Eras differ in length (2 vs ~4 years). Expectancy is per-trade, so this does not bias the
  comparison.
