"""Family A (Docs/09, Docs/10): funding-carry screen.

Hold the side that RECEIVES funding while funding is persistently extreme.
This predicts nothing about price -- it collects a structural payment and
accepts directional risk for it, which is why it is tested separately from
the gate strategies in backtest.py.

Every parameter below is fixed by Docs/10 and is NOT to be tuned on results.
"""
import argparse, asyncio, bisect, datetime as dt
import backtest as bt

TAKER_FEE_PCT = 0.05      # per side, matches risk.DEFAULT_TAKER_FEE_PCT
EXTREME       = 0.03      # % per 8h -- 3x Binance's 0.01% baseline
BASELINE      = 0.01      # % per 8h -- exit when the payment has gone
PERSIST       = 3         # consecutive 8h periods = 24h
ATR_LEN       = 14
ATR_MULT      = 2.0
MAX_HOLD_H    = 14 * 24


def atr_series(candles, n=ATR_LEN):
    """Wilder-style simple-average ATR; index i uses candles[:i+1] only."""
    out, trs = [None] * len(candles), []
    for i, c in enumerate(candles):
        if i == 0:
            trs.append(c["high"] - c["low"])
        else:
            pc = candles[i - 1]["close"]
            trs.append(max(c["high"] - c["low"], abs(c["high"] - pc), abs(c["low"] - pc)))
        if i >= n - 1:
            out[i] = sum(trs[i - n + 1:i + 1]) / n
    return out


async def run_symbol(symbol, start, end):
    s_ms = int(start.timestamp() * 1000)
    e_ms = int(end.timestamp() * 1000)
    c1h, t1h = await bt.fetch_history(symbol, "1h", s_ms, e_ms)
    c1d, t1d = await bt.fetch_history(symbol, "1d", s_ms, e_ms)
    f_times, f_rates = await bt.fetch_funding_history(symbol, s_ms, e_ms)
    if not c1h or not f_times:
        return []
    atrs = atr_series(c1d)

    trades, busy_until_ms = [], -1
    run_len, run_sign = 0, 0

    for k, (ft, fr) in enumerate(zip(f_times, f_rates)):
        sign = 1 if fr > 0 else (-1 if fr < 0 else 0)
        if abs(fr) >= EXTREME and sign != 0:
            run_len = run_len + 1 if sign == run_sign else 1
            run_sign = sign
        else:
            run_len, run_sign = 0, 0

        if run_len < PERSIST or ft <= busy_until_ms:
            continue

        j = bisect.bisect_left(t1h, ft)                 # first 1H bar at/after settlement
        if j >= len(c1h) - 2:
            continue
        entry = c1h[j]["close"]
        # Most recent COMPLETED daily ATR at entry -- index-1 so the forming day is unused.
        di = bisect.bisect_right(t1d, t1h[j]) - 2
        if di < 0 or atrs[di] is None or atrs[di] <= 0 or entry <= 0:
            continue
        direction = -1 if fr > 0 else 1                 # receive the funding
        stop_dist = ATR_MULT * atrs[di]
        stop = entry - direction * stop_dist

        funding_pct, exit_price, reason = 0.0, None, None
        for m in range(j + 1, len(c1h)):
            bar = c1h[m]
            if direction == 1 and bar["low"] <= stop:
                exit_price, reason = stop, "stop"; break
            if direction == -1 and bar["high"] >= stop:
                exit_price, reason = stop, "stop"; break
            # credit every settlement that falls inside this bar
            lo = bisect.bisect_right(f_times, t1h[m - 1])
            hi = bisect.bisect_right(f_times, t1h[m])
            normalised = False
            for q in range(lo, hi):
                funding_pct += -direction * f_rates[q]
                if abs(f_rates[q]) < BASELINE:
                    normalised = True
            if normalised:
                exit_price, reason = bar["close"], "funding_normalised"; break
            if t1h[m] - t1h[j] >= MAX_HOLD_H * 3600 * 1000:
                exit_price, reason = bar["close"], "max_hold"; break
        if exit_price is None:
            continue                                     # still open at window end

        price_pct = direction * (exit_price - entry) / entry * 100.0
        risk_pct = stop_dist / entry * 100.0
        net_pct = price_pct + funding_pct - 2 * TAKER_FEE_PCT
        trades.append({
            "symbol": symbol, "dir": "long" if direction == 1 else "short",
            "r": net_pct / risk_pct, "price_r": price_pct / risk_pct,
            "funding_r": funding_pct / risk_pct, "reason": reason,
            "entry_ms": t1h[j],
        })
        busy_until_ms = t1h[m]
    return trades


async def main():
    p = argparse.ArgumentParser()
    p.add_argument("--symbols", required=True)
    p.add_argument("--start", default="2021-01-01")
    p.add_argument("--end", default="2026-12-04")
    p.add_argument("--label", default="")
    a = p.parse_args()
    start = dt.datetime.fromisoformat(a.start).replace(tzinfo=dt.timezone.utc)
    end = dt.datetime.fromisoformat(a.end).replace(tzinfo=dt.timezone.utc)

    print(f"FUNDING CARRY {a.label}  {a.start} -> {a.end}")
    print(f"extreme>={EXTREME}% persist={PERSIST} stop={ATR_MULT}xATR{ATR_LEN} "
          f"exit<{BASELINE}% maxhold={MAX_HOLD_H//24}d fee={TAKER_FEE_PCT}%/side\n")
    allt = []
    for sym in a.symbols.split(","):
        ts = await run_symbol(sym, start, end)
        allt += ts
        n = len(ts)
        tot = sum(t["r"] for t in ts)
        print(f"  {sym:10} n={n:4}  totR={tot:+8.1f}  R/trade={tot/n if n else 0:+.3f}")
    import statistics, math
    n = len(allt)
    tot = sum(t["r"] for t in allt)
    print(f"\n  {'COMBINED':10} n={n:4}  totR={tot:+8.1f}  R/trade={tot/n if n else 0:+.3f}")
    if n > 1:
        sd = statistics.stdev([t["r"] for t in allt])
        se = sd / math.sqrt(n)
        print(f"  sd={sd:.3f}  se={se:.3f}  t={(tot/n)/se:+.2f}")
        for d in ("long", "short"):
            s = [t for t in allt if t["dir"] == d]
            if s:
                print(f"  {d:6} n={len(s):4} totR={sum(x['r'] for x in s):+8.1f} "
                      f"R/trade={sum(x['r'] for x in s)/len(s):+.3f}")
        for rsn in ("stop", "funding_normalised", "max_hold"):
            s = [t for t in allt if t["reason"] == rsn]
            if s:
                print(f"  exit {rsn:20} n={len(s):4} R/trade={sum(x['r'] for x in s)/len(s):+.3f}")
        fr = sum(t["funding_r"] for t in allt) / n
        pr = sum(t["price_r"] for t in allt) / n
        print(f"  decomposition: funding {fr:+.3f}R/trade, price {pr:+.3f}R/trade")
        by = {}
        for t in allt:
            by[t["symbol"]] = by.get(t["symbol"], 0) + 1
        top = max(by.values()) / n * 100
        print(f"  largest symbol share of trades: {top:.0f}%")

if __name__ == "__main__":
    asyncio.run(main())
