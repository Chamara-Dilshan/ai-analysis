# Pre-registration — Family B: cross-sectional momentum

**Written 2026-12-13, BEFORE the portfolio backtester was written and before any run.**
Screening plan: Docs/09. This is shot 2 of 3. Shot 1 (funding carry) failed — Docs/10.

## Hypothesis

**Relative strength between coins persists.** Coins that have outperformed their peers over the
past month continue to outperform them over the following week, and coins that have lagged
continue to lag — regardless of whether the market as a whole goes up or down.

This is structurally different from the dead continuation gate. That one bet **one instrument
keeps moving in its own direction**, which is a bet on trend. This bets **one instrument beats
another**, which is a bet on dispersion. A long/short book is roughly market-neutral, so it can
earn in a falling market, and it does not need the sustained trends that stopped paying in 2023.

Cross-sectional momentum is documented across equities, bonds, commodities and currencies over
many decades. That is the best external prior available to this project — which is also why it
is held to the bar below rather than given credit for its pedigree.

**The known danger:** crypto correlations converge toward 1 in stress. When everything falls
together, dispersion collapses and the long book loses roughly what the short book gains, minus
costs. The test must therefore be run net of fees and funding, not on gross spreads.

## Two declarations that must be made BEFORE results exist

### 1. Bed reallocation — reasoned, and fixed now

Docs/09 gave Family B "Bed E" (5 symbols). **That allocation was wrong for this family**, and
the reason has nothing to do with any result: a cross-sectional strategy ranks instruments
against each other, so a 5-symbol universe gives quintiles of one coin and is mostly noise.
A single-instrument strategy like Family C has no such need.

Reallocated accordingly:

| Family | Development universe | Validation universe |
|---|---|---|
| **B (this test)** | The **15 already-consumed** coins: BTC, ETH, BNB, SOL, XRP, ADA, DOGE, LINK, LTC, AVAX, AAVE, ALGO, ATOM, DOT, ETC | The **13 remaining**: THETA, GRT, CRV, SNX, COMP, MKR, YFI, ENJ, ZIL, EGLD, 1INCH, SUSHI, AXS |
| **C (later)** | the same 15 consumed coins | **Bed D**: XLM, VET, FIL, UNI, NEAR |

This spends the wide remainder on the family that needs breadth and reserves Bed D for the
family that does not. **Bed D is not available to this test under any outcome.**

### 2. The bar, translated — fixed now, and no weaker than Docs/09's

Docs/09's bar is written in R per trade, which has no meaning for a portfolio with no per-trade
stop. The translation, fixed before running:

| Docs/09 bar | Family B equivalent |
|---|---|
| t >= 2.0 | **t >= 2.0** on the weekly net return series |
| >= +0.10R per trade | **>= +15% annualised**, net of fees and funding |
| >= 150 trades | **>= 150 weekly observations** (~3 years) |
| validation >= half development | **validation annualised >= half** development, and positive |

The 15% floor is an economic judgement, not a statistical one: below it the strategy does not
pay for the risk of a leveraged long/short crypto book, and simpler uses of the capital win.

## Parameters — fixed now, by convention, NOT to be tuned

| Parameter | Value | Why this value |
|---|---|---|
| Lookback | **30 days** | One month, the most common single choice in the momentum literature. |
| Rebalance | **Weekly, Monday 00:00 UTC** | Frequent enough to track rotation, infrequent enough that turnover costs do not dominate. |
| Book | **Long top quintile, short bottom quintile** | Standard construction. 15 coins → 3 long, 3 short. |
| Weighting | **Equal**, no leverage | Avoids a sizing rule that could itself be fitted. |
| Fees | **0.05% per side on turnover** | Matches every other test here. |
| Funding | **Charged/credited on held positions** | Family A proved funding is not negligible. Ignoring it would flatter a short book. |
| Skip period | **None** | Declared explicitly so its absence is not later presented as a choice. |

## Declared in advance

- **No parameter tuning after seeing results.** A failure closes the family. Lookback,
  rebalance frequency and quintile width are not re-searched.
- Gross and net results will **both** be reported. If the strategy works gross and dies on costs,
  that is a failure, and it will be stated as one rather than framed as "nearly working".
- Long-leg and short-leg returns reported separately, since a result driven entirely by one leg
  is a directional bet wearing a market-neutral costume.
- The worst drawdown will be reported. A 15% annualised return with a 60% drawdown is not
  tradeable at $200 whatever its t-statistic says.
- **Expected outcome: uncertain.** The external evidence is the strongest this project has had.
  The crypto-specific correlation risk is the strongest reason it may not survive here.

---

# RESULT — 2026-12-13. **FAILED. Family B is closed. The validation universe was NOT spent.**

Development universe, 15 coins, 2021-01-01 → 2026-12-04, **308 weeks**:

| Measure | Value |
|---|---|
| Mean weekly NET | **−0.191%** (sd 9.05, se 0.516) |
| **t** | **−0.37** |
| **Annualised NET** | **−9.5%** |
| Mean weekly GROSS | −0.145% → annualised **−7.3%** |
| Long leg | **+0.757%/wk** |
| Short leg | **−0.902%/wk** |
| Max drawdown | **86.0%** |
| Equity multiple | **0.16x** |

| Bar | Required | Actual | |
|---|---|---|---|
| 1. Statistical | t >= +2.0 | **t = −0.37** | **FAIL** |
| 2. Economic | >= +15% annualised | **−9.5%** | **FAIL** |
| 3. Powered | >= 150 weeks | 308 | pass |

Powered and negative, so a **failure**, not an *untested*. Validation never ran, so the 13
remaining coins and **Bed D are both unspent**.

## It did not fail on costs

Gross annualised is **−7.3%**, net **−9.5%**. Costs made a bad result slightly worse; they did
not turn a good one bad. There is no version of this with cheaper execution that works.

## The legs point the opposite way to the hypothesis

| Leg | Weekly |
|---|---|
| Long the top quintile (recent winners) | **+0.757%** |
| Short the bottom quintile (recent losers) | **−0.902%** |

The short leg lost money, which means **the recent losers outperformed**. Over 2021-2026 this
universe showed cross-sectional *mean reversion*, not momentum — the opposite sign to the
hypothesis.

**This observation is not being acted on.** Flipping the sign after seeing the result is the
textbook post-hoc fit, and Docs/11 fixed in advance that a failure closes the family and that
parameters are not re-searched. A cross-sectional reversion strategy would need its own
pre-registration and its own untouched universe, and the screen has neither to spare. It is
recorded here as an observation, not a lead.

## The smoke test was the opposite of representative

A six-coin 2022 run returned **+114% annualised** with the short leg at +2.27%/wk carrying
everything. 2022 was a bear year, so "short the weakest coins" was a directional bet that
happened to pay. Over the full 308 weeks the same leg returns **−0.902%/wk**. One year of a
one-legged result told us nothing about the hypothesis.

## Tradeability, independent of the sign

An 86% drawdown and a 0.16x equity multiple mean this construction was never viable at $200
regardless of its t-statistic. Weekly volatility of 9.05% on an unlevered book is already
beyond what a $200 account can carry. The drawdown reporting was pre-registered for this
reason, and it would have mattered even if the returns had been positive.
