# Case study: building a trading monitor you can trust

This project started as a data server for chatting about Bitcoin and became an always-on system that alerts,
manages trades and grades itself. Most of the work was not adding features. It was finding out which results were
real. Four episodes show how.

---

## 1. The backtest that was 96% wrong

**Situation.** By mid-September 2026 the continuation gate (enter on a fresh 4H break of structure in the
direction of the daily trend) had a backtest of **+307R** over 25 months, positive on all five coins. It had been
used to justify expanding from two coins to five and to pick the exit rule.

**What was wrong.** The replay recomputed 4H and daily structure once per *completed* candle. At 13:00 it was
evaluating the 12:00–16:00 candle using its final close, high and low, which are values that did not exist until
16:00. The live monitor sees the candle as Binance serves it mid-formation. So the backtest:

- only ever entered breaks that held until the close,
- placed the stop at a low that might not have printed yet, and
- credited the trade with price action from before the entry.

**How it was found.** A real paper trade disagreed with the replay. The live monitor's stop on a 2026-09-03 BTC
trade was $77,854.0; the backtest's stop for the same setup was $76,151.9, a level the live system never used.

**Fix.** `forming_candle()` rebuilds the candle under evaluation from the 1H bars printed so far, and the exit
simulation starts from the part of the entry candle *after* the entry (commit `de703e4`). The corrected replay
reproduces the real trade's stop **to the tick**, which is how we know this is a fix and not just a more
pessimistic model.

| Out of sample, 2023-01 → 2025-02 | Before | After |
|---|---|---|
| Continuation, 5 coins | +307.4R | **+12.8R** |
| Reversal, 3 coins | +61.6R | **+27.6R** |

**Re-measured again 2026-12-13 on current code** (the table above predates the "2% strict" `risk_ok` gate and the
8h reversal time stop): continuation on that same window is **+3.6R**, reversal **+24.3R**. Adding the never-tested
recent window 2025-02 → 2026-12 gives continuation −3.7R and reversal −7.0R. Across all three windows and both
gates, exactly one of six cells is statistically distinguishable from zero — continuation in a trending market
(+0.336R/trade, t = +3.4). See Docs/02 Section "Two entry styles".

Every earlier conclusion was re-tested on the corrected numbers. Some survived for different reasons than before;
the claim that continuation was positive on all five coins did not.

**Lesson.** A backtest is a model of the live system, and the only way to validate it is to compare it with a
real trade, number for number.

---

## 2. Ten ideas, ten rejections

With honest numbers, the obvious next step was to improve the strategy. Each idea was tested out of sample, and
from the fifth one onward the pass rule was written down before running it:

| Idea | Result |
|---|---|
| Filter by trade direction, session, zone type, zone depth (`b01d8d9`) | nothing held across windows |
| Funding-rate confluence (`e719620`) | −6.4R, sign flipped by coin |
| RSI-divergence confluence (`6289fc6`) | kept ~5% of trades and lost most of the edge |
| Structural stops instead of candle stops | **passed** on one window, **failed on all five coins** in the next |
| Trailing exits on reversal trades | won 1 of 3 windows |
| Dropping the London/NY session filter (`38e61e5`) | the added trades lost −16.8R |
| Entering on a CHoCH after a fresh daily flip (`44c7fdd`) | +0.02R per trade, a loss after fees |
| 3 open positions instead of 2 | won the trending window only |
| Daily/weekly loss breaks | earned less and made the worst drawdown *bigger* |
| A higher fee cap | raised the total while flipping the sign on two coins |

The structural-stop result is the one worth remembering. It passed every criterion on one window, and on the
next, never-used window it was **worse on every coin**. Shipping it would have been a regression with a good
spreadsheet behind it.

**Lesson.** Passing on one window is not evidence. The edge here lives in the structure gates and the exits;
filters mostly fit noise.

---

## 3. Deciding before looking

One idea, skipping continuation setups that would need more than 2% risk instead of sizing them up, came out
ahead in two of three windows by accident while answering a different question. Those windows had already been
used many times, so that proved nothing.

So the test was **pre-registered**: the pass rule, the harness and the window (2019-09 → 2021-01, never used by
the project) were written into [`05_preregistration_2pct_strict.md`](05_preregistration_2pct_strict.md) and
committed (`256c07d`) **before** any 2019 data was fetched. The git history proves the order.

Result: +$179 vs +$176, worst drop −$54 vs −$57. Both conditions passed, so it was adopted (`6ee4872`), with
the honest reading recorded next to it: a tie on profit, a gain in risk control. The untouched window is now
spent, and the document says so.

---

## 4. Silent bugs in production

The monitor never crashed. That was the problem: its failures looked like a quiet market. Fifteen defects were
found, most of them by reading the VM's state files after a blunt question from the user, not from the logs.

**The one with a measured cost** (`2b810fc`). When a valid setup arrived while two positions were already open,
it was correctly *not* alerted, but its de-duplication key was still written. An hour later a slot freed up,
every condition still held, and that key suppressed the alert. Price went straight to the 2R target.

**The class behind it** (`d438777`). The bug was "state written on a path that didn't complete". Searching for
that pattern found four more: paper trades saved before the Telegram send (so a retry journalled a trade twice),
the daily heartbeat marked as sent on a failed push, and position flags set before the message announcing them.
Now everything that records "the user was told" is written only after the send succeeds, and rolled back if it
fails.

**The habit that made the fixes count.** For every fix, the fix was reverted and the new tests re-run to confirm
they **fail** on the broken code. A regression test that passes either way proves nothing.

---

## 5. The edge was dead, and the screen that proved it

