# Pre-registration — Family E: short-horizon time-series momentum

**Written 2026-12-18, BEFORE any Bed D data was fetched and before the wider set was run.**
Screening plan: Docs/09. Parent document: Docs/14.

## Where this came from, stated first because it is the weakness

**This hypothesis was found by looking at a robustness table.** Docs/14 pre-registered a 90-day
trend signal, which failed at net Sharpe −0.04. The declared robustness grid — reported, by the
rules of that document, precisely so it could not be acted on — then showed:

| lookback | ann. | Sharpe | t |
|---|---|---|---|
| **30 days** | +17.8% | **+1.09** | **+2.66** |
| 60 days | +13.1% | +0.79 | +1.94 |
| 90 days (registered) | −0.6% | −0.04 | −0.09 |
| 180 days | +5.0% | +0.30 | +0.74 |

That is the origin. It carries three specific penalties and they are fixed into the bar below
rather than argued away at verdict time:

1. **It is the seventh hypothesis** this project has tested. At a 5% false-positive rate the
   chance that at least one of seven passes by luck alone is about **30%**.
2. **It is the best of four** rows, chosen after seeing all four. That is three more
   comparisons on top of the seven.
3. **The grid it came from is not monotonic.** +1.09, +0.79, **−0.04**, +0.30. A real horizon
   effect decays in order; the registered middle row being the worst and the longest recovering
   is the shape of noise. Docs/14 said so at the time, and that assessment is not withdrawn by
   this document — it is the reason this test exists.

**Consequence, fixed now: the development-bed number is not evidence and is not reported as a
result.** BTC, ETH, SOL, BNB and XRP produced the lead, so they cannot also confirm it. The
verdict rests entirely on instruments this signal has never touched.

## Hypothesis

**Time-series momentum in crypto majors lives at a horizon of about a month, not a quarter.**
The same mechanism Docs/14 proposed — holding a trend until it ends pays, where a fixed 2R
target does not — but the trend that pays is the monthly one.

## Why it might survive

Short-horizon momentum is a documented effect in its own right, not only a shorter version of
the quarterly one: it is usually attributed to under-reaction to recent information and to
flow persistence, which in crypto has a plausible mechanical source in perpetual-futures
positioning and liquidation cascades. Crypto's cycle is also faster than the asset classes
where the 12-month lookback became standard, so the literature's horizon need not transfer.

## Why it might not — the honest case, written before the run

The entire case against is above, in "Where this came from". A fourth point belongs with it:
at 30 days the signal flips far more often than at 90, so this version is **more** exposed to
fees and funding, and Docs/14's development run already showed the net figure is what matters —
the 90-day gross Sharpe of +0.10 had nothing for costs to eat, but a faster signal pays more.

**Expected outcome: I expect this to fail.** The non-monotonic grid is the single best piece of
evidence available about it, and it points at noise. I am writing that down now so that a pass
cannot later be described as something I anticipated.

## Parameters — inherited from Docs/14, unchanged except the lookback

| Parameter | Value |
|---|---|
| Signal | sign of the **30-day** return of the daily close |
| Rebalance | daily, at the close |
| Position | always in the market, long or short, flipping on the sign |
| Stop / target | **none**, as Docs/14 |
| Sizing | volatility targeting, 20% annualised per symbol, 30-day realised vol, leverage capped at 3x |
| Portfolio | equal weight across the bed's symbols |
| Fees | 0.05% per side on traded notional, charged on every position change |
| Funding | charged daily at Binance's realised rate |
| Period | 2021-01-01 → 2026-12-15 |

**Nothing in this table may be tuned.** The lookback is 30 and will not be moved; if 30 fails
and some other number on Bed D passes, the family has failed. The code is `trend_backtest.py`,
already written and committed for Docs/14, run with `--lookback 30`.

## Beds

- **Primary, and the verdict: Bed D** — XLMUSDT, VETUSDT, FILUSDT, UNIUSDT, NEARUSDT. Reserved
  since Docs/09 and unspent by Families A, B, C and D. **This run spends it.**
- **Secondary, reported only: the wider set** — ADA, DOGE, LINK, LTC, AVAX (Docs/06) and AAVE,
  ALGO, ATOM, DOT, ETC (Docs/07). These ten were consumed testing *exit rules and target
  multiples on the gate strategies*, never a daily trend signal, so they are partially
  independent here. They can corroborate a pass and they **cannot rescue a failure**.
- **Not used:** Beds E and F stay reserved.

## The bar — fixed now

Measured on **Bed D**, net of fees and funding:

1. **Out-of-sample magnitude** — net Sharpe **>= +0.545**, half the development figure, which
   is Docs/09's half-rule applied to the number this lead came from.
