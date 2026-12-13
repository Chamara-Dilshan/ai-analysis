# Pre-registration — Family C: volatility-extreme mean reversion

**Written 2026-12-14, BEFORE the backtester was written and before any run.**
Screening plan: Docs/09. **This is shot 3 of 3 — the final shot.**
Shot 1 (funding carry) failed, Docs/10. Shot 2 (cross-sectional momentum) failed, Docs/11.

## Hypothesis

**Moves far beyond normal daily range overshoot, and partially revert.** When price travels
3x its average true range within 24 hours, part of that move is forced rather than informed —
liquidation cascades, margin calls and stop runs sell because they must, not because they have
a view. Mechanical selling overshoots, and the overshoot is given back.

The trade fades the move: long after an extreme fall, short after an extreme rise.

## Why this is last, and the honest case against it

Docs/09 ranked this third on purpose. It is **the most crowded of the three ideas** — "buy the
panic" is advice every retail trader has heard — and crowded setups are what killed the
continuation gate. The reversal gate already tested a weak version of this hypothesis and found
nothing across 1,158 trades.

So the prior here is the weakest of the three families. It is still worth the shot because its
mechanism is different from the reversal gate's: that gate entered on **structure** (a pullback
into a zone after a CHoCH), while this enters on **magnitude** regardless of structure. Those
are different claims, and only the first has been tested.

## Parameters — fixed now, by principle, NOT to be tuned

| Parameter | Value | Why this value |
|---|---|---|
| Trigger | 24h move >= **3 x ATR(14) daily** | Three times normal range is "extreme" by the usual convention, without being so rare that the sample starves. |
| Direction | **Fade** the move | The hypothesis itself. |
| Entry | Close of the 1H bar where the threshold is first crossed | No waiting rule, which would be a second parameter to fit. |
| Stop | **2 x ATR(14)** from entry | Same as Family A. Defines R and keeps results comparable to every other test here. |
| Target | **50% retracement** of the triggering move | The natural mean-reversion target: half the overshoot given back. |
| Max hold | **72 hours** | The claim is short-term overshoot. Three days bounds it. |
| Fees | 0.05% per side | Same cost model as every other test here. |
| Same-bar ambiguity | **Stop assumed hit first** | When a bar spans both stop and target, the pessimistic assumption. Declared now so it cannot later be relaxed to improve a result. |

## Beds

- **Development:** the 15 already-consumed coins — BTC, ETH, BNB, SOL, XRP, ADA, DOGE, LINK,
  LTC, AVAX, AAVE, ALGO, ATOM, DOT, ETC.
- **Validation:** **Bed D** — XLMUSDT, VETUSDT, FILUSDT, UNIUSDT, NEARUSDT. Reserved for this
  family since Docs/11, unspent by either prior failure.
- **Period:** 2021-01-01 → 2026-12-04.

## The bar — Docs/09, unchanged and untranslated

This is a trade-by-trade strategy with a stop, so R per trade applies directly. No translation
is needed and none is being made.

1. Development expectancy positive with **t >= 2.0**
2. Development expectancy **>= +0.10R per trade net of fees**
3. Validation bed positive **and >= half** the development expectancy
4. **>= 150 trades on each bed**, else *untested* rather than *failed*

Validation runs **only** if development clears bars 1, 2 and 4.

## Declared in advance

- **No parameter tuning after a failure.** The threshold, stop, target and hold limit are not
  re-searched, and the direction is not flipped.
- Long and short fades **reported separately**; the verdict rests on the combined figure.
- Results will be reported **per symbol**, so a verdict carried by one coin is visible.
- **The stopping rule from Docs/09 applies the moment this resolves.** If Family C fails, the
  screen is over: three structural hypotheses, each pre-registered and each failing, is the
  evidence that no edge is findable with this toolkit at this capital. **No fourth family will
  be proposed, and the cross-sectional reversion observation from Docs/11 is not a candidate.**
- **Expected outcome: the weakest prior of the three.** Stated plainly so that a pass is
  surprising and a failure is not retro-fitted into "we knew all along".

---

