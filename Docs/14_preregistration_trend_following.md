# Pre-registration — Family D: slow time-series trend following

**Written 2026-12-17, BEFORE the backtester was written and before any run.**
Screening plan: Docs/09.

## This breaks the stopping rule, on purpose and on the record

Docs/09 says: *if all three families fail, stop; do not start a fourth.* All three failed. The
account owner read that conclusion, with the reasoning in Docs/13, and chose to spend one more
shot anyway. That decision is his to make and it is recorded here rather than quietly skipped.

What it costs is stated now so it cannot be forgotten at verdict time: this is the **sixth**
hypothesis tested in this project. At a 5% false-positive rate, the chance that at least one of
six independent tests passes by luck alone is about **26%**. **A pass here is therefore much
weaker evidence than a pass would have been in Docs/10.** The bar below is unchanged from
Docs/09 for comparability, but a pass does not mean "found an edge" — it means "earned a
three-month paper trial", exactly as Docs/09 specified, and the burden on that trial is now
higher than it was.

## Hypothesis

**Absolute trend persistence pays when the position is held until the trend ends, rather than
closed at a fixed target.**

At each daily close, hold long what has risen over the past quarter and short what has fallen,
sized to constant risk, and keep holding until the sign flips. No profit target, no stop.

## Why it might survive

1. **It is the most documented premium outside equities.** Time-series momentum has been
   measured across decades of futures data in commodities, bonds, currencies and equity
   indices. It is the one effect here with a prior that does not come from crypto trading
   folklore.
2. **Its mechanism is not informational.** Trend following is compensated for providing
   liquidity to flows that must happen — rebalancing, deleveraging, forced liquidation — and
   for carrying the risk of long flat stretches. That is why it has not been competed away in
   markets far more crowded than this one.
3. **It is structurally different from everything already tested here.** Family B was
   *relative* (long the strongest against the weakest, roughly market-neutral); this is
   *absolute* and directional. The dead continuation gate fired on a 4H break of structure with
   a tight candle stop and a fixed 2R target, holding hours to days; this fires on a daily
   close, has no stop and no target, and holds weeks.
4. **The record points at the exit, not the entry.** Between 2026-11-24 and 2026-12-16 BTC fell
   28.4% and the monitor took 14 shorts out of 15 trades and lost 2.2R (Docs/13). Direction was
   right; the 2R target and the tight stop threw the move away. This family changes exactly
   that and nothing else.

## Why it might not — stated before the run, not after

1. **Docs/08 already argues against it.** Entries aligned with a daily trend that had held 10+
   days earned **+0.603R** in 2021-23 and **+0.020R** in 2023-26, with no dose-response
   gradient in the later era. If trend-aligned *entries* stopped paying, the claim that only
   the *exit* was wrong is a narrower claim than it first sounds, and it may be wrong too.
2. **Low power at this horizon.** Six years of daily data on five correlated coins is close to
   one independent bet stream. Crypto majors move together; the effective sample is far smaller
   than the day count suggests. This is why the verdict is computed on portfolio daily returns
   with a t-statistic, not on a count of trades.
3. **The 2021-23 era flatters every trend system.** A 2021 bull run and a 2022 bear are two
   enormous sustained moves. A result that lives entirely in that era is the same finding
   Docs/08 already rejected, which is why the era split below is part of the report.

## Parameters — fixed now, by convention, NOT to be tuned

