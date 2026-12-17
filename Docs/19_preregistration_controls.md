# Pre-registration — ten candidates chosen to explain the result, not to add variants

**Written 2026-12-18, BEFORE any of them was run.** Bench: `screen.py --bench controls`.
Parents: Docs/16 (twelve candidates), Docs/17 (eight).

## The cost of asking for ten more

This takes the project to **30 candidates benched**. Two things follow and both are fixed here
rather than discussed afterwards:

1. **The bar rises.** Bonferroni within this bench of ten is t >= 2.81. **Across all thirty it
   is t >= 3.14, and that is the bar that counts.**
2. **Picking the best of thirty is not a strategy search, it is a lottery.** With 30 tries at a
   5% level, about **1.5** candidates are expected to clear a raw t >= 2.0 by luck alone. Any
   single impressive row here should be assumed to be one of those until it reproduces on a bed
   it was not chosen on.

So these ten are not ten more guesses at a winner. **Four of them are controls**, chosen so the
bench can tell us whether the strategy already in paper trial is doing anything at all. A
control doing as well as the strategy is **bad** news, and that is exactly why it is here.

## The four controls

| candidate | what it isolates | what a good score would mean |
|---|---|---|
| **CONTROL long only** | no signal whatsoever — the bed held long, volatility-targeted | **The signal is decoration.** If holding at 16% volatility matches the 30-day signal, everything since Docs/14 has been a sizing exercise. |
| **CONTROL trend raw** | the 30-day signal with volatility targeting **off**, full size | Splits the result into signal and sizing. If this collapses, the Sharpe came from the sizing rule, not the entry. |
| **trend long or flat** | the same signal with the short side deleted | Separates "trend pays" from "being short through a bear market pays". 2021-26 was mostly falling. |
| **index trend** | every coin takes direction from the bed's index, not its own | If this matches, there is one market here, not five, and the per-coin signal is an illusion of breadth. |

## The six candidates

| candidate | idea | honest prior |
|---|---|---|
| trend weekly | the 30-day signal rebalanced Mondays only | Should roughly match. If it **beats** daily, the daily version is paying turnover for nothing. |
| zscore reversion | fade moves beyond 2 standard deviations of a 20-day mean | Docs/12 killed the ATR-triggered version; this is the normalised one. Low prior. |
| relative value | long what has lagged the bed's index over 20 days | The mirror of Docs/11's cross-sectional momentum, which failed. One of the two should be less wrong. |
| dual momentum | long only when a coin beats both its own past and the bed | The classic combination. Plausible, and closest to a genuinely new idea here. |
| trend funding veto | the 30-day signal, flat when funding pays against it | Docs/10 and Docs/17 found funding predicts nothing. This asks if it is useful as a veto rather than a signal. Low prior. |
| turn of month | long the last two and first three days of a month | Fixed, not fitted. The weekend rule failed in Docs/17; this is its calendar sibling. |

## The bar

1. **t >= 3.14**, the cumulative Bonferroni bar across all 30 candidates benched.
2. **Reproduction on Bed D**, as Docs/17 required and as tsmom 14d failed. Positive there, or
   withdrawn.
3. Only then a pre-registration and **Bed E**.
4. **Controls are not promotable.** "CONTROL long only" cannot become a strategy no matter what
   it scores; its score is a measurement of the others.

## Declared in advance

- All ten reported, whatever they do, controls included and especially if the controls win.
- No parameter tuned afterwards: 30 days, 20-day z-score with k=2, 20-day relative value, 7-day
  funding mean, Monday rebalance, last-two-first-three for the month. All fixed here.
- **Beds E and F are not touched.** Bed D may be used only for condition 2.
- **Expected outcome, written before the run: no promotion, and at least one control scoring
  close to the 30-day signal.** The honest reading of Docs/16 is that this bed likes trend in
  general, and a bed that likes trend will also like a vol-targeted long in a market that
  trended. I expect this bench to make the Docs/15 result look *smaller*, not bigger.

---

# RESULT — 2026-12-18. **No promotion. The controls did their job.**

Development bed, 2021-01-01 → 2026-12-15, 2,173 days, the same cost model as all thirty.

