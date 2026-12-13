# Screening plan — is there any edge left to build on?

**Written 2026-12-13, after Docs/08 found the continuation edge dead.**

## Where this starts

Both gates of the current system, measured on current code:

| Gate | Verdict |
|---|---|
| Continuation | Had a real edge (+0.603R/trade in sustained trends, t = +3.92, 2021-23). **Decayed after 2023** — Docs/08. |
| Reversal | **Never had one.** 1,158 trades across majors and fresh coins: −0.025R/trade, t = −0.45. |

Reversal, broken out, so nobody later mistakes a positive window for a finding:

| Dataset | n | total R | R/trade | t |
|---|---|---|---|---|
| Majors trending 21-23 | 173 | +2.0 | +0.012 | +0.08 |
| Majors choppy 23-25 | 147 | +24.3 | +0.165 | +1.04 |
| Majors recent 25-26 | 135 | −7.0 | −0.052 | −0.31 |
| Fresh coins 21-26 | 703 | −48.7 | −0.069 | −0.96 |
| **Combined** | **1,158** | **−29.4** | **−0.025** | **−0.45** |

So there is nothing left in the current system to tune. This plan is about whether to build
something else, and it is deliberately built to be able to answer **no**.

## The scarcest resource is instruments, not time

Validation on instruments the idea was never developed on is the only check that has ever
caught anything here — it killed structural stops (2026-09-16) and the target multiple
(2026-12-13), both of which had passed every in-sample test put to them. Each use consumes a
bed permanently.

**Already consumed:** BTC, ETH, BNB, SOL, XRP (development) · ADA, DOGE, LINK, LTC, AVAX
(Docs/06) · AAVE, ALGO, ATOM, DOT, ETC (Docs/07).

**Remaining, verified full history 2021-01 → 2026-12 on Binance futures — 18 symbols, three beds:**

| Bed | Symbols | Reserved for |
|---|---|---|
| **D** | XLM, VET, FIL, UNI, NEAR | Family A |
| **E** | THETA, GRT, CRV, SNX, COMP | Family B |
| **F** | MKR, YFI, ENJ, ZIL, EGLD | Family C |

Spare, not allocated: 1INCH, SUSHI, AXS (short history on some; keep as replacements only).

**Three beds means three shots.** That is the budget, and it is why the stopping rule below is
part of the plan rather than an afterthought.

## The bar, fixed now and applied to every family

A family passes only if **all four** hold:

1. **Statistical** — expectancy on the development bed is positive with **t >= 2.0**.
2. **Economic** — expectancy **>= +0.10R per trade net of fees**. At $200 with $4 risked per
   trade, anything below this does not pay for the attention, however real it is.
3. **Out-of-sample** — on its reserved validation bed, expectancy is **positive** and at least
   **half** the development figure.
4. **Powered** — at least **150 trades** on each bed. Below that the verdict is
   *untested*, not *failed*, and the bed is **not** consumed.

Anything else is a failure. A family that fails is closed; variants of it are not retried
unless the failure was mechanical (a bug, a data gap), which must be demonstrated, not argued.

## Progress

| Shot | Family | Bed used | Verdict |
|---|---|---|---|
| 1 | **A. Funding carry** | development only | **FAILED 2026-12-13** (Docs/10) — −0.146R/trade, t = −2.48 over 207 trades. Funding was collected (+0.061R/trade) but price cost −0.199R. Bed D **not** spent. |
| 2 | **B. Cross-sectional momentum** | development only | **FAILED 2026-12-13** (Docs/11) — −9.5% annualised net, t = −0.37 over 308 weeks; −7.3% gross, so not a cost problem. 86% max drawdown. Validation universe and Bed D **not** spent. |
| 3 | **C. Volatility-extreme mean reversion** | development only | **FAILED 2026-12-14** (Docs/12) — −0.062R/trade, t = −1.41 over 476 trades. Bed D **not** spent. |

**THE SCREEN IS OVER. All three families failed. The stopping rule below applies: stop, do not start a fourth.** All three validation beds remain unspent, because no family ever cleared development — that is not a reserve to spend, it is a measure of how clearly each failed.

Because Family A failed on the development bed, **all three validation beds remain unspent.**
That does not buy an extra shot: the stopping rule counts *families*, not beds.

## The three families

Ordered by how plausible it is that the edge still exists, **not** by how easy it is to test.
The weakest idea is not promoted just because it fits the existing backtester.

### A. Funding carry — test first

**Hypothesis.** Perpetual funding is a structural payment, not a forecast. When funding is
persistently positive, longs pay shorts; holding the receiving side collects it.

**Why it might survive.** It is not an informational edge, so it is not competed away by other
people noticing it. It is compensation for taking the unpopular side and bearing directional
risk, which is why the payment persists.

**Why it might not.** The crowded side is crowded for a reason. Carry strategies make small
steady gains and occasional very large losses, which is exactly the shape that destroys a $200
account. **Position sizing, not entry logic, is the thing to get right here.**

**Data.** `fetch_funding_history()` already exists in `backtest.py`.

### B. Cross-sectional momentum

**Hypothesis.** Relative strength between coins persists even when absolute direction does not.
Rank the universe by trailing return, hold the strongest against the weakest, rebalance on a
fixed schedule.

**Why it might survive.** Documented across equities, commodities and currencies for decades.
It is structurally different from the dead strategy: that one bet on *one instrument continuing*,
this bets on *one instrument beating another*.

**Why it might not.** Crypto correlations converge toward 1 in stress, which collapses the
long/short structure exactly when it is needed.

**Cost note.** Needs a portfolio-level backtester — ranking across symbols at each rebalance —
which the current trade-by-trade engine does not do. This is the most expensive of the three to
build, and it is still second because the prior is better than Family C's.

### C. Volatility-extreme mean reversion

**Hypothesis.** Moves beyond k × ATR within a short window overshoot and partially revert.

**Why it might survive.** Liquidation cascades are mechanical, not informational — forced
selling overshoots for reasons unrelated to value.

**Why it might not.** This is the most crowded of the three. "Buy the panic" is universal
advice, and the reversal gate already tested a weak version of it and found nothing.

## Stopping rule — the most important part of this document

**If all three families fail, stop. Do not start a fourth.**

Three independent structural hypotheses, each tested properly and each failing, is strong
evidence that no edge is findable with this toolkit (OHLC + funding, retail execution, $200).
Continuing past that point is not persistence; it is the multiple-testing problem wearing a
different hat, and it will eventually produce a false positive by chance alone.

**If one passes**, it does not go live. It goes to **paper for three months minimum**, scored
against the pre-registered expectancy. Live money only if forward results stay inside the band.
The current system taught exactly this lesson, and it taught it cheaply.

## What is deliberately not here

- **No re-testing of the dead gates.** Continuation and reversal are closed.
- **No regime filter.** Repeatedly rejected; Docs/08 removes the last argument for it.
- **No new entry filters on the old system.** Those went 0 for 6.
- **No fourth family held in reserve.** Naming one now would undermine the stopping rule.
