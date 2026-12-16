# Risk sizing review — what size does the measured edge actually support?

**Written 2026-12-17, after the live record reached 41 trades at −4.1R.**

Docs/05–12 all ask the same question: *is there an edge?* This asks a different one, and it is
the only question left that can be answered without new data: **given the expectancy that was
actually measured, what position size is defensible?**

It consumes no validation bed. It re-reads the R sequences already committed in
`scorecard_reference.json` plus the live paper record. Reproduce with:

```
python risk_sizing_review.py
```

## Where the record stands

41 closed paper trades, **−4.11R**, 29.3% wins, inside the −11.4R to +20.0R band the backtests
produce for 41 consecutive trades. Nothing is broken; this is what a zero-expectancy system
does once fees are paid.

| Window | n | total | R/trade | t | win rate | avg win | avg loss |
|---|---|---|---|---|---|---|---|
| Trending 2021-01 → 2023-01 | 395 | +116.1R | +0.294 | +2.35 | 32.2% | +2.52R | −0.76R |
| Choppy 2023-01 → 2025-02 | 420 | +34.1R | +0.081 | +1.10 | 33.6% | +1.79R | −0.78R |
| Recent 2025-02 → 2026-11 | 351 | +6.6R | +0.019 | +0.22 | 29.1% | +1.91R | −0.76R |
| All backtest | 1,166 | +156.7R | +0.134 | +2.39 | 31.7% | +2.08R | −0.77R |
| **Live paper** | **41** | **−4.1R** | **−0.100** | **−0.45** | **29.3%** | **+1.88R** | **−0.92R** |

The all-backtest row is carried by the trending era, whose edge Docs/08 found dead. The recent
row — the only one measured on a market the system has not already been tuned through — is
**+0.019R per trade**, which is zero.

At the live payoff shape (+1.88R per win, −0.92R per loss) the system needs a **32.9%** win
rate to stand still. It is running 29.3%. The 3.6-point gap is well inside the noise of 41
trades; that is the point — the record is not distinguishable from break-even in either
direction.

## The December illustration

Between 2026-11-24 and 2026-12-16, BTC fell **28.4%**, ETH 20.9%, BNB 23.3%. Over that stretch
the monitor fired 15 trades, **14 of them short**, and lost **−2.2R**.

Direction was not the problem. A system that was short into a 28% collapse and still lost is a
system whose entries and exits do not convert a correct view into money: stops are hit on
retracements inside the move, and the fixed 2R target leaves the rest of it on the table. This
is not a new finding — Docs/08 and the case study reached it from the other end — but it is the
cleanest demonstration of it in the record so far, and it is why **no change to position size
can fix this**. Size multiplies the result; it cannot change its sign.

## What size the measured edge supports

The growth-optimal share of capital to risk per trade is `f* = mean(R) / var(R)` — what to risk
if the measured expectancy were the true one. A quarter of it is the usual margin for the fact
that it is an estimate, not a fact.

| Window | mean R | variance | full Kelly | quarter Kelly |
|---|---|---|---|---|
| Trending 21-23 | +0.294 | 6.16 | +4.77% | +1.19% |
| Choppy 23-25 | +0.081 | 2.28 | +3.56% | +0.89% |
| **Recent 25-26** | **+0.019** | **2.56** | **+0.73%** | **+0.18%** |
| All backtest | +0.134 | 3.69 | +3.64% | +0.91% |
| Live paper | −0.100 | 2.05 | −4.90% | −1.22% |

**The plan risks 2%.** That is above *full* Kelly on recent data, and more than twice quarter
Kelly on the most favourable estimate available. The 2% was set in Docs/02 when the backtest
said +307R; it was never re-derived after the look-ahead fix cut that to +12.8R, and it has
survived every re-measurement since by inertia rather than by evidence.

## What each risk setting does to $200

Block bootstrap, 200 trades, 20,000 runs, blocks of 10 so real losing streaks stay intact.
"Touches −$100" is the plan's own stop-real-money line.

Resampled from **all backtest trades** (mean +0.134R — the most optimistic pool there is):

| risk | median | 10th | 90th | touches −$100 | in profit | median worst drop |
|---|---|---|---|---|---|---|
| 0.5% | $224 | $189 | $277 | 0.0% | 79.6% | −$20 |
| 1.0% | $247 | $177 | $374 | 0.9% | 78.3% | −$44 |
| **2.0%** | $288 | $150 | $635 | **49.5%** | 75.5% | −$99 |
| 3.0% | $319 | $123 | $997 | 90.6% | 72.6% | −$162 |
| 5.0% | $340 | $73 | $2,019 | 99.9% | 66.5% | −$306 |

Resampled from the **recent window** (mean +0.019R — the honest pool):

| risk | median | 10th | 90th | touches −$100 | in profit |
|---|---|---|---|---|---|
| 0.5% | $202 | $171 | $242 | 0.0% | 52.4% |
| 1.0% | $201 | $145 | $287 | 2.6% | 50.5% |
| **2.0%** | $192 | $101 | $388 | **62.5%** | 47.0% |
| 3.0% | $177 | $68 | $497 | 95.0% | 43.6% |
| 5.0% | $132 | $28 | $701 | 100.0% | 37.3% |

