"""Family B (Docs/09, Docs/11): cross-sectional momentum screen.

Ranks a universe by trailing return each Monday, holds the top quintile long
against the bottom quintile short, equal weight, no leverage. This is a
PORTFOLIO strategy -- there is no per-trade stop, so results are weekly
returns, not R-multiples (see Docs/11 for the translated bar).

Every parameter is fixed by Docs/11 and is NOT to be tuned on results.
"""
import argparse, asyncio, bisect, datetime as dt, math, statistics
import backtest as bt

TAKER_FEE_PCT = 0.05     # per side, on turnover
LOOKBACK_D    = 30
QUINTILE      = 0.20
REBAL_WEEKDAY = 0        # Monday


async def load(symbol, s_ms, e_ms):
    c1d, t1d = await bt.fetch_history(symbol, "1d", s_ms, e_ms)
    ft, fr = await bt.fetch_funding_history(symbol, s_ms, e_ms)
    closes = {}
    for c, t in zip(c1d, t1d):
        closes[dt.datetime.fromtimestamp(t / 1000, tz=dt.timezone.utc).date()] = c["close"]
    return closes, ft, fr


def funding_for_day(ft, fr, day):
    """Sum of the 8h funding rates settling on `day`, as a percent."""
    lo = int(dt.datetime.combine(day, dt.time.min, dt.timezone.utc).timestamp() * 1000)
    hi = lo + 86400000
    i, tot = bisect.bisect_left(ft, lo), 0.0
    while i < len(ft) and ft[i] < hi:
        tot += fr[i]; i += 1
    return tot


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--symbols", required=True)
    p.add_argument("--start", default="2021-01-01")
    p.add_argument("--end", default="2026-12-04")
    p.add_argument("--label", default="")
    a = p.parse_args()
    start = dt.datetime.fromisoformat(a.start).replace(tzinfo=dt.timezone.utc)
    end = dt.datetime.fromisoformat(a.end).replace(tzinfo=dt.timezone.utc)
    s_ms = int((start - dt.timedelta(days=LOOKBACK_D + 10)).timestamp() * 1000)
    e_ms = int(end.timestamp() * 1000)
    syms = a.symbols.split(",")

    print(f"CROSS-SECTIONAL MOMENTUM {a.label}  {a.start} -> {a.end}")
    print(f"universe={len(syms)} lookback={LOOKBACK_D}d rebal=weekly(Mon) "
          f"quintile={QUINTILE:.0%} fee={TAKER_FEE_PCT}%/side funding=on\n")

    data = {}
    for s in syms:
        data[s] = await load(s, s_ms, e_ms)
        print(f"  loaded {s} ({len(data[s][0])} days)", flush=True)

    all_days = sorted(set().union(*[set(d[0]) for d in data.values()]))
    all_days = [d for d in all_days if start.date() <= d <= end.date()]
    n_side = max(1, int(round(len(syms) * QUINTILE)))

    weekly, held, gross_weekly = [], {}, []
    cur_long, cur_short = [], []
    week_net = week_gross = 0.0
    long_tot, short_tot = [], []
    week_long = week_short = 0.0
    equity, peak, maxdd = 1.0, 1.0, 0.0

    for day in all_days:
        if day.weekday() == REBAL_WEEKDAY:
            if cur_long or cur_short:
                weekly.append(week_net); gross_weekly.append(week_gross)
                long_tot.append(week_long); short_tot.append(week_short)
                equity *= (1 + week_net / 100.0)
                peak = max(peak, equity)
                maxdd = max(maxdd, (peak - equity) / peak)
            week_net = week_gross = week_long = week_short = 0.0
            # rank on trailing LOOKBACK_D return, using data up to YESTERDAY
            prev = day - dt.timedelta(days=1)
            back = day - dt.timedelta(days=LOOKBACK_D + 1)
            scored = []
            for s in syms:
                cl = data[s][0]
                if prev in cl and back in cl and cl[back] > 0:
                    scored.append((cl[prev] / cl[back] - 1.0, s))
            if len(scored) >= 2 * n_side:
                scored.sort(reverse=True)
                new_long = [s for _, s in scored[:n_side]]
                new_short = [s for _, s in scored[-n_side:]]
                turnover = len(set(new_long) ^ set(cur_long)) + len(set(new_short) ^ set(cur_short))
                legs = max(1, 2 * n_side)
                week_net -= turnover / legs * TAKER_FEE_PCT * 100.0 / 100.0
                cur_long, cur_short = new_long, new_short
            else:
                cur_long, cur_short = [], []
        if not (cur_long or cur_short):
            continue
        prev = day - dt.timedelta(days=1)
        for side, book in (("long", cur_long), ("short", cur_short)):
            sgn = 1 if side == "long" else -1
            for s in book:
                cl, ft, fr = data[s]
                if prev not in cl or day not in cl or cl[prev] <= 0:
                    continue
                ret = sgn * (cl[day] / cl[prev] - 1.0) * 100.0 / len(book)
                fund = -sgn * funding_for_day(ft, fr, day) / len(book)
                week_gross += ret
                week_net += ret + fund
                if side == "long": week_long += ret
                else: week_short += ret

    n = len(weekly)
    if n < 2:
        print("\n  insufficient data"); return
    mean = statistics.mean(weekly); sd = statistics.stdev(weekly)
    se = sd / math.sqrt(n); tstat = mean / se
    ann = ((1 + mean / 100.0) ** 52 - 1) * 100.0
    gmean = statistics.mean(gross_weekly)
    gann = ((1 + gmean / 100.0) ** 52 - 1) * 100.0
    print(f"\n  weeks                 {n}")
    print(f"  mean weekly NET       {mean:+.3f}%   sd {sd:.2f}   se {se:.3f}   t {tstat:+.2f}")
    print(f"  annualised NET        {ann:+.1f}%")
    print(f"  mean weekly GROSS     {gmean:+.3f}%   annualised GROSS {gann:+.1f}%")
    print(f"  long leg  {statistics.mean(long_tot):+.3f}%/wk   "
          f"short leg {statistics.mean(short_tot):+.3f}%/wk")
    print(f"  max drawdown          {maxdd*100:.1f}%")
    print(f"  equity multiple       {equity:.2f}x")

if __name__ == "__main__":
    asyncio.run(main())
