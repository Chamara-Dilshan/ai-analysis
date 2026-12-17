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
