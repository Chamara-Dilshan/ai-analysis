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
