# The screening bench — testing many ideas without manufacturing one

**Written 2026-12-18, BEFORE any candidate below was run.** Code: `screen.py`.

## Why this document exists before the code is run

The request this answers is "find new strategies, backtest them, and pick the best one". Taken
literally that is a recipe for a false positive, and this project has the receipts: six
hypotheses, six failures, and **every single one produced a tempting fragment at the moment it
died** — momentum's inverted legs, reversion's +0.300R long leg, the 1:2.5 target that passed
three windows, Docs/14's 30-day row. Picking the best of twelve is that failure mode with
twelve times the ammunition.

So the bench is built the other way round:

1. **The list is fixed here, before running.** Twelve candidates, named below. Nothing is added
   afterwards, and every one is reported whatever it does.
2. **One cost model for all of them.** Each candidate is a `signal(closes, prev)` returning a
   direction; volatility targeting, fees and funding come from
   `trend_backtest.position_for`, the same function Docs/15's strategy and its live paper
   tracker size through. Comparability is the whole point.
3. **The threshold is corrected for how many were tried.** With 12 candidates at a 5% level the
   Bonferroni bar is **t >= 2.87**, against the raw t >= 2.0 of Docs/09. With 12 tries, about
   **0.3** candidates are expected to clear the raw bar by chance alone.
4. **Development bed only.** BTC, ETH, SOL, BNB, XRP — already consumed, so this costs nothing.
   **Beds E and F are not touched by this document.**

## What a survivor earns

**Not a strategy. Not a result.** Clearing the corrected bar earns the right to write ONE
pre-registration and spend ONE of the two remaining validation beds, exactly as Docs/15 did
with Bed D. Everything else in the table is a failure and stays a failure.

If nothing clears the corrected bar, that is the answer, and the Docs/09 conclusion stands.

## The twelve, fixed now

| candidate | idea | note |
|---|---|---|
| tsmom 7d / 14d / 30d / 60d / 90d | sign of the N-day return | **One idea at five horizons, not five shots.** 30d is Docs/15's and will show up strong here by construction — this bed is where it was found. 90d is Docs/14's failure. |
| donchian 20d / 55d | new N-day high goes long, new low goes short, otherwise hold | The classic breakout. Unlike tsmom it can sit flat. |
| ma cross 10/50, 20/100 | fast SMA above slow SMA | Trend with a smoothed trigger. |
| reversion 1d / 5d | fade the last 1 or 5 days | The opposite bet. Docs/12 killed a volatility-triggered version; this is the plain one. |
| tsmom 30d calm | tsmom 30d, flat while 30-day volatility is above 1.3x its own median | Tests the common claim that trend systems suffer in turbulence. |

## Declared in advance

- **tsmom 30d is not a finding here.** It was discovered on this bed (Docs/14) and validated on
  another (Docs/15). It appears for context and its row proves nothing.
- Nothing in `CANDIDATES` is tuned after seeing results. A parameter changed later is a new
  bench with a new correction.
- The bench does not promote anything on its own. Promotion is a pre-registration, written and
  committed before the validation run, naming the bed it spends.
- **Two beds remain. This bench cannot spend them and neither can a good-looking row.**

---

# RESULT — 2026-12-18. **One survivor, and it does not reproduce.**

Development bed (BTC, ETH, SOL, BNB, XRP), 2021-01-01 → 2026-12-15, 2,173 days, one cost model.

| candidate | ann. | Sharpe | t | max DD | |
|---|---|---|---|---|---|
| **tsmom 14d** | **+21.2%** | **+1.25** | **+3.04** | −14.6% | **survives correction** |
| tsmom 30d | +17.8% | +1.09 | +2.66 | −18.5% | raw pass only |
| tsmom 30d calm | +13.7% | +0.94 | +2.30 | −19.7% | raw pass only |
| donchian 20d | +13.3% | +0.81 | +1.98 | −31.4% | — |
| tsmom 60d | +13.1% | +0.79 | +1.94 | −27.9% | — |
| ma cross 10/50 | +13.0% | +0.78 | +1.90 | −26.2% | — |
| tsmom 7d | +9.9% | +0.60 | +1.47 | −21.3% | — |
| donchian 55d | +7.3% | +0.45 | +1.09 | −24.7% | — |
| ma cross 20/100 | +3.5% | +0.22 | +0.53 | −38.2% | — |
| tsmom 90d | −0.6% | −0.04 | −0.09 | −41.4% | — |
| reversion 1d | −9.2% | −0.54 | −1.32 | −61.1% | — |
| reversion 5d | −16.9% | −1.00 | −2.44 | −68.0% | — |
| *buy and hold* | *+63.8%* | *+0.91* | *+2.22* | *−79.0%* | benchmark |

Three clear the raw t >= 2.0 bar where 0.3 would be expected by chance. One clears the
Bonferroni bar of t >= 2.87.

## The table is coherent, which is worth more than the winner

This does not look like twelve random draws. It looks like **one effect measured twelve ways**:

- Trend is positive from 7 to 60 days, peaks in the middle, and is **zero at 90 days**.
- **Reversion — the same bet with the sign flipped — is strongly negative**, −1.00 Sharpe at 5
  days. If trend at these horizons were noise, its mirror would be noise too. It is not.
- Breakout and moving-average crossover, which are the same idea with different triggers, land
  in between and in the right order.

That internal consistency is the real content of this run. A bench that returns one winner and
eleven unrelated numbers is probably producing noise; this one has a shape.

## The survivor fails the only check that mattered

tsmom 14d won here. Bed D — the bed Docs/15 already spent, where this family was validated at a
30-day horizon — says the ranking does not hold:

| horizon | development bed | **Bed D (out of sample)** |
|---|---|---|
| 7d | +0.60 | **+0.90** |
| **14d** | **+1.25** | **+0.72** |
| **30d** | +1.09 | **+0.92** |
| 60d | +0.79 | +0.50 |
| 90d | −0.04 | +0.23 |
| 180d | +0.30 | +0.08 |

On instruments it was not chosen on, **14d is the third-best horizon, behind both 30d and 7d**.
Its development-bed advantage over 30d — the entire reason it survived correction — does not
exist out of sample.

**So no bed is spent and nothing is promoted.** The survivor is a horizon artefact inside a
family that is already in a paper trial at a horizon chosen before the data was seen.

## What is stable across both beds

Short-to-medium trend (7–30 days) is positive on both; long-horizon trend (90–180 days) is not
on either. **Which** short horizon is best is not knowable from this data — the two beds
disagree about it, and that disagreement is the finding. Docs/15's 30-day choice stands, not
because it is optimal but because it was fixed in advance and validated once.

## Consequence

- **Beds E and F remain unspent.** Twelve candidates, one survivor, and the survivor withdrawn
  on an out-of-sample check that cost nothing.
- **The trend family is saturated.** Nine of the twelve candidates are variants of it; they
  agree with each other and add no independent evidence. More horizons, more smoothing and more
  triggers will not produce a new finding, and testing them would only inflate the correction.
- The open question is no longer which variant fits history best. It is whether this family
  pays **forward**, which only the Docs/15 paper trial can answer, and which no amount of
  further backtesting can.
