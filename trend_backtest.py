"""Family D (Docs/09, Docs/14): slow time-series trend following.

Holds long what has risen over the past quarter and short what has fallen,
sized to constant volatility, flipping only when the sign flips. No stop, no
target - that absence is the hypothesis, since the dead gates in gates.py had
both and threw away the December 2026 move while being on the right side of it.

Every parameter here is fixed by Docs/14 and is NOT to be tuned on results.
"""
import argparse
import asyncio
import bisect
import datetime as dt
import math
import statistics as st

import backtest as bt

TAKER_FEE_PCT = 0.05     # per side, on traded notional
LOOKBACK      = 90       # days, the signal's return window
VOL_WINDOW    = 30       # days of realised volatility for sizing
VOL_TARGET    = 0.20     # annualised, per symbol
MAX_LEVERAGE  = 3.0      # cap on the volatility-scaled weight
DAYS_PER_YEAR = 365

DEVELOPMENT = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
VALIDATION  = ["XLMUSDT", "VETUSDT", "FILUSDT", "UNIUSDT", "NEARUSDT"]   # Bed D
# Docs/15 secondary, reported only: the ten coins Docs/06 and Docs/07 consumed
# testing exits and target multiples on the gate strategies, never a trend signal.
WIDER = ["ADAUSDT", "DOGEUSDT", "LINKUSDT", "LTCUSDT", "AVAXUSDT",
         "AAVEUSDT", "ALGOUSDT", "ATOMUSDT", "DOTUSDT", "ETCUSDT"]
BEDS = {"development": DEVELOPMENT, "validation": VALIDATION, "wider": WIDER}


async def symbol_series(symbol: str, start: dt.datetime, end: dt.datetime, lookback: int,
                        lag: int = 0, signal=None):
    """Per-day net and gross returns of the vol-targeted trend position.

    Day t's signal and size are computed from closes up to and including t;
    they earn day t+1's return. Fees are charged on the change in position,
    funding on every settlement inside the day the position is held.

    `lag` delays execution by that many extra days (signal from day t traded at
    the close of day t+lag). It is a harness audit, not a strategy parameter: a
    real effect should decay gradually under a lag, while a lookahead bug
    collapses to nothing.
    """
    warm = max(lookback, VOL_WINDOW) + 5
    s_ms = int((start - dt.timedelta(days=warm)).timestamp() * 1000)
    e_ms = int(end.timestamp() * 1000)
    candles, times = await bt.fetch_history(symbol, "1d", s_ms, e_ms)
    f_times, f_rates = await bt.fetch_funding_history(symbol, s_ms, e_ms)
    if len(candles) < warm + 30:
        return []
    return build_series(candles, times, f_times, f_rates,
                        int(start.timestamp() * 1000), lookback, lag, signal)


def position_for(closes, lookback: int = LOOKBACK, signal=None, prev: float = 0.0,
                 ctx=None, scale: bool = True):
    """The target position from closes ending at the signal day, or None if the
    history is too short or volatility is zero.

    `build_series`, the live paper tracker (trend_paper.py) and the screen
    (screen.py) all size through this one function on purpose: episode 1 of the
    case study was a backtest and a live system that computed different numbers
    for the same setup, and a screen that sizes differently from the strategy it
    promotes would repeat it.

    `signal(ctx, prev) -> -1 | 0 | +1` replaces the default lookback sign, so a
    new idea is a few lines rather than a new backtester. `ctx` always carries
    "closes" and may carry whatever else the bench has aligned to the same days
    - taker flow, funding, breadth, weekday - each a list ending at the signal
    day, so a signal cannot reach past it. Volatility targeting and the cost
    model stay identical across every candidate, which is the only way their
    numbers are comparable.

    `scale=False` turns volatility targeting off and takes the direction at full
    size. It exists for one purpose: a control that shows how much of a result
    is the signal and how much is the sizing.
    """
    if len(closes) < max(lookback, VOL_WINDOW) + 1:
        return None
    rets = [closes[i] / closes[i - 1] - 1 for i in range(len(closes) - VOL_WINDOW, len(closes))]
    vol = st.pstdev(rets) * math.sqrt(DAYS_PER_YEAR)
    if vol <= 0 or closes[-1 - lookback] <= 0:
        return None
    if signal is None:
        direction = 1.0 if closes[-1] > closes[-1 - lookback] else -1.0
    else:
        direction = signal(ctx if ctx is not None else {"closes": closes}, prev)
        if direction is None:
            return None
    if not scale:
        return direction
    return direction * min(MAX_LEVERAGE, VOL_TARGET / vol)