# RESULT — 2026-12-14. **FAILED. Family C is closed. Bed D was NOT spent.**

Development bed, 15 coins, 2021-01-01 → 2026-12-04, **476 trades**:

| Symbol | n | R/trade | | Symbol | n | R/trade |
|---|---|---|---|---|---|---|
| BTC | 25 | −0.350 | | AVAX | 28 | −0.111 |
| ETH | 22 | −0.332 | | AAVE | 23 | +0.012 |
| BNB | 37 | −0.076 | | ALGO | 24 | −0.148 |
| SOL | 18 | −0.144 | | ATOM | 15 | +0.215 |
| XRP | 51 | +0.029 | | DOT | 21 | +0.187 |
| ADA | 39 | +0.022 | | ETC | 48 | −0.063 |
| DOGE | 80 | −0.151 | | LINK | 18 | +0.015 |
| LTC | 27 | +0.139 | | **Combined** | **476** | **−0.062** |

`sd = 0.959`, `se = 0.044`, **`t = −1.41`**.

| Bar | Required | Actual | |
|---|---|---|---|
| 1. Statistical | t >= +2.0 | **t = −1.41** | **FAIL** |
| 2. Economic | >= +0.10R | **−0.062R** | **FAIL** |
| 4. Powered | >= 150 trades | 476 | pass |

Powered and negative, so a **failure**, not *untested*. Bed D remains unspent.

The pre-run worry about sample size was wrong: BTC gave 2 trades a year, but the alts trigger
far more often, and 476 is comfortably powered.

## The subgroup that must not be acted on

| Leg | n | R/trade |
|---|---|---|
| **Long fades** (buying after an extreme fall) | 117 | **+0.300** |
| **Short fades** (selling after an extreme rise) | 359 | **−0.180** |

Taken alone the long leg would be significant — roughly t = +3.4 using the pooled sd. It is
also mechanically plausible: a crash is liquidation-driven, where a pump need not be, so only
the downside should be forced selling that reverts.

**It is still not being acted on, and the plausibility is the reason to be careful, not a reason
to proceed.** Docs/12 fixed before the run that the verdict rests on the combined figure and
that the direction is not flipped afterwards. The split into long and short was chosen before
seeing results, but *acting* on one half because it won is selection, and a mechanism invented
to explain a subgroup after the fact is the exact error this project spent 2026-12-13 uncovering:
"wait for a trending regime" was also plausible, also mechanical-sounding, and also wrong.

Three further reasons it is weaker than it looks:
- Extreme up-moves outnumbered extreme down-moves 359 to 117, so the long leg is the small,
  noisier half of the sample.
- Buying crashes across 2021-2026 is confounded with the market's recovery from them; the
  reversal gate's long side carried a similar story and died on fresh coins.
- This is the **third** consecutive family in which an appealing sub-result appeared at the
  moment of failure. Family B's legs also inverted invitingly. A screen that yields a tempting
  fragment every single time is producing noise, not leads.

**Bed D stays unspent.** If this hypothesis is ever tested, it needs its own pre-registration,
on its own terms, as a deliberate decision made cold — not as a continuation of a screen whose
stopping rule has just been reached.

# THE SCREEN IS OVER

| Shot | Family | Verdict |
|---|---|---|
| 1 | Funding carry | FAILED — −0.146R/trade, t = −2.48 (Docs/10) |
| 2 | Cross-sectional momentum | FAILED — −9.5% annualised, t = −0.37 (Docs/11) |
| 3 | Volatility-extreme mean reversion | FAILED — −0.062R/trade, t = −1.41 |

The Docs/09 stopping rule applies: **stop. Do not start a fourth family.**

Three structurally different hypotheses — a carry trade that predicts nothing, a relative-value
book, and a mechanical overshoot fade — each pre-registered and each failing on a powered
sample. Combined with the dead continuation gate and the never-alive reversal gate, the
conclusion this project has earned is that **no edge is findable with this toolkit (OHLC plus
funding, retail execution, $200) and the evidence available.**

That is a real finding, arrived at honestly, and it is worth more than a fourth attempt that
would eventually produce a false positive by chance.
