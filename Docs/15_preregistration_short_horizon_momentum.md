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