| candidate | ann. | Sharpe | t | max DD | |
|---|---|---|---|---|---|
| **trend long or flat** | +15.3% | **+1.26** | **+3.08** | **−16.2%** | clears this bench, **misses 3.14** |
| **CONTROL trend raw** | +63.5% | +1.09 | +2.65 | −50.6% | raw pass |
| **index trend** | +21.0% | +1.04 | +2.54 | −36.0% | raw pass |
| dual momentum | +8.5% | +0.93 | +2.27 | −14.4% | raw pass |
| trend weekly | +14.8% | +0.92 | +2.25 | −27.3% | raw pass |
| trend funding veto | +7.6% | +0.73 | +1.78 | −15.2% | — |
| **CONTROL long only** | +12.6% | +0.62 | +1.52 | −35.4% | — |
| turn of month | +1.2% | +0.15 | +0.36 | −27.0% | — |
| relative value | −3.8% | −0.41 | −1.00 | −28.3% | — |
| zscore reversion | −8.4% | −1.07 | −2.62 | −41.7% | — |
| *buy and hold* | *+63.8%* | *+0.91* | *+2.22* | *−79.0%* | benchmark |
| *tsmom 30d (Docs/16)* | *+17.8%* | *+1.09* | *+2.66* | *−27.9%* | the strategy in paper trial |

**Within this bench: 1 survives. Across all 30 (t >= 3.14): 0 survive.** No promotion, no bed spent.

## The prediction written before the run was right on both counts

Docs/19 predicted *"no promotion, and at least one control scoring close to the 30-day
signal."* **CONTROL trend raw scored +1.09 — the 30-day signal's figure to two decimals.**

## What the four controls actually measured

**1. The signal is real, but small.** CONTROL long only — no signal at all — scores +0.62
against the signal's +1.09. Holding the bed at the same volatility gets you **57% of the
strategy's Sharpe for no rules whatsoever.** The signal is not decoration, but what it adds
over simply being long is less than half the number.

**2. Volatility targeting buys drawdown, not return.** CONTROL trend raw is the same signal at
full size: **identical Sharpe (+1.09), drawdown −50.6% against −27.9%.** The sizing rule that
Docs/14 and Docs/15 were built around does not improve risk-adjusted return at all. It halves
the pain. That is worth having, and it is not an edge.

**3. There is one market here, not five.** index trend — every coin taking direction from the
bed's own index — scores **+1.04 against the per-coin +1.09.** The five-symbol diversification
is almost entirely illusory. **The paper trial's five positions are close to one position**,
which matters more for its risk than anything in the entry rule.

**4. The short side is where the money goes.** Deleting shorts entirely lifts Sharpe +1.09 →
**+1.26** and cuts drawdown −27.9% → **−16.2%**.

## Why the best row of thirty is still not promoted

`trend long or flat` is the most attractive number this project has produced. It is not
promoted, for three reasons, in order of weight:

1. **It misses the bar that was fixed in advance** — 3.08 against 3.14. The gap is not
   meaningful, and that is exactly the point: a threshold that bends when the result is close
   is not a threshold. Docs/16's tsmom 14d was withdrawn under the same rule.
2. **It is not a new strategy.** It is the strategy already in paper trial with one side
   deleted — a modification, not a candidate, and it belongs to the family Docs/16 called
   saturated.
3. **Its advantage is probably beta, not edge.** The bed rose over this period: buy and hold
   returned +63.8% a year. A rule that can only be long or flat, measured on a market that
   went up, is flattered by that fact. CONTROL long only scoring +0.62 with no signal is the
   same effect showing through. Deleting the short side in a rising market is not a discovery.

## What this does not change: the trial

The paper trial pre-registered in Docs/15 is long/short, and **it stays long/short.** It is
one day old and currently short all five symbols. Changing its rules now, because the
thirtieth backtest preferred a long-only variant, would destroy the only forward evidence this
project has ever generated — and would be the precise mistake the whole method exists to
prevent. If long-only deserves a trial, it deserves its own pre-registration and its own bed,
after this one finishes.

## Standing after thirty candidates

**30 tested, 0 promoted.** Reversion is dead at every horizon and in both forms (−1.00, −1.07).
Relative value fails in both directions. Funding fails as signal and as veto. Calendar rules
fail. What is left standing, measured honestly, is **a trend signal worth about half a Sharpe
point over simply holding the market, on five instruments that behave like one.**

That is the real answer to "which is the best strategy": **the best one found in thirty is
modest, and most of what looked like its edge belongs to the sizing rule and to a market that
went up.**
