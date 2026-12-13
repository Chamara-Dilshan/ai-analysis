# Pre-registration — fixed-target multiple on the reversal gate

**Written 2026-12-13, BEFORE the flag was added or any run was made.**
Status when written: not yet run, result unknown.

## Why this idea

Forward paper record on 2026-12-13: overall 30% wins over 40 trades; reversal 33% (15 trades),
continuation 28% (25). With the live 1:2 target and measured fees a reversal win nets about
**+1.90R** and a loss costs about **−1.05R**, so breakeven sits at

    1.05 / (1.90 + 1.05) = 35.6%

The gate is running roughly three points under that line. A 1:3 target moves breakeven to

    1.05 / (2.85 + 1.05) = 26.9%

which is below the observed 33%. So the question is whether a further target loses win rate
faster than it gains payoff.

Two reasons this is worth one test rather than being another rejected filter:

1. **The target has never been tested.** `backtest.py:173` hardcodes `entry + 2 * risk`, and no
   CLI flag for it exists. Thirteen ideas have been tested on this project; none touched it.
2. **Exits are the only category with a winning record here.** The two adopted changes were both
   exits (8h time stop, trailing). Entry filters are 0 for 6.

## Hypothesis

A wider fixed target raises reversal expectancy: the win-rate loss from a further target is
smaller than the payoff gain.

## What will be run

- Gate: reversal only, `--mode reversal --exit fixed`, live config — BTC/ETH/BNB, kill zone
  required, 8h/0.5R time stop, 2% strict sizing.
- Target multiples: **2.0 (baseline), 2.5, 3.0**.
- Windows, all three: trending `2021-01-01 → 2023-01-01`, choppy `2023-01-01 → 2025-02-01`,
  recent `2025-02-01 → 2026-12-04`.
- Metric: total net R and total USD, summed over BTC+ETH+BNB within each window.

## Pass criterion — fixed before running

A wider target replaces the 1:2 **only if all of**:

1. Combined across all three windows it improves **both** total R **and** total USD against the
   2.0 baseline.
2. The improvement holds in **at least 2 of the 3 windows** individually.
3. If both 2.5 and 3.0 pass, adopt whichever has the higher combined USD.

**Ties, ambiguity, or a split result → keep 1:2.** The status quo wins by default.

This mirrors the kill-zone test's standard (improve R and USD, agree on 2 of 3 windows) and the
lesson from structural stops, which passed one window, was nearly adopted, and reversed on the next.

## Declared in advance

- **No slicing** by symbol, direction, session, zone or any other category to rescue a failing
  result. Per-symbol slicing already failed on this project (commit `b01d8d9`).
- **No extra values** will be tried after seeing the output. 2.5 and 3.0 are the complete set.
- **Continuation is not part of this test.** It exits by trailing with a partial at 2R; changing
  that is a different intervention and would need its own pre-registration.
- **Expected outcome: rejection.** The base rate on this project is 2 adoptions in 13 tested ideas.
  This is recorded so that a negative result is not quietly reinterpreted as a surprise.


---

# RESULT — recorded 2026-12-13, after running

Reversal, BTC/ETH/BNB combined, live config:

| Window | 2.0R (baseline) | 2.5R | 3.0R |
|---|---|---|---|
| Trending 2021-23 | +2.0R / +$8.07 | **+19.0R / +$76.07** | +24.1R / +$96.76 |
| Choppy 2023-25 | +24.3R / +$97.26 | **+28.1R / +$112.03** | +27.6R / +$110.58 |
| Recent 2025-26 | −7.0R / −$28.31 | **−4.9R / −$19.94** | −15.9R / −$63.51 |
| **Combined** | **+19.3R / +$77.02** | **+42.2R / +$168.16** | +35.8R / +$143.83 |

**2.5R passes both criteria: improves combined R and USD, and wins in 3 of 3 windows.**
3.0R also passes criteria 1 and 2 (winning trending and choppy) but collapses in the recent
window. Criterion 3 — higher combined USD — selects **2.5R**.

**Mechanism, which makes the result more than a number.** Breakeven win rate is
`1.05 / ((target − 0.05) + 1.05)`:

| Target | Breakeven | Trending | Choppy | Recent |
|---|---|---|---|---|
| 2.0R | 35.6% | 35.8% (just over) | 40.3% | **34.3% under** |
| 2.5R | 30.0% | 34.1% | 36.3% | 30.8% |
| 3.0R | 26.3% | 31.2% | 32.5% | **25.9% under** |

2.5R is the only setting that keeps all three windows above their breakeven line. The win rate
decays roughly linearly as the target widens while payoff rises linearly, so the product peaks
in the middle — an interior optimum, not a knife edge.

## Honest limits of this result

- **It does not make the current regime profitable.** Recent window goes −7.0R → −4.9R: a
  smaller loss, still a loss. This is an improvement, not a fix.
- **Effect size is small against noise.** +0.042R → +0.094R per trade; unpaired t ≈ 0.57. The
  real evidence is the 3-of-3 sign agreement, which is p = 0.125 under a no-effect null. A
  paired per-trade test was not run.
- **These are the development windows.** Not virgin data. Docs/06 already consumed the
  ADA/DOGE/LINK/LTC/AVAX bed, so a clean confirmation needs another fresh set of coins.
- Trade counts shift slightly (173/147/135 → 173/144/134) because a wider target holds trades
  open longer, so marginally fewer new entries fit each window.