2. **Statistical** — **t >= 2.0** on daily net returns.
3. **Not repackaged beta** — net Sharpe **exceeds** an equal-weight daily-rebalanced long
   portfolio of the same five symbols over the same window.
4. **Powered** — **>= 1,500 portfolio days**, and at least **4 of the 5 symbols** contributing
   **>= 1,000 days** each. Below either, the verdict is **untested**, not failed, and **Bed D
   is not spent**.
5. **Gradient** — on Bed D, Sharpe(30-day) **>** Sharpe(90-day). The mechanism claims the edge
   is at the short horizon; on the development bed that ordering held. If Bed D reverses it,
   the ordering was noise, which is the question this whole document exists to settle.

All five must hold. Four out of five is a failure.

## Declared in advance

- The verdict is computed on Bed D **only**. The wider set is reported after it and changes
  nothing.
- The full 30/60/90/180 grid on Bed D will be reported, because condition 5 needs two of its
  rows and hiding the rest would be selective. **No row other than 30 can produce a pass.**
- No symbol will be dropped from Bed D for short history, thin volume or any other reason
  discovered after the run. If the data is too short, condition 4 applies and the bed is
  returned unspent.
- The era split 2021-23 / 2023-26 will be reported. The verdict is on the full window.
- **If it passes**, it does not go live. Docs/09's rule and Docs/13's second gate both apply:
  three months of paper scored against the figure recorded here, and an account large enough
  to size the strategy without Binance's $100 minimum notional distorting it.
- **If it fails**, the screen is over. Seven hypotheses, seven failures, three beds spent of
  three allotted, and nothing further is to be tested with this toolkit.

---

# RESULT — 2026-12-18. **VERDICT: PASSED.**

**Bed D, spent as declared.** XLM, VET, FIL, UNI, NEAR, 2021-01-01 → 2026-12-15, 2,173
position-days each, 30-day signal, fees and funding charged.

| series | ann. return | vol | Sharpe | t | total | max DD |
|---|---|---|---|---|---|---|
| **Net** | **+14.7%** | 16.1% | **+0.92** | **+2.24** | +122.5% | −25.0% |
| Gross | +16.5% | 16.1% | +1.02 | +2.50 | +147.1% | −23.7% |
| Equal-weight long, rebalanced | +39.0% | 87.7% | +0.45 | +1.09 | +1.5% | −88.5% |

Costs: fees 0.8%/yr, funding 0.9%/yr. The signal turns over about once a month, so cost takes
0.10 off the Sharpe rather than the whole result.

| bar | required | measured | |
|---|---|---|---|
| 1 Out-of-sample magnitude | Sharpe >= +0.545 | +0.92 | **pass** |
| 2 Statistical | t >= 2.0 | +2.24 | **pass** |
| 3 Not repackaged beta | > long portfolio | +0.92 vs +0.45 | **pass** |
| 4 Powered | >= 1,500 days, 4 of 5 symbols >= 1,000 | 2,173 days, 5 of 5 | **pass** |
| 5 Gradient | Sharpe(30) > Sharpe(90) | +0.92 vs +0.23 | **pass** |

**All five. This is the first hypothesis in this project to clear its bar.**

## The gradient, which is the part that was not expected

| lookback | Bed D Sharpe | development bed (Docs/14) |
|---|---|---|
| **30 days** | **+0.92** | +1.09 |
| 60 days | +0.50 | +0.79 |
| 90 days | +0.23 | **−0.04** |
| 180 days | +0.08 | +0.30 |

Bed D is **monotonic**. The reason this document exists is that the development grid was not —
its 90-day row was the worst and its 180-day row recovered, which is what noise looks like. On
instruments the signal had never touched, the ordering is clean: shorter horizon, higher
Sharpe, every step. The development bed's 90-day hole now looks like the outlier, and Docs/14's
pre-registered failure looks like bad luck in the choice of lookback rather than evidence
against the family.

That is the single strongest thing in this result, and it was a declared condition rather than
an observation made afterwards.

## Per symbol, and the one that does not work

| symbol | ann. | Sharpe | t |
|---|---|---|---|
| NEAR | +22.1% | +0.99 | +2.41 |
| VET | +18.5% | +0.83 | +2.02 |
| FIL | +17.9% | +0.74 | +1.82 |
| UNI | +15.9% | +0.66 | +1.62 |
| **XLM** | **−0.7%** | **−0.03** | −0.07 |

Four of five, with no single symbol carrying the portfolio. XLM is flat and stays in: Docs/15
declared that no symbol would be dropped after the run.

## Harness audit — done because it passed, not despite it

Episode 1 of the case study was a backtest that was 96% wrong from reading candle values that
did not exist yet. So before this result was written down:

- **Execution lag.** Delaying every trade by a full day gives Sharpe **+0.98**; by two days,
  **+0.94**. A lookahead artefact collapses under a lag. This one does not move, which also
  means the result does not depend on being filled at the exact daily close.
