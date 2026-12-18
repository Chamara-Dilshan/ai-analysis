# Pre-registration — is a setup unplayable when the permitted stop is inside the noise?

**Written 2026-12-19, BEFORE the measurement was built or run.** Code: `vol_filter_test.py`.
This is the first hypothesis in this project aimed at the **existing gates** rather than at a
replacement for them.

## Where this came from

December 2026: BTC fell **−28.4%** in three weeks. The monitor was short on **14 of its last 15
trades** — the direction was right — and it still lost **−2.2R**, with the damage in the
*continuation* gate (−3.8R), the one that trails its exit. A trailing exit that is right about a
28% move and still loses means those trades **never reached 1R**. They hit the initial stop
first.

Docs/13 explains why they could not avoid it. Binance's $100 minimum notional on a $200 account
forces `risk% >= 100 x stop% / capital`, and the 10% fee cap floors stop distance at 1%.
Together they confine every tradable stop to roughly **1%–4% of price**, median **1.9%**. When a
market is moving 5–8% a day, a 2% stop is **inside the noise** — and the system cannot widen it.
It takes the trade anyway.

## The hypothesis

**A setup whose permitted stop is small relative to current volatility is unplayable at this
account size, however good the structure looks.**

Measured as **headroom**:

```
headroom = stop_distance_pct / atr_pct
atr_pct  = ATR(14) on completed 4H candles, as a percentage of entry price
```

ATR is read on the **4H chart, because that is the chart the setup is found on**: a stop closer
than one average 4H candle's range sits inside the noise of the very timeframe that produced the
signal. Only candles that had printed at the decision bar are used — the forming candle is
excluded, and nothing after the entry exists to the measurement.

**Primary rule, fixed here: skip the setup when `headroom < 1.0`.** One, not a tuned value: it
is the point where the stop equals one average 4H range. No other value is promotable.

## What is measured

Each gate is replayed with its **live** exit (reversal fixed 1:2, continuation trailing), over
**2024-01-01 → 2026-12-15** — the recent regime, which is the one that matters and the one in
which Docs/08 found the continuation edge already gone. Every trade records its `atr_pct`
alongside the `stop_dist_pct` the backtest already stores. The rule is then evaluated on that
record: **do the trades the rule would remove perform worse than the ones it keeps?**

Development symbols are the live configuration: reversal BTC, ETH, BNB; continuation BTC, ETH,
SOL, BNB, XRP.

## The bars

1. **Separation.** Mean R of skipped trades must be **worse** than mean R of kept trades, Welch
   t >= **2.57** (Bonferroni over the five-point grid below).
2. **Usefulness.** The kept set's expectancy must be **positive**. A filter that turns −0.10R
   into −0.04R has improved a losing system into a losing system, and is not worth a code change.
3. **The control must fail** — see below.
4. **Reproduction** on coins this gate has never been replayed on: XLM, VET, FIL, UNI, NEAR.
   Same sign, kept better than skipped. **Beds E and F are not touched.** Those five were used
   once, for Family E — a different hypothesis family on a different timeframe — which weakens
   them as evidence here without voiding them, and that is stated now rather than after.

Only all four earn a change to the live monitor.

## The control, declared in advance

The backtest **already** buckets trades by raw stop distance (`stop_bucket`), and Docs/13 showed
fee drag scales as `1/stop%` — so tight-stop trades are known to be worse for a reason that has
nothing to do with volatility.

**So the volatility framing must beat a plain stop-distance rule to mean anything.** A raw rule
that cuts the same number of trades — skip the lowest `stop_dist_pct` — is measured side by
side. **If the raw rule does as well, headroom adds nothing and the hypothesis fails**, no
matter how good its own numbers look. This is the Docs/19 lesson applied before the fact.

## Reported whatever happens

- The grid `headroom < {0.5, 0.75, 1.0, 1.5, 2.0}`, all five, **none promotable but 1.0**.
- Both gates separately. Reversal is the never-alive gate; a positive result there is more
  likely to be noise than a discovery.
- The number of trades cut, because a rule that skips 90% of setups is not a filter.

## Honest limit of the method

Skipping a setup in the live monitor would free that symbol sooner, admitting later setups this
measurement never sees. **The test answers "are the removed trades worse than the kept ones",
not "what would the filtered system have earned".** If the rule clears all four bars, the
confirming run with the filter active inside the walk-forward is a separate step, and the
expectancy claim waits for it.

