"""Family C (Docs/09, Docs/12): volatility-extreme mean reversion screen.

Fades a 24h move of 3x+ daily ATR: long after an extreme fall, short after an
extreme rise. Enters on MAGNITUDE regardless of structure, which is what
distinguishes it from the (dead) reversal gate in gates.py.

Every parameter is fixed by Docs/12 and is NOT to be tuned on results.
"""
import argparse, asyncio, bisect, datetime as dt, math, statistics
import backtest as bt
from carry_backtest import atr_series

TAKER_FEE_PCT = 0.05
TRIGGER_ATR   = 3.0      # 24h move, in daily ATR units
STOP_ATR      = 2.0
RETRACE       = 0.50     # target: half the triggering move given back
MAX_HOLD_H    = 72


async def run_symbol(symbol, start, end):
    s_ms = int((start - dt.timedelta(days=40)).timestamp() * 1000)
    e_ms = int(end.timestamp() * 1000)
    c1h, t1h = await bt.fetch_history(symbol, "1h", s_ms, e_ms)
    c1d, t1d = await bt.fetch_history(symbol, "1d", s_ms, e_ms)
    if len(c1h) < 48 or len(c1d) < 20:
        return []
    atrs = atr_series(c1d)
    begin_ms = int(start.timestamp() * 1000)

    trades, busy_until = [], -1
    for i in range(24, len(c1h) - 2):
        if t1h[i] < begin_ms or i <= busy_until:
            continue
        di = bisect.bisect_right(t1d, t1h[i]) - 2     # last COMPLETED daily ATR
        if di < 0 or atrs[di] is None or atrs[di] <= 0:
            continue
        atr = atrs[di]
        move = c1h[i]["close"] - c1h[i - 24]["close"]
        if abs(move) < TRIGGER_ATR * atr:
            continue

        entry = c1h[i]["close"]
        if entry <= 0:
            continue
        direction = 1 if move < 0 else -1             # fade it
        stop_dist = STOP_ATR * atr
        stop = entry - direction * stop_dist
        target = entry + direction * RETRACE * abs(move)

        exit_price, reason = None, None
        for m in range(i + 1, len(c1h)):
            bar = c1h[m]
            hit_stop = (bar["low"] <= stop) if direction == 1 else (bar["high"] >= stop)
            hit_tgt = (bar["high"] >= target) if direction == 1 else (bar["low"] <= target)
            if hit_stop:                               # Docs/12: stop assumed first
                exit_price, reason = stop, "stop"; break
            if hit_tgt:
                exit_price, reason = target, "target"; break
            if t1h[m] - t1h[i] >= MAX_HOLD_H * 3600 * 1000:
                exit_price, reason = bar["close"], "max_hold"; break
        if exit_price is None:
            continue

        price_pct = direction * (exit_price - entry) / entry * 100.0
        risk_pct = stop_dist / entry * 100.0
        trades.append({
            "symbol": symbol, "dir": "long" if direction == 1 else "short",
            "r": (price_pct - 2 * TAKER_FEE_PCT) / risk_pct, "reason": reason,
        })
        busy_until = m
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

    print(f"VOLATILITY-EXTREME MEAN REVERSION {a.label}  {a.start} -> {a.end}")
    print(f"trigger={TRIGGER_ATR}xATR/24h stop={STOP_ATR}xATR target={RETRACE:.0%} "
          f"retrace maxhold={MAX_HOLD_H}h fee={TAKER_FEE_PCT}%/side\n")
    allt = []
    for sym in a.symbols.split(","):
        ts = await run_symbol(sym, start, end)
        allt += ts
        n, tot = len(ts), sum(t["r"] for t in ts)
        print(f"  {sym:10} n={n:4}  totR={tot:+8.1f}  R/trade={tot/n if n else 0:+.3f}", flush=True)

    n, tot = len(allt), sum(t["r"] for t in allt)
    print(f"\n  {'COMBINED':10} n={n:4}  totR={tot:+8.1f}  R/trade={tot/n if n else 0:+.3f}")
    if n > 1:
        sd = statistics.stdev([t["r"] for t in allt]); se = sd / math.sqrt(n)
        print(f"  sd={sd:.3f}  se={se:.3f}  t={(tot/n)/se:+.2f}")
        for d in ("long", "short"):
            s = [t for t in allt if t["dir"] == d]
            if s:
                print(f"  {d:6} n={len(s):4} totR={sum(x['r'] for x in s):+8.1f} "
                      f"R/trade={sum(x['r'] for x in s)/len(s):+.3f}")
        for rsn in ("stop", "target", "max_hold"):
            s = [t for t in allt if t["reason"] == rsn]
            if s:
                print(f"  exit {rsn:10} n={len(s):4} ({len(s)/n:4.0%}) "
                      f"R/trade={sum(x['r'] for x in s)/len(s):+.3f}")

if __name__ == "__main__":
    asyncio.run(main())