- **Six tests** in `tests/test_trend_backtest.py` check the computation against hand-computed
  numbers: the position depends only on past closes, it earns exactly the next day's return,
  fees are charged only on a change in position, a long pays positive funding and a short
  receives it, the lag shifts which return is earned, and warm-up days are sized but not
  recorded.
- **The lookahead test was verified to fail** on a deliberately broken harness that lets the
  signal read `closes[i+1]`. Three of the six fail on that version. A test that passes either
  way proves nothing.
- Full suite: **352 passed**.

## Secondary set — reported, and weaker

The ten coins from Docs/06 and Docs/07 (ADA, DOGE, LINK, LTC, AVAX, AAVE, ALGO, ATOM, DOT,
ETC), which were consumed testing exits and targets rather than trend signals:

net Sharpe **+0.54**, t **+1.33**, 8 of 10 symbols positive, LINK (−0.12) and LTC (−0.38)
negative. Directionally consistent, **not significant on its own**. It corroborates; it does
not confirm.

## What this result is NOT

1. **The recent era is not significant.** 2021-23: Sharpe +1.90, t +2.68. 2023-26: Sharpe
   +0.44, t **+0.88**. The full-window verdict is the pre-registered one and it stands, but the
   same decay shape that killed the continuation gate is visible here, and over the last three
   years alone this is not distinguishable from zero.
2. **It is the seventh hypothesis.** About a 30% chance that one of seven passes by luck, plus
   three extra comparisons from the lookback grid it was chosen out of. A pass at these odds is
   roughly what pure chance would eventually hand over.
3. **Bed D was chosen for having full history to December 2026**, which is a selection on
   survival. A long/short signal is less exposed to that than a long-only one, but it is not
   immune.
4. **It cannot be traded on this account.** Median position size is 0.223x equity per symbol,
   equal-weighted across five, so each leg is `equity x 0.223 / 5`. Binance's $100 minimum
   notional therefore needs about **$2,241** before all five legs can be placed. On $200 each
   leg would be **$8.92**. This is Docs/13's finding again, and it is not an argument for
   funding an account.

## Consequence — what happens now, per Docs/09 and Docs/15

**It does not go live. No money.** The rule fixed before the run:

- **Three months of paper minimum**, scored against the figure recorded here: net Sharpe +0.92,
  annualised +14.7% at 16% volatility, worst drawdown −25%. A forward record that falls outside
  that band kills it, exactly as the current system's scorecard works.
- **And** an account that can size it without the $100 minimum distorting it. Both, or neither.

Beds E and F remain unspent, and no further hypothesis is to be tested with this toolkit — a
pass does not reopen the screen.

---

## How the trial is run — added 2026-12-18, when the tracker was built

`trend_paper.py`, once a day from cron on the VM, after 00:00 UTC so the daily candle has
closed:

```
10 0 * * *  /home/ubuntu/trading-analysis/run-trend-paper.sh >> /home/ubuntu/trend-paper.log 2>&1
```

Each run scores the day that just ended against the positions recorded the day before, then
records the new target positions. `python trend_paper.py --report` prints where the trial
stands. The book opened **2026-12-16**, short all five symbols.

**Scoring.** `trend_reference.json` holds the 2,173 daily net returns of the Bed D replay this
document passed on. The trial slides an N-day window along it to say what range N consecutive
days has historically produced — sliding, not shuffled, so real losing streaks survive, which
is how `scorecard.py` already scores the gate system. A record outside that range after the
three months is the kill signal this document promised.

**Why the tracker reuses the backtester's sizing function.** Both call
`trend_backtest.position_for`. Episode 1 of the case study was a backtest and a live system
quietly computing different numbers for the same setup, and a three-month trial scored against
a replay it does not match would be worth nothing.

**What the tests cover** (`tests/test_trend_paper.py`, 13 of them). Two bugs were found by
writing them, before the tracker had recorded a single day:

1. **The tracker was running the 90-day signal.** It took its lookback from
   `trend_backtest.LOOKBACK`, which is Docs/14's 90 — the version that *failed*. Three months
   would have been spent tracking the wrong strategy, and the output would have looked
   perfectly healthy. Now `trend_paper.SIGNAL_DAYS = 30`, with a test that asserts both
   constants and fails if they are ever conflated.
2. **The scoring lookahead was not covered.** A deliberately broken version that scores a day
   using the position computed *from that day's close* — the 2026-09 bug in a new place — passed
   all twelve original tests, because the synthetic series moved too little for the two
   positions to differ. The thirteenth test uses a series with a hard jump on the final day, and
   it fails on that version.

Every test here was run against a deliberately broken tracker to confirm it fails on it.