def build_series(candles, times, f_times, f_rates, begin_ms, lookback, lag=0, signal=None,
                 extra=None, scale=True):
    """The whole computation, with no I/O, so tests/test_trend_backtest.py can
    check it against hand-computed numbers on synthetic candles.

    `extra` is {name: list parallel to candles} that the signal sees sliced to
    the signal day - never beyond it, which is the one rule that matters here.
    """
    closes = [c["close"] for c in candles]
    rets = [None] + [closes[i] / closes[i - 1] - 1 for i in range(1, len(closes))]

    out, prev_pos = [], 0.0
    for i in range(len(candles) - 2 - lag):
        ctx = {"closes": closes[:i + 1]}
        for key, values in (extra or {}).items():
            ctx[key] = values[:i + 1]
        pos = position_for(ctx["closes"], lookback, signal, prev_pos, ctx, scale)
        if pos is None:
            continue

        if times[i] < begin_ms:          # warm-up: size the book, record nothing
            prev_pos = pos
            continue

        j = i + lag
        gross = pos * rets[j + 1]
        fee = abs(pos - prev_pos) * TAKER_FEE_PCT / 100.0
        # The return earned runs from the close of day j (= times[j+1]) to the
        # close of day j+1 (= times[j+2]); funding settled inside that window is
        # what the position actually pays.
        lo = bisect.bisect_right(f_times, times[j + 1])
        hi = bisect.bisect_right(f_times, times[j + 2])
        funding = pos * sum(f_rates[lo:hi]) / 100.0      # longs pay positive funding
        out.append({"t": times[j + 1], "date": candles[j + 1]["open_time"][:10],
                    "gross": gross, "net": gross - fee - funding,
                    "fee": fee, "funding": funding, "pos": pos,
                    "bh": rets[j + 1]})
        prev_pos = pos
    return out


def portfolio(per_symbol: dict):
    """Equal weight across whichever symbols have a position that day."""
    days = {}
    for rows in per_symbol.values():
        for r in rows:
            days.setdefault(r["date"], []).append(r)
    series = []
    for date in sorted(days):
        rows = days[date]
        n = len(rows)
        series.append({
            "date": date, "n": n,
            "net": sum(r["net"] for r in rows) / n,
            "gross": sum(r["gross"] for r in rows) / n,
            "fee": sum(r["fee"] for r in rows) / n,
            "funding": sum(r["funding"] for r in rows) / n,
            "bh": sum(r["bh"] for r in rows) / n,
        })
    return series


def stats(daily: list, key: str = "net") -> dict:
    r = [d[key] for d in daily]
    n = len(r)
    if n < 2:
        return {"n": n}
    mean, sd = st.mean(r), st.pstdev(r)
    ann_ret, ann_vol = mean * DAYS_PER_YEAR, sd * math.sqrt(DAYS_PER_YEAR)
    equity, peak, mdd = 1.0, 1.0, 0.0
    for x in r:
        equity *= 1 + x
        peak = max(peak, equity)
        mdd = min(mdd, equity / peak - 1)
    return {"n": n, "ann_ret": ann_ret, "ann_vol": ann_vol,
            "sharpe": ann_ret / ann_vol if ann_vol else 0.0,
            "t": mean / (sd / math.sqrt(n)) if sd else 0.0,
            "total": equity - 1, "mdd": mdd}


def show(label: str, s: dict) -> None:
    if s.get("n", 0) < 2:
        print(f"{label:28s} too few days")
        return
    print(f"{label:28s} days={s['n']:5d}  ann {100 * s['ann_ret']:+7.1f}%  "
          f"vol {100 * s['ann_vol']:5.1f}%  Sharpe {s['sharpe']:+5.2f}  t {s['t']:+5.2f}  "
          f"total {100 * s['total']:+8.1f}%  maxDD {100 * s['mdd']:6.1f}%")


