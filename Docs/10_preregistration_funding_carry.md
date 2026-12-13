# Pre-registration — Family A: funding carry

**Written 2026-12-13, BEFORE the carry backtester was written and before any run.**
Screening plan: Docs/09. This is shot 1 of 3.

## Hypothesis

Perpetual funding is a **structural payment, not a forecast**. When funding is persistently
positive, longs pay shorts every 8 hours; holding the receiving side collects that payment.

This differs in kind from everything this project has tested before. The dead continuation gate
and the never-alive reversal gate both tried to **predict price**. This does not. It collects a
fee for taking the unpopular side, and the fee exists precisely because the side is unpopular.
An edge that is paid for bearing risk is not competed away by other people noticing it.

**The known danger:** the crowded side is crowded for a reason. Carry earns small steady amounts
and occasionally loses a great deal at once. A stop is therefore part of the strategy, not an
afterthought, and the test measures net outcome including the losses the stop produces.

## Parameters — fixed now, chosen by principle, NOT to be tuned

Each is set by a reason, not a search. **If this test fails, these are not adjusted and re-run.**

| Parameter | Value | Why this value |
|---|---|---|
| Extreme threshold | abs(funding) >= **0.03%** per 8h | Binance's baseline funding is 0.01% per 8h. Three times baseline is "unusual" without being rare. |
| Persistence | **3 consecutive** funding periods (24h) | One full day. Distinguishes a sustained imbalance from a single spike. |
| Direction | **Receive** the funding | Short when funding is positive, long when negative. This is the entire hypothesis. |
| Stop | **2 x ATR(14) daily** from entry | Carry's failure mode is the tail; the stop defines risk R and makes results comparable to every other test here. |
| Exit on normalisation | abs(funding) < **0.01%** | The payment that justified the trade has gone. |
| Max hold | **14 days** | Bounds exposure so one position cannot dominate the sample. |
| Fees | taker in and out, as live | Same cost model as every other test in this project. |

**Return measurement:** `R = (price PnL + funding collected - fees) / stop distance`.
Funding is credited every 8h held, at the rate actually paid that period.

## Beds

- **Development:** BTCUSDT, ETHUSDT, BNBUSDT, SOLUSDT, XRPUSDT — already consumed by prior work,
  so they cost nothing further and cannot serve as validation.
- **Validation (Bed D, spent only if development passes):** XLMUSDT, VETUSDT, FILUSDT, UNIUSDT,
  NEARUSDT.
- **Period:** 2021-01-01 → 2026-12-04, or from each symbol's funding history start if later.

## The bar — from Docs/09, unchanged

Passes only if **all four** hold:

1. Development expectancy positive with **t >= 2.0**
2. Development expectancy **>= +0.10R per trade net of fees**
3. Validation bed positive **and >= half** the development expectancy
4. **>= 150 trades on each bed** — below that the verdict is *untested*, not *failed*, and
   Bed D is not spent

Validation is run **only** if development clears bars 1, 2 and 4. If development fails, Bed D
stays unspent and Family A is closed.

## Declared in advance

- **No parameter tuning after seeing results.** A failure closes the family. The only ground for
  a re-run is a demonstrated mechanical fault — a bug or a data gap — not a disappointing number.
- **No symbol, direction or period slicing** to rescue or overturn the verdict.
- Long and short results will be **reported separately** as context, because funding is positive
  far more often than negative, but the verdict rests on the combined figure.
- If the trade count is dominated by one symbol, that will be **stated**, not hidden.
- **Expected outcome: genuinely uncertain.** The structural argument is the best prior this
  project has had, which is exactly why it is tested first and why the bar is not lowered for it.

---

# RESULT — 2026-12-13. **FAILED. Family A is closed. Bed D was NOT spent.**

Development bed, 2021-01-01 → 2026-12-04, 207 trades:

| Symbol | n | total R | R/trade |
|---|---|---|---|
| BTCUSDT | 22 | +1.8 | +0.081 |
| ETHUSDT | 22 | −2.9 | −0.134 |
| BNBUSDT | 76 | −4.4 | −0.058 |
| SOLUSDT | 47 | −19.8 | −0.421 |
| XRPUSDT | 40 | −4.9 | −0.122 |
| **Combined** | **207** | **−30.2** | **−0.146** |

`sd = 0.847`, `se = 0.059`, **`t = −2.48`**.

| Bar | Required | Actual | |
|---|---|---|---|
| 1. Statistical | t >= +2.0 | **t = −2.48** | **FAIL** |
| 2. Economic | >= +0.10R | **−0.146R** | **FAIL** |
| 4. Powered | >= 150 trades | 207 | pass |

Powered and negative, so this is a **failure**, not an *untested*. Bar 3 was never reached:
validation runs only if development clears, so **Bed D (XLM, VET, FIL, UNI, NEAR) remains
unspent** and is available to a later family.

## Why it failed — the premise was right and it still lost

**The funding was collected, exactly as hypothesised.** Decomposed per trade:

| Component | R/trade |
|---|---|
| Funding received | **+0.061** |
| Price | **−0.199** |
| **Net (after fees)** | **−0.146** |

So the structural payment is real and positive. **It is simply far too small to pay for the
directional risk taken to collect it** — standing against the crowd cost about three times what
the crowd paid for the privilege.

This is precisely the danger named in the pre-registration before running: *"the crowded side is
crowded for a reason"*. It was not a speculative caveat; it is the whole result.

The exits show the same thing. 83 of 207 trades (40%) hit the stop at −0.956R each, against
+0.237R for the 84 that exited on normalisation and +0.729R for the 40 that ran to max hold. The
tail was not a rare accident — it arrived in two trades out of five.

Shorts, which are most of the sample because crypto funding is usually positive, lost −0.210R
per trade over 145 trades. Longs were flat at +0.004R over 62.

## Note on the smoke test

A one-symbol, one-year smoke test (BTC 2021) returned +0.344R/trade with price contributing
+0.236R. That was 14 trades of noise in a bull market. BTC over the full period is +0.081R on
n=22, and the full bed's price component is **−0.199R**. Flagging the decomposition before the
real run was what made this visible rather than persuasive.

## Declared consequence, honoured

Docs/10 fixed in advance that a failure closes the family and that the parameters are not
adjusted and re-run. **No variant of funding carry will be tested.** The threshold, the
persistence requirement, the stop multiple and the hold limit stay where they were.
