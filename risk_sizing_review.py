"""How large should a trade be, given what the edge actually measures?

Docs/13. This asks a different question from the screens in Docs/05-12: those
ask whether an edge exists, this asks what position size is defensible GIVEN a
measured expectancy. It needs no new data and consumes no validation bed - it
re-reads the R sequences already committed in scorecard_reference.json plus the
live paper record.

Three outputs:

1. Expectancy per window, with the win rate the current payoff shape needs to
   break even.
2. The growth-optimal (Kelly) fraction f* = mean(R) / var(R), i.e. the share of
   capital to risk per trade if the measured expectancy were the true one. The
   plan's 2% is compared against a quarter of that, the usual safety margin.
3. A block bootstrap of a $200 account over N trades at several risk settings,
   reporting the chance of touching the plan's $100 drawdown stop. Blocks of 10
   keep real losing streaks intact, as scorecard.py does.

    python risk_sizing_review.py
"""
import argparse
import json
import math
import random
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BLOCK = 10               # bootstrap block length, trades
START_CAPITAL = 200.0
DRAWDOWN_STOP = 100.0    # config.toml drawdown_stop_usd

# Live paper record, read from the published dashboard on 2026-12-17 (41 closed
# trades, -4.11R). Kept here so the review runs off the VM, where
# paper_trades.json lives; the file is preferred when it has trades.
LIVE_SNAPSHOT = [
    -1.089, 1.901, -0.580, -1.092, -1.081, -1.066, -1.084, 1.118, 0.491, -1.051,
    -1.050, -1.100, -1.035, 1.966, -1.039, 0.946, -1.058, -1.049, -1.081, -0.072,
    -1.048, -1.037, 3.612, -1.084, 4.468, 1.306, -1.085, 1.911, 1.930, 0.924,
    -0.036, -1.069, -1.037, -1.035, -1.040, -1.057, 1.973, -0.064, -0.411,
    -1.053, -1.073,
]


def live_record() -> list:
    """Closed paper trades from the journal if present, else the snapshot."""
    path = ROOT / "paper_trades.json"
    try:
        trades = json.loads(path.read_text())
    except (OSError, ValueError):
        return LIVE_SNAPSHOT
    closed = [t["r"] for t in trades if t.get("status") in ("win", "loss") and "r" in t]
    return closed or LIVE_SNAPSHOT


def describe(name: str, r: list) -> None:
    n, m, sd = len(r), st.mean(r), st.pstdev(r)
    t = m / (sd / math.sqrt(n)) if sd else 0.0
    wins = [x for x in r if x > 0]
    losses = [x for x in r if x <= 0]
    print(f"{name:16s} n={n:5d}  total={sum(r):+8.1f}R  mean={m:+.3f}R  sd={sd:4.2f}  "
          f"t={t:+5.2f}  win={100 * len(wins) / n:4.1f}%  "
          f"avg win={st.mean(wins):+.2f}R  avg loss={st.mean(losses):+.2f}R")


def breakeven_win_rate(r: list) -> float:
    """The win rate this payoff shape needs just to stand still."""
    w = st.mean([x for x in r if x > 0])
    l = -st.mean([x for x in r if x <= 0])
    return 100 * l / (w + l)


