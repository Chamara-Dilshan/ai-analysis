# Pre-registration — eight candidates that are not trend

**Written 2026-12-18, BEFORE any of them was run.** Bench: `screen.py --bench flow`.
Parent: Docs/16.

## Why these eight

Docs/16 benched twelve candidates and found the trend family **saturated**: nine of the twelve
were variants of one idea, they agreed with each other, and the only candidate to survive
correction (tsmom 14d) was withdrawn when Bed D ranked it third. More horizons, more smoothing
and more triggers cannot produce a new finding — they can only inflate the correction.

So every candidate here reads a **channel that is not price direction**.

## What is testable, and what is not

| channel | history on Binance | usable |
|---|---|---|
| Taker-buy base volume | **in every kline, full history** | **yes** |
| Funding rate | full history | **yes** |
| Volume, trade count | full history | **yes** |
| Open interest | ~30 days | **no** |
| Long/short account ratio | ~30 days | **no** |
| Order book depth | not historical at all | **no** |

Open interest and the long/short ratio are the two most interesting non-trend channels and
**neither can be backtested** — Binance keeps about a month. Testing them would mean collecting
data forward for a year first. That is a real limit on this project, and it is written here so
it is not rediscovered later as a surprise.

## The eight, fixed now

| candidate | channel | mechanism | honest prior |
|---|---|---|---|
| taker flow 7d / 30d | taker-buy share of volume | aggressive buyers dominating is pressure that has to be absorbed | **best of the eight.** It is genuinely different information and it is not a price lag. |
| taker divergence | flow vs price | heavy buying while price falls = flow leads price; flat when they agree | plausible mechanism, but "divergence" strategies are a classic place to find patterns that are not there |
| funding crowd | funding rate | positive funding = crowd is long; follow it | Docs/10 tested *collecting* funding and failed. This asks whether the positioning predicts price. |
| funding fade | funding rate | the exact mirror: fade the crowd | **Declared together on purpose.** They cannot both be right, and a win by one is one result, not two. |
| breadth | the whole bed | share of the universe above its own 30-day price = risk-on/off | a market-wide state rather than a per-coin one, which is the part that is new |
| volume shock | volume | follow the direction of a day that trades far above normal, hold until the next | volume as trigger rather than price; weak prior |
| weekend | the calendar | long Saturday and Sunday, flat otherwise — thin books are said to drift | **weakest of the eight**, included because it is fixed rather than fitted and costs nothing |

## The bar

Unchanged in spirit from Docs/09, corrected for the fact that this project has now benched a
lot of ideas:

1. **Within this bench**, Bonferroni over 8 candidates: **t >= 2.73**.
2. **Across everything benched** — Docs/16's twelve plus these eight, 20 in total:
   **t >= 3.02**. **This is the bar that counts.** Twenty tries is twenty tries whether they
   were run on the same day or not.
3. **Reproduction**, which is what killed Docs/16's survivor: any candidate clearing the bar is
   then run on **Bed D**, already spent on the trend family and therefore free for this one. It
   must stay positive there. A candidate that wins on the development bed and does not
   reproduce is withdrawn, exactly as tsmom 14d was.
4. Only after 2 and 3 does a candidate earn a **pre-registration and Bed E**.

## Declared in advance

- All eight are reported, whatever they do.
- `funding crowd` and `funding fade` are mirrors. Whichever wins, the family counts as **one**
  result, and the losing twin is not evidence for anything.
- No parameter is tuned after the run. 7 and 30 days for flow, 0.5 for breadth, 2x for volume
  shock, Saturday-Sunday for the weekend — all fixed here.
- **Beds E and F are not touched by this document.** Bed D may be used for the reproduction
  check in condition 3 and for nothing else.
- **Expected outcome: most of these fail.** Taker flow is the only one I would put above a
  coin flip, and the weekend candidate is in the list mainly to show what a fixed, unfitted
  calendar rule looks like when it is tested rather than argued about.

---

# RESULT — 2026-12-18. **All eight failed. Nothing promoted.**

Development bed, 2021-01-01 → 2026-12-15, 2,173 days, the same cost model as every other
candidate this project has benched.

| candidate | ann. | Sharpe | t | max DD | |
|---|---|---|---|---|---|
| breadth | +17.2% | +0.86 | +2.09 | **−44.2%** | raw pass only |
| weekend | +5.6% | +0.55 | +1.33 | −17.7% | — |
| funding crowd | +1.7% | +0.11 | +0.28 | −32.3% | — |
| volume shock | +1.0% | +0.07 | +0.17 | −23.3% | — |
| funding fade | −2.9% | −0.19 | −0.46 | −41.8% | — |
| taker flow 7d | −5.7% | −0.33 | −0.81 | −54.1% | — |
| taker flow 30d | −6.3% | −0.35 | −0.86 | −57.1% | — |
| **taker divergence** | **−9.8%** | **−1.08** | **−2.63** | −48.9% | — |
| *buy and hold* | *+63.8%* | *+0.91* | *+2.22* | *−79.0%* | benchmark |

**Within this bench (t >= 2.73): 0 survive. Across all 20 benched (t >= 3.02): 0 survive.**

## The prediction in this document was wrong, in the useful direction

Docs/17 said, before the run: *"Taker flow is the only one I would put above a coin flip."* It
came **last**. The two plain taker-flow candidates are negative, and the divergence version is
the most negative row on the board at t = −2.63.

That is worth more than it looks. Order flow was the best remaining story — genuinely different
information, a real mechanism, and not a lag of price. Measured, it is not there. A prediction
written down in advance and then falsified is the only kind that teaches anything, and this one
closes the most plausible non-trend channel that could actually be tested.

## Breadth is not a new family

Breadth was the only positive row at the raw bar, and it is **not** independent evidence: the
share of the bed above its own 30-day price **is** the trend signal, aggregated across symbols
instead of read per symbol. It belongs to the family Docs/16 already called saturated, it
carries a **−44.2%** drawdown against the −18.5% of the 30-day signal that is already in paper
trial, and it does not clear the corrected bar. It is not promoted and it is not pursued.

## Funding says nothing about price, in either direction

`funding crowd` (+0.11) and `funding fade` (−0.19) are mirrors and both are zero. Docs/10 found
that funding **is** collectable (+0.061R/trade) but that the price risk of collecting it costs
more. This adds the other half: the positioning that funding reveals does not predict price
either. The funding channel is now closed from both ends.

## Consequence

- **Beds E and F remain unspent.** Twenty candidates benched, zero survivors.
- **The honest state of the search:** one strategy has ever cleared a pre-registered
  out-of-sample bar (Docs/15), and it is in a paper trial that has recorded nothing yet.
  Everything since has failed.
- **The two channels most likely to hold something cannot be tested at all.** Open interest and
  the long/short account ratio have ~30 days of history on Binance. Testing them means
  collecting daily from now and waiting a year. That is the only remaining idea in this project
  that is not already known to fail, and it cannot be hurried.
