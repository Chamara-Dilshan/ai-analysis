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