async def run(symbols: list, start: dt.datetime, end: dt.datetime, lookback: int,
              label: str, eras: bool = True, lag: int = 0):
    per = {}
    for sym in symbols:
        rows = await symbol_series(sym, start, end, lookback, lag)
        per[sym] = rows
        print(f"  {sym:9s} {len(rows):5d} position-days")
    for sym, rows in per.items():
        if rows:
            show(f"  {sym} net", stats(rows, "net"))
    daily = portfolio(per)
    if not daily:
        print("no data")
        return None, None

    print()
    show(f"{label} NET", stats(daily, "net"))
    show(f"{label} gross", stats(daily, "gross"))
    show(f"{label} buy & hold", stats(daily, "bh"))
    net = stats(daily, "net")
    costs = sum(d["fee"] for d in daily) * DAYS_PER_YEAR / len(daily)
    fund = sum(d["funding"] for d in daily) * DAYS_PER_YEAR / len(daily)
    print(f"{'':28s} fees {100 * costs:.1f}%/yr   funding {100 * fund:+.1f}%/yr")

    if eras:
        print()
        for name, a, b in (("2021-01 to 2023-01", "2021-01-01", "2023-01-01"),
                           ("2023-01 to 2026-12", "2023-01-01", "2026-12-31")):
            sub = [d for d in daily if a <= d["date"] < b]
            if len(sub) > 30:
                show(f"  era {name}", stats(sub, "net"))
    return net, stats(daily, "bh")


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bed", default="development", choices=list(BEDS))
    ap.add_argument("--start", default="2021-01-01")
    ap.add_argument("--end", default="2026-12-15")
    ap.add_argument("--lookback", type=int, default=LOOKBACK)
    ap.add_argument("--lag", type=int, default=0,
                    help="Harness audit, not a strategy knob: delay execution by N days.")
    ap.add_argument("--robustness", action="store_true",
                    help="Also print the other lookbacks in the 30/60/90/180 grid. Docs/14: reported only, "
                         "cannot rescue a failed verdict.")
    args = ap.parse_args()

    start = dt.datetime.fromisoformat(args.start).replace(tzinfo=dt.timezone.utc)
    end = dt.datetime.fromisoformat(args.end).replace(tzinfo=dt.timezone.utc)
    symbols = BEDS[args.bed]

    print(f"TREND FOLLOWING (Docs/14 90d, Docs/15 30d) - {args.bed} bed, {args.start} to {args.end}")
    print(f"signal {args.lookback}d sign | vol target {100 * VOL_TARGET:.0f}% | "
          f"max {MAX_LEVERAGE}x | fee {TAKER_FEE_PCT}%/side | funding charged"
          + (f" | EXECUTION LAGGED {args.lag}d" if args.lag else "") + "\n")
    net, bh = await run(symbols, start, end, args.lookback, args.bed.upper(), lag=args.lag)

    if args.robustness:
        print("\n--- robustness (reported only, Docs/14) ---")
        for lb in (30, 60, 90, 180):
            if lb == args.lookback:
                continue
            per = {s: await symbol_series(s, start, end, lb) for s in symbols}
            show(f"  lookback {lb}d NET", stats(portfolio(per), "net"))

    if net and bh:
        print("\n--- Docs/14 bar ---")
        checks = [("1 statistical  t >= 2.0", net["t"] >= 2.0, f"t = {net['t']:+.2f}"),
                  ("2 economic     Sharpe >= 0.50", net["sharpe"] >= 0.5,
                   f"Sharpe = {net['sharpe']:+.2f}"),
                  ("4 powered      >= 1500 days", net["n"] >= 1500, f"{net['n']} days"),
                  ("5 beats hold   Sharpe > B&H", net["sharpe"] > bh["sharpe"],
                   f"{net['sharpe']:+.2f} vs {bh['sharpe']:+.2f}")]
        for name, ok, detail in checks:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name:32s} {detail}")
        print("\n  Validation bed runs only if all of the above pass.")


if __name__ == "__main__":
    asyncio.run(main())