**Status: criterion met; live code NOT changed.** Adoption is Chamara's decision.

---

# CONFIRMATION TEST — pre-registered 2026-12-13, BEFORE running

The result above passed on the three development windows. Those are not virgin data, and this
project has already been burned once by adopting on a single view (structural stops, 2026-09-16:
passed every criterion on one window, reversed on all five symbols on the next). This confirms
on coins never used in any test here.

## Coin bed — fixed before any result was seen

**AAVEUSDT, ALGOUSDT, ATOMUSDT, DOTUSDT, ETCUSDT.**

Chosen by a mechanical rule, stated before running: alphabetical order among candidates with
complete Binance perpetual history through 2026-12-04. EOSUSDT was excluded because its data
ends 2025-05-21 — an availability decision, not a performance one. XLM, VET, FIL and UNI also
qualified and are deliberately left unused, reserved for any future test.

None of these five appears in the main set (BTC/ETH/BNB/SOL/XRP) or the Docs/06 exit-test bed
(ADA/DOGE/LINK/LTC/AVAX).

## What will be run

- Reversal gate, `--mode reversal --exit fixed`, live config: kill zone required, 8h/0.5R time
  stop, 2% strict sizing.
- Targets: **2.0R (baseline) vs 2.5R only.** 3.0R was already selected against by criterion 3
  and will not be re-tested.
- Window: `2021-01-01 → 2026-12-04`, the full available history, to maximise sample.
- Metric: total net R and total USD per coin, and summed across the five.

## Confirmation criterion — fixed before running

2.5R is **confirmed** only if both hold:

1. Summed across the five fresh coins, 2.5R improves **both** total R **and** total USD vs 2.0R.
2. 2.5R is better in R on **at least 3 of the 5** coins.

**If either fails, the change is NOT adopted and the live 1:2 stands** — the development-window
pass would then be read as window-specific, exactly as with structural stops.

## Declared in advance

- No coin will be swapped, added or dropped after seeing results.
- No slicing by window, direction, session or any other category to rescue a failing result.
- The absolute profitability of the reversal gate on these coins is **not** the test. The gate is
  known to be negative outside BTC/ETH/BNB. The question is only whether the 2.0R → 2.5R
  *difference* points the same way on data never used.
- Expected outcome: genuinely uncertain. The development result was 3 of 3 windows, which is
  strong; the project base rate is 2 adoptions in 14 ideas, which is not.


---

# CONFIRMATION RESULT — 2026-12-13. **NOT CONFIRMED. 1:2 STANDS.**

Reversal, fixed exit, live config, 2021-01-01 → 2026-12-04, five coins never used here:

| Coin | n | 2.0R | 2.5R | change |
|---|---|---|---|---|
| AAVEUSDT | 165 | −19.5R / −$78 | −30.9R / −$123 | **−11.4R** |
| ALGOUSDT | 59 | −7.1R / −$28 | −16.6R / −$66 | **−9.5R** |
| ATOMUSDT | 145 | −6.9R / −$28 | −5.7R / −$23 | +1.2R |
| DOTUSDT | 162 | −12.3R / −$49 | −18.2R / −$73 | **−5.9R** |
| ETCUSDT | 172 | −2.9R / −$11 | −7.4R / −$29 | **−4.5R** |
| **Total** | **703** | **−48.7R / −$195** | **−78.8R / −$315** | **−30.1R / −$120** |

- Criterion 1 (improves combined R and USD): **FAIL** — worse on both.
- Criterion 2 (better on ≥3 of 5 coins): **FAIL** — better on 1 of 5.

**The 2.5R target is rejected. The live 1:2 is unchanged.** This is idea 14 tested, rejection 12.

## Post-hoc diagnostic — does NOT change the verdict

The mechanism is coherent and explains both results. 2.5R needs a 30% win rate to break even:

| | win% @2.0R | win% @2.5R | above 30%? |
|---|---|---|---|
| BTC/ETH/BNB, dev windows | 35.8 / 40.3 / 34.3 | 34.1 / 36.3 / 30.8 | yes, all three |
| AAVE / ALGO / ATOM / DOT / ETC | 30.9 / 33.9 / 34.3 / 32.3 / 33.1 | 24.7 / 25.4 / **30.2** / 27.0 / 27.9 | only ATOM |

ATOM is the single coin that stayed above breakeven at 2.5R — and the single coin where 2.5R
improved. The rule works exactly where the arithmetic says it should.

The win rate also decays much faster on the fresh coins when the target widens (−4 to −8.5
points) than on the majors (−1.7 to −4.0). So on BTC/ETH/BNB, price that reaches 2R continues
to 2.5R more often than it does elsewhere.

**Why this is not a rescue.** That difference IS the overfit. The development result was a
property of three specific coins' win rates, not a general improvement to the exit. Testing it
further on majors is impossible — BTC/ETH/BNB history is already fully consumed by this and
every earlier test, so there is no virgin data left to settle it on. The idea is closed.

## The methodological lesson, which is the real value here

**Three-of-three window agreement looked like strong replication and was not.** The three windows
share the same three coins, so they are not independent samples — they are one coin set measured
in three periods. Coin-level properties (here, how reliably price continues past 2R) persist
across all three windows and masquerade as a robust effect.

In future: window agreement on a fixed coin set is **weak** evidence. Only a fresh coin bed tests
whether an effect is a property of the strategy rather than of the instruments. This is the second
time this project has been saved by exactly that step (after structural stops, 2026-09-16).