def simulate(pool: list, risk_pct: float, trades: int, runs: int, seed: int) -> dict:
    """Block bootstrap of a $200 account risking risk_pct of CURRENT equity."""
    rnd = random.Random(seed)
    ends, worst, touched, profitable = [], [], 0, 0
    for _ in range(runs):
        equity = peak = START_CAPITAL
        drop, hit, i = 0.0, False, 0
        while i < trades:
            start = rnd.randrange(len(pool))
            for j in range(BLOCK):
                if i >= trades:
                    break
                equity += equity * risk_pct / 100.0 * pool[(start + j) % len(pool)]
                peak = max(peak, equity)
                drop = min(drop, equity - peak)
                hit = hit or (peak - equity >= DRAWDOWN_STOP)
                i += 1
        ends.append(equity)
        worst.append(drop)
        touched += hit
        profitable += equity > START_CAPITAL
    ends.sort()
    return {"median": ends[runs // 2], "p10": ends[runs // 10], "p90": ends[9 * runs // 10],
            "stop_pct": 100 * touched / runs, "profit_pct": 100 * profitable / runs,
            "worst": st.median(worst)}


def tradable_band() -> None:
    """Which stop distances a $200 account can actually trade, per risk setting.

    gates.py sizes to max(RISK_PCT, MIN_NOTIONAL * stop% / CAPITAL) and skips the
    setup when that exceeds RISK_PCT, so the $100 minimum notional caps the stop
    distance. Round-trip fees are 0.1% of notional and notional is risk$/stop%,
    so fees as a share of risk are 0.1/stop% whatever the account size - which
    floors the stop distance at the 10% fee cap.
    """
    import gates
    import risk as risk_mod
    cap_usd, fee_cap = gates.CAPITAL, gates.MAX_FEE_PCT_OF_RISK
    print(f"\n=== Stop distances a ${cap_usd:.0f} account can trade "
          f"(${risk_mod.MIN_NOTIONAL_USD:.0f} min notional, {fee_cap:.0f}% fee cap) ===")
    print(f"{'stop%':>6} {'risk% to reach min':>19} {'fees % of risk':>15}  tradable at")
    for d in (0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 8.0):
        need = risk_mod.MIN_NOTIONAL_USD * d / cap_usd
        fee = 100 * (2 * risk_mod.DEFAULT_TAKER_FEE_PCT / 100) / (d / 100)
        if fee > fee_cap:
            verdict = "nothing - fees exceed the cap"
        else:
            ok = [f"{r}%" for r in (0.5, 1.0, 2.0) if need <= r]
            verdict = ", ".join(ok) or "nothing - stop too wide for the $100 minimum"
        print(f"{d:6.2f} {need:19.2f} {fee:15.1f}  {verdict}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--trades", type=int, default=200, help="trades per simulated run")
    ap.add_argument("--runs", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    windows = json.loads((ROOT / "scorecard_reference.json").read_text())["windows"]
    pools = {k: v["r"] for k, v in windows.items()}
    pools["ALL backtest"] = [x for v in windows.values() for x in v["r"]]
    pools["LIVE paper"] = live_record()

    print("=== Expectancy of the live configuration, per window ===")
    for name, r in pools.items():
        describe(name, r)
    live = pools["LIVE paper"]
    print(f"\nLive payoff needs a {breakeven_win_rate(live):.1f}% win rate to break even; "
          f"it has {100 * sum(1 for x in live if x > 0) / len(live):.1f}%.")

    print("\n=== Risk per trade the measured edge supports ===")
    print("f* = mean(R)/var(R) is the growth-optimal share of capital to risk per trade")
    print("if that expectancy is the true one. A quarter of it is the usual margin for")
    print("the fact that it is an estimate.\n")
    print(f"{'window':16s} {'mean R':>8} {'var':>6} {'full Kelly':>11} {'quarter':>9}")
    for name, r in pools.items():
        m, v = st.mean(r), st.pvariance(r)
        print(f"{name:16s} {m:+8.3f} {v:6.2f} {100 * m / v:+10.2f}% {100 * m / v / 4:+8.2f}%")

    for name in ("ALL backtest", "recent", "LIVE paper"):
        pool = pools[name]
        print(f"\n=== ${START_CAPITAL:.0f} over {args.trades} trades, resampled from {name} "
              f"(mean {st.mean(pool):+.3f}R) ===")
        print(f"{'risk':>5} {'median $':>9} {'10th':>7} {'90th':>7} "
              f"{'touches -$' + str(int(DRAWDOWN_STOP)):>13} {'in profit':>10} {'median worst':>13}")
        for risk in (0.5, 1.0, 2.0, 3.0, 5.0):
            d = simulate(pool, risk, args.trades, args.runs, args.seed)
            print(f"{risk:4.1f}% {d['median']:9.0f} {d['p10']:7.0f} {d['p90']:7.0f} "
                  f"{d['stop_pct']:12.1f}% {d['profit_pct']:9.1f}% {d['worst']:12.0f}")

    tradable_band()

    print("\nNot advice. Sizing math on measured expectancy; the expectancy itself is")
    print("what Docs/08-12 found to be indistinguishable from zero.")


if __name__ == "__main__":
    main()