| Parameter | Value | Why this value |
|---|---|---|
| Signal | sign of the **90-day** return of the daily close | One quarter: the canonical time-series momentum lookback. One parameter, not a grid. |
| Rebalance | **daily**, at the close | The simplest schedule. No intraday timing. |
| Position | **always in the market**, long or short, flipping on the sign | The hypothesis is about holding to the end of a trend. A flat state would add a second rule. |
| Stop | **none** | Deliberate. A stop is what the current system has and what this test exists to question. |
| Target | **none** | Same reason. |
| Sizing | **volatility targeting**: 20% annualised per symbol, from 30-day realised volatility, leverage capped at 3x | The standard implementation. It also removes account size from the result, which Docs/13 showed is otherwise the binding constraint. |
| Portfolio | **equal weight** across the bed's five symbols | No symbol selection, before or after. |
| Fees | 0.05% per side on **traded notional**, charged on every position change, flips and volatility rescaling alike | Same cost model as Docs/10-12, applied to a higher-turnover design. |
| Funding | **charged daily**, paid by the long side at Binance's realised rate | A continuously held perpetual pays or receives funding. Family A showed this term is not negligible. |
| Warm-up | first 90 days of each window produce no position | The signal does not exist before then. |
| Period | **2021-01-01 → 2026-12-15**, both beds | Same window as Docs/11 and Docs/12. |

## Beds

- **Development:** BTCUSDT, ETHUSDT, SOLUSDT, BNBUSDT, XRPUSDT — the five already consumed by
  the live system's development. Nothing new is spent to test this.
- **Validation:** **Bed D** — XLMUSDT, VETUSDT, FILUSDT, UNIUSDT, NEARUSDT. Unspent by Families
  A, B and C, none of which reached validation. **This run spends it.**

## The bar

Docs/09's bar, translated once, now, for a continuously held system that has no per-trade R:

1. **Statistical** — development portfolio **t >= 2.0** on daily net returns.
2. **Economic** — development **net Sharpe >= 0.5** after fees and funding. Docs/09's +0.10R
   floor exists so a real but tiny edge is not run for nothing; at this horizon the equivalent
   statement is that the return has to be worth its volatility.
3. **Out-of-sample** — on Bed D, net Sharpe **positive** and **at least half** the development
   figure.
4. **Powered** — at least **1,500 position-days per bed**. Below that the verdict is *untested*
   and Bed D is **not** spent.
5. **Not repackaged beta** — development net Sharpe must **exceed** that of an equal-weight
   buy-and-hold of the same five symbols over the same window. A trend system that only
   captures a bull market is not a finding.

All five must hold. Validation runs **only** if development clears 1, 2, 4 and 5.

## Declared in advance

- **The 90-day lookback will not be moved.** Results for 30, 60 and 180 days will be reported
  as robustness and **cannot rescue a failed verdict**. If 90 fails and 180 passes, the family
  has failed and 180 is noise worth one sentence.
- **No per-symbol verdict.** The portfolio decides. A family that works on two of five coins is
  a family that does not work.
- **The 2021-23 / 2023-26 era split will be reported** because Docs/08 makes it the obvious
  question — but the verdict is on the full window, fixed here, and will not be moved to
  whichever era looks better.
- **Same-day execution assumption:** the signal computed at today's close is traded at today's
  close. No lookahead beyond that is permitted; the 90-day return uses closes up to and
  including today, and the return it earns is tomorrow's.
- **Already seen:** the author has looked at buy-and-hold returns and drawdowns for BTC and ETH
  over these windows (Docs/13 working notes) — public, coarse information that does not reveal
  anything about this signal. No trend-following result on any crypto symbol has been computed
  by this project before this document was committed.
- **Expected outcome: genuinely uncertain, prior below 50%.** Docs/08's flat recent era is real
  evidence against, and five families have already failed. I am not pre-writing a prediction I
  do not hold.

## If it passes

It does **not** go live. Docs/09's rule stands and Docs/13 adds a second gate to it: paper for
three months minimum, scored against the expectancy recorded here, **and** an account large
enough to size the strategy without Binance's $100 minimum notional distorting it. Both, or
neither.

## If it fails

The screen is over for good. Six hypotheses, six failures, and the conclusion Docs/09 already
reached stands with more evidence behind it than before.

---

# RESULT — 2026-12-17. **VERDICT: FAILED.**

Development bed, 2021-01-01 → 2026-12-15, 2,173 position-days per symbol, 90-day signal,
volatility-targeted, fees and funding charged.