Resampled from the **live paper record** (mean −0.100R):

| risk | median | 10th | 90th | touches −$100 | in profit |
|---|---|---|---|---|---|
| 0.5% | $179 | $156 | $208 | 0.0% | 17.1% |
| 1.0% | $159 | $121 | $215 | 4.2% | 15.9% |
| **2.0%** | $121 | $71 | $220 | **75.1%** | 13.7% |
| 5.0% | $43 | $12 | $183 | 100.0% | 8.7% |

Read the middle table as the main result. Raising risk does not move the median outcome
anywhere good — it goes **down**, from $202 at 0.5% to $132 at 5% — while the chance of
touching the drawdown stop goes from nothing to certain. That is volatility drag doing what it
does to a near-zero edge: the arithmetic mean is flat, so every extra unit of variance is
subtracted from the growth rate.

Even on the flattering all-backtest pool, 2% gives a **coin-flip chance** of touching the $100
line within 200 trades. The stop rule was written to be a rare event. At 2% it is the base case.

## The exchange minimum, not the plan, is choosing the size

Lowering `risk_pct` on a $200 account is not actually available, and the reason is in the code
rather than in the statistics.

`gates.py` sizes every setup to `max(RISK_PCT, MIN_NOTIONAL x stop% / CAPITAL)` and then skips
it if that exceeds `RISK_PCT` — the "2% strict" rule from Docs/05. Binance's $100 minimum
notional therefore sets a **maximum** stop distance: on $200, a trade can only be sized inside
the plan if its stop is no wider than the dollars at risk expressed as a percent.

The fee gate pushes from the other side. Round-trip taker fees are 0.1% of notional, and
notional is `risk$ / stop%`, so fees as a share of risk are `0.1 / stop%` — **independent of
account size**. The 10% cap therefore sets a **minimum** stop distance of 1%.

| stop distance | risk % needed to reach $100 | fees as % of risk | passes at 2% | at 1% | at 0.5% |
|---|---|---|---|---|---|
| 0.50% | 0.25% | 20.0% | fee gate fails | fails | fails |
| 1.00% | 0.50% | 10.0% | **yes** | **yes** | **yes** |
| 2.00% | 1.00% | 5.0% | **yes** | **yes** | no |
| 4.00% | 2.00% | 2.5% | **yes** | no | no |
| 5.00% | 2.50% | 2.0% | no | no | no |

So on $200 at 2% the system can only trade setups whose stop sits between **1% and 4%** away.
At 1% risk that band is 1%–2%. At 0.5% it is a single point and the monitor would stop firing
almost entirely.

Replaying the live gates over 2025-12 → 2026-12 (280 setups on the live coin lists) puts
numbers on it. Median stop distance is **1.9%**, with a 10th-to-90th range of 1.1% to 3.3%. Of
the setups the system takes today:

| risk setting | widest stop it can size | share of today's setups still tradable |
|---|---|---|
| 0.5% | 1.0% | **0.4%** |
| 1.0% | 2.0% | 55.0% |
| 1.5% | 3.0% | 82.9% |
| 2.0% | 4.0% | 100% (by construction — the live rule already filters to this) |

Two consequences, and they matter more than anything else in this document:

1. **The plan's "2% risk" was never a risk decision.** It is Binance's $100 minimum wearing a
   risk rule's clothing. On this account size it cannot be lowered to what the edge supports
   without switching the system off.
2. **The account size is choosing the strategy family.** Anything that holds for days needs a
   stop of 5–10%, which needs $5–10 at risk per trade — $250–500 at 2%, or $500–1,000 at the
   0.9% that quarter Kelly actually supports. A $200 account can only reach tight-stop intraday
   setups: the most crowded, most fee-taxed end of the menu, and precisely the end where this
   project has spent two years finding nothing. That is a fact about exchange minimums, not an
   argument for funding the account.

## Decision

1. **Real money stays at zero.** No strategy has cleared the Docs/09 bar, and at a measured
   expectancy of zero the growth-optimal size is zero at any account size.
2. **`risk_pct` stays at 2 for the paper record** — not because 2% is defensible, but because
   below about 1.5% the gates stop firing and the forward record, which is the only live
   evidence this project has, stops producing data. The honest label for the current setting is
   written down above: it is the exchange minimum, not a risk choice.
3. **If real money is ever used again**, the size the measured edge supports is 0.5–0.9% per
   trade (quarter Kelly on the full backtest; less on recent data), and the same setups only
   stay tradable at that size on roughly $450–900 of capital. Both halves of that sentence have
   to hold at once, and today neither does.
4. **Nothing here is an improvement to the strategy.** Size changes the spread of outcomes, not
   their sign.

## Honest limits

- `f* = mean/var` assumes the measured expectancy is the true one and that trades are
  independent and identically distributed. None of those is exactly true, which is the argument
  for a quarter of it rather than for the figure itself.
- The bootstrap keeps streaks only *within* 10-trade blocks; regime-length runs of losses are
  under-represented, so the drawdown figures are if anything optimistic.
- 41 live trades is too few to estimate anything. The live pool is shown for completeness, not
  as evidence.
- The $100 stop is measured from the running high in dollars, as `journal.py` measures it.