**Situation.** In December 2026 BTC fell 22% in three weeks and the system lost money through the whole move.
A falling market is not supposed to be a problem for a system that trades both directions. The obvious
hypotheses — a broken gate, the wrong exit, bad luck — were all testable, and all four that were tested came
back clean. Nothing was broken.

**What was actually wrong.** Re-measuring both gates per regime on current code showed that of six
gate × regime cells, exactly **one** was statistically distinguishable from zero: continuation in a sustained
trend, +0.336R/trade, t = +3.4. Everything else sat within about one standard error of nothing. The standing
explanation — and the advice in the trading plan — was that the edge was **dormant**, waiting for a trending
market to return.

**The test that killed it.** "Dormant" is a claim that can be checked: if the edge is real but regime-conditional,
then trades taken during *recent* sustained trends should still earn. Each trade was bucketed by how many
consecutive days the daily trend had held at entry — using the same `trend_1d` the live gate already computes —
and the top bucket compared across eras. The criterion was fixed before the code was written.

| Entries after the daily trend had held 10+ days | n | R/trade |
|---|---|---|
| 2021-01 → 2023-01 | 156 | **+0.603** (t = +3.92) |
| 2023-01 → 2026-12 | 274 | **+0.020** (t = +0.17) |

The old era shows a clean dose-response — +0.111R, +0.236R, +0.603R as trend persistence rises — which is what a
genuine regime-conditional edge looks like. The recent era has no gradient at all. And the dormant hypothesis
fails on its own terms: the recent era produced **274** sustained-trend entries against the old era's **156**.
Nearly twice as many. The trends happened; they stopped paying.

**Dead, not dormant.** The advice to wait for a trending regime was withdrawn from the plan and named as
withdrawn rather than quietly deleted. Checking the other gate against every dataset it had ever run on closed
that one too: **1,158 trades, −0.025R/trade, t = −0.45**. It had never had an edge to lose.

**The screen, and the rule written before it.** With nothing left to tune, the question became whether to build
something else. Three structurally different hypotheses were chosen and ordered by plausibility rather than by
how cheap they were to test: funding carry (a structural payment, not a forecast), cross-sectional momentum
(one coin beating another, not one coin continuing), and volatility-extreme mean reversion. Each got one shot,
one pre-registration, one reserved set of instruments it had never touched, and a bar fixed in advance —
including an **economic** floor, because at $4 risked per trade a real but tiny edge is not worth running.

| Shot | Family | Result |
|---|---|---|
| 1 | Funding carry | −0.146R/trade, t = −2.48 (n = 207) |
| 2 | Cross-sectional momentum | −9.5% annualised, t = −0.37 (308 weeks) |
| 3 | Volatility-extreme mean reversion | −0.062R/trade, t = −1.41 (n = 476) |

All three powered, all three negative, none reaching validation. Carry is the instructive one: the funding
**was** collected, +0.061R/trade exactly as hypothesised — and price cost −0.199R. The premise was right and
it lost anyway, because the payment is about a third of what the directional risk costs to collect it.

**The hard part was not the failures.** Every single family threw up a tempting fragment at the moment it
failed:

- Momentum's legs **inverted** — shorting the losers lost money, so the losers were outperforming. Flip the sign
  and there is a strategy.
- Reversion's long leg — buying after extreme falls — returned **+0.300R/trade over 117 trades**, roughly
  t = +3.4 on its own, with a clean mechanical story: crashes are liquidation-driven, pumps need not be.
- Earlier, a wider 1:2.5 target **passed all three development windows** before dying on fresh coins.

None was acted on. Acting on the winning half of a split chosen after seeing the result is selection, not
discovery, and a mechanism invented afterwards to explain a subgroup is exactly the error that produced
"wait for a trending regime" — which was also plausible, also mechanical-sounding, and also wrong. A screen
that hands you a lead every time it fails is producing noise.

**Conclusion.** Three structural hypotheses, each pre-registered, each failing on a powered sample, on top of
one gate whose edge decayed and one that never had one. The conclusion the project earned is that **no edge is
findable with this toolkit** — OHLC plus funding, retail execution, $200 — and the stopping rule written before
the screen began says to stop rather than start a fourth family.

**Lesson.** The stopping rule is the feature. It was written while three hypotheses were still untested and the
outcome unknown, which is the only moment it could be written honestly. By the time it was due to be obeyed it
cost the project its own premise — and a rule that only binds when it is cheap is not a rule. Total cost of
finding out: **$4**, one real trade.

---

## 6. Operations

- **Hosting.** Binance blocks US IP addresses with HTTP 451, and GitHub Actions runners are in the US. An early
  scheduled workflow went green 19 times in a row while every run fetched nothing, because errors were caught per
  coin. The monitor moved to an Oracle Cloud VM in Mumbai. Lesson: never trust a green tick, read the log.
- **Deploys.** `update.sh` tests the candidate commit in a throwaway git worktree and moves the live checkout only
  if all tests pass. It was verified by deploying a deliberately broken commit, which was refused.
- **Concurrency.** The hourly run, the CLI and the Telegram bot all read-modify-write the same JSON files, so they
  share an `fcntl` lock. The bot saves Telegram's update offset *before* running a command, so a crash can't
  replay a `/took` and log a trade twice.
- **Self-grading.** The weekly scorecard compares the live record with every run of N consecutive backtest trades
  (sliding windows, not shuffling, so the real losing streaks are kept), with a stop rule fixed in code before
  the data arrives.

## Numbers

346 tests · 71% line coverage of the app code (the gates, journal, scorecard and dashboard are 86–99%; the backtester and a CSV importer pull it down) · lint-clean (ruff) · 48+ commits · running since August 2026.
