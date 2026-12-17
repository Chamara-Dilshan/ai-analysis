# Forward collection — the only untested channel left, and why it takes a year

**Written 2026-12-18.** Code: `collect.py`. Started collecting **2026-12-18**, with 21 days of
backfill reaching **2026-11-27**.

## Why this exists

Docs/16 benched twelve candidates and found the trend family saturated. Docs/17 benched eight
more on every non-trend channel that has history — taker flow, funding positioning, breadth,
volume, calendar — and **all eight failed**, including the one it predicted would do best.

Twenty candidates, zero survivors. What is left is not a cleverer strategy. It is **data this
project has never been able to see**:

| channel | history Binance keeps | testable today |
|---|---|---|
| Open interest | ~30 days | **no** |
| Top traders' account ratio | ~30 days | **no** |
| Top traders' position ratio | ~30 days | **no** |
| Global account long/short ratio | ~30 days | **no** |
| Taker long/short ratio (endpoint) | ~30 days | **no** |

Open interest is the one genuinely different thing left. Price says what happened; open
interest says **how much money is still in the position**. A move on rising open interest is
new money committing; the same move on falling open interest is people getting out. Those are
different events and price alone cannot distinguish them.

Every attempt to test that has been impossible for the same reason, so the answer is to stop
trying to test it and start writing it down.

## What is collected

Five endpoints, hourly, for **twenty symbols** — the development bed, Bed D, and the two
reserved beds — appended to `oi_data/<endpoint>/<SYMBOL>.jsonl`, one JSON object per line.

Each daily run asks for the last ~500 hours and keeps only what is newer than the file's last
row, so the VM can be down for a fortnight without leaving a hole. About **5.8 MB per 21 days**,
roughly **100 MB a year**.

```
30 1 * * *  /home/ubuntu/trading-analysis/run-collector.sh >> /home/ubuntu/collector.log 2>&1
```

`python collect.py --status` prints coverage, gaps, and how many days remain before the data is
usable.

## The reserved beds are collected but not readable

Beds E and F are collected from day one. **Collecting is not looking.** A validation bed is
spent when a *result* is read from it, and nothing here reads anything.

The alternative — collecting only the spent beds — would mean that on the day a signal is
finally found, there is no history for the beds that would validate it, and the wait starts
again. That is the exact mistake this file exists to prevent.

**Rule, fixed now: no file under `oi_data/` for a Bed E or Bed F symbol may be read until a
pre-registration naming that bed has been committed.** The symbols are listed in
`collect.RESERVED` so the boundary is in the code and not only in this document.

## When it becomes testable

**365 days of history, and not before.** On 20 symbols at hourly resolution that is a large
sample of rows but a small sample of *market regimes*, which is what actually limits a result.
Less than a year and a finding would be a statement about one stretch of market, which is how
the continuation gate came to look alive in 2021-23.

Nothing about this is urgent. **A year of waiting costs nothing**, because the alternative is
not a faster test — it is no test at all.

## Found while building it

**Bed F is already decaying.** `MKRUSDT` is `SETTLING` on Binance futures — being delisted —
and returns an empty response on all five endpoints. Bed F is effectively four symbols, and
`collect.py` reports those five failures on every run rather than hiding them.

That is worth recording for its own sake: **a reserved bed is not a stable asset.** Docs/09
treated the three beds as a budget to be spent carefully, and the beds are quietly rotting
while they wait. A bed held for years may not be there when it is finally needed.

## What this does not promise

It is **a year of data collection, not a strategy**. When the year is up the test still has to
be pre-registered, still has to clear a bar corrected for the twenty-plus candidates already
benched, and still has to reproduce out of sample. The base rate of this project is 1 pass in
21 attempts, and nothing here changes that prior. The only thing it changes is that the
question becomes askable.