## Prediction, written before the run

**I expect the separation to appear and the control to kill it.** Tight stops should test worse —
Docs/13 already says they carry double the fee drag — but I expect raw stop distance to explain
most of it, because headroom and stop distance are mechanically correlated once the 1%–4% cap
binds. My guess is roughly a **1 in 3** chance that headroom survives its own control.

A rule that only rediscovers the fee drag this project documented in Docs/13 is not a new
finding, and will be reported as a failure.

---

# RESULT — 2026-12-19. **FAILED at the primary bar. No change to the monitor.**

2024-01-01 → 2026-12-15. Reversal on BTC/ETH/BNB (217 closed trades), continuation on
BTC/ETH/SOL/BNB/XRP (629), **846 together**. Live exits throughout.

### Verdict at the pre-registered `headroom < 1.0`

| bar | required | measured | |
|---|---|---|---|
| 1. Separation | t >= 2.57 | **t = +0.44** | **FAILS** |
| 2. Kept set positive | > 0 | **−0.019R** | **FAILS** |
| 3. Control must fail | — | control t −1.54 | headroom beats it |
| 4. Reproduction | — | **not run** | bars 1 and 2 failed; **no bed spent** |

```
both gates, 846 trades, unfiltered expectancy -0.037R
  headroom < 0.5     cut   23 ( 2.7%)  kept -0.031R  skipped -0.263R  t +0.59
  headroom < 0.75    cut  137 (16.2%)  kept -0.022R  skipped -0.113R  t +0.59
  headroom < 1.0  *  cut  304 (35.9%)  kept -0.019R  skipped -0.068R  t +0.44
  CONTROL raw stop   cut  304 (35.9%)  kept -0.100R  skipped +0.075R  t -1.54
  headroom < 1.5     cut  595 (70.3%)  kept +0.065R  skipped -0.080R  t +1.38
  headroom < 2.0     cut  745 (88.1%)  kept +0.144R  skipped -0.061R  t +1.51
```

## My explanation for December was wrong

Docs/20 was written on a story: December's shorts lost because their stops sat inside the
noise. Across 846 trades that include December, trades with a stop under one 4H ATR earned
**−0.068R** and the rest earned **−0.053R**. That is **not a difference**. The pattern I built
the hypothesis on was an anecdote, and it did not generalise.

The prediction was also wrong about *how* it would fail. I expected the separation to appear
and the control to explain it away. Instead **the separation never appeared**, while the
control failed in the opposite direction — see below. Being wrong about the mechanism is worth
more than being wrong about the outcome, because the mechanism was the reason to run it.

## The control produced the one real finding here

**Raw stop distance is a actively bad filter: t = −1.54, the wrong way.** Cutting the 304
tightest-stop trades leaves **−0.100R** and throws away a **+0.075R** set. The intuitive tweak —
"stop taking trades with tight stops, they pay double the fee drag" — would have **made the
system worse**.

Docs/13's fee arithmetic is still correct; its trading implication is not. Tight stops cost
more in fees *and* hit their 1:2 target more often, and the second effect is the larger one.
This is recorded so the idea is not rediscovered and acted on later.

## What the replay says about the live system, separately

The three-year numbers are a measurement of the monitor as it runs today:

| gate | trades | expectancy |
|---|---|---|
| reversal | 217 | **+0.027R** |
| continuation | 629 | **−0.059R** |
| both | 846 | **−0.037R** |

At 2% risk on $200 that is about **−$0.74 a trade**, roughly **280 trades a year**. The live
paper record (−4.1R over 41 trades) is not bad luck against this backtest — **it is the
backtest.** Docs/08 found the continuation edge dead after 2023; this is what dead looks like
when it is measured over three years instead of inferred from a split.

## The fragment this result contains, and why it is left alone

At `headroom < 2.0` the kept set earns **+0.144R** with t +1.51, and on the continuation gate
alone **+0.200R** with t +1.77. It cuts **88% of all trades**.

Docs/20 declared before the run that only 1.0 was promotable and that a rule skipping most
setups is not a filter. The grid is non-monotonic on reversal (+1.97, +1.15, +0.79, +0.74,
−0.27), which is the signature Docs/14 taught this project to distrust. **It is reported and
not pursued**, exactly as tsmom 14d and `trend long or flat` were.

## Standing

**31 hypotheses tested in this project. 1 has ever passed its own bar.** Beds E and F remain
unspent. The monitor is unchanged.