| series | ann. return | ann. vol | Sharpe | t | total | max DD |
|---|---|---|---|---|---|---|
| **Net** | **−0.6%** | 17.3% | **−0.04** | **−0.09** | −11.9% | −41.4% |
| Gross (before fees and funding) | +1.8% | 17.4% | +0.10 | +0.25 | +1.5% | −38.8% |
| Equal-weight long, daily rebalanced | +63.8% | 70.1% | +0.91 | +2.22 | +925.5% | −79.0% |

Costs: fees 0.7%/yr, funding 1.6%/yr. **This is not a cost problem.** Gross of every cost the
signal earned +1.8% a year on 17% volatility — a Sharpe of 0.10, which is nothing. Family A
failed with a right premise and a cost that ate it; this one has no premise to eat.

| bar | required | measured | |
|---|---|---|---|
| 1 Statistical | t >= 2.0 | −0.09 | **FAIL** |
| 2 Economic | Sharpe >= 0.50 | −0.04 | **FAIL** |
| 4 Powered | >= 1,500 days | 2,173 | pass |
| 5 Not repackaged beta | Sharpe > long portfolio | −0.04 vs +0.91 | **FAIL** |

**Validation did not run. Bed D is NOT spent** — XLM, VET, FIL, UNI and NEAR remain untouched,
as they did after Families A, B and C.

## The era split, as declared

| era | days | ann. | Sharpe | t |
|---|---|---|---|---|
| 2021-01 → 2023-01 | 729 | +6.8% | +0.41 | +0.58 |
| 2023-01 → 2026-12 | 1,444 | −4.3% | −0.25 | −0.49 |

The same shape Docs/08 found in the continuation gate: something that looked alive in 2021-23,
nothing since, neither era significant on its own. Docs/14's stated case against this family —
"Docs/08 already argues against it" — turned out to be the correct prior.

## The tempting fragment, and why it is not being acted on

The declared robustness grid, reported only:

| lookback | ann. | Sharpe | t | max DD |
|---|---|---|---|---|
| **30 days** | **+17.8%** | **+1.09** | **+2.66** | −18.5% |
| 60 days | +13.1% | +0.79 | +1.94 | −27.9% |
| **90 days (pre-registered)** | **−0.6%** | **−0.04** | **−0.09** | −41.4% |
| 180 days | +5.0% | +0.30 | +0.74 | −30.1% |

The 30-day row would have cleared every bar in this document, including bar 5. Docs/14 fixed
the answer to this before the run — *"if 90 fails and 180 passes, the family has failed and 180
is noise worth one sentence"* — and the rule does not change because the row that passed is a
better-looking one than the one anticipated.

Three reasons beyond the rule, so this is not obedience for its own sake:

1. **It is not graded.** A real horizon effect decays monotonically: 30 best, then 60, then 90,
   then 180. What is here is +1.09, +0.79, **−0.04**, +0.30 — the pre-registered middle is the
   *worst* row and the longest recovers. That is the shape of noise, not of a mechanism. It is
   the exact opposite of the clean dose-response (+0.111, +0.236, +0.603) that made Docs/08's
   old-era finding credible.
2. **The multiple-testing burden is now severe.** This was the sixth hypothesis, carrying
   roughly a 26% chance that one of six passes by luck. Picking the best of four lookbacks
   after seeing them adds three more comparisons to that.
3. **This is the project's known failure mode.** Momentum's inverted legs, reversion's long
   leg at +0.300R over 117 trades, the 1:2.5 target that passed three windows — every family
   produced a fragment at the moment it died, and the case study's conclusion is that a screen
   which hands you a lead every time it fails is producing noise.

A 30-day signal is a legitimate *new* hypothesis. It is not this one, and it would be the
seventh. If it is ever tested it needs its own pre-registration and one of the three unspent
beds, with the honest statement at the top that it was found by looking at a robustness table.

## Consequence

Six hypotheses, six failures. Docs/09's conclusion stands with more behind it than when it was
written: **no edge is findable with this toolkit.** Real money stays at zero, and Docs/13's
finding stands beside it — on a $200 account the position size is set by Binance's minimum
notional rather than by any view about risk.
