"""backtest.py — replay standalone_monitor's setup gates over history.

Answers the question the live monitor cannot: does SETUP READY ever fire, how
often, and would those setups have made money? A signal generator that has
never produced a signal is not a strategy, it is a hypothesis — and this
morning's zone-width bug proved the failure mode is silent.

Method: walk forward one 1H candle at a time. At each step, rebuild exactly
the structure the monitor would have seen using only candles up to that
moment, run the same evaluate_setup(), and when it fires, simulate the trade
forward to either the 1:2 target or the stop.

Honest limits:
  - News blackout is not replayed (the calendar feed is this-week only), so
    live will fire slightly LESS often than this reports.
  - Fills are assumed at the 1H close, with no slippage.
  - If a candle spans both stop and target, the stop is assumed first.
  - One position at a time per symbol, which is how the plan trades.

Usage:
    python backtest.py                 # 6 months, both symbols
    python backtest.py --months 12
    python backtest.py --symbol BTCUSDT
    python backtest.py --mode continuation --exit trailing
"""
import argparse
import asyncio
import bisect
from datetime import datetime, timedelta, timezone

import server
import structure
import standalone_monitor as mon

MS_PER_HOUR = 3_600_000
BINANCE_MAX = 1500


CRON_OFFSET = timedelta(minutes=7)   # run-monitor.sh is scheduled at :07


async def _get_retry(path, params, attempts=4):
    """server._get raises RuntimeError on any network error; one blip must not
    kill a 25-month replay (it killed five at once on 2026-09-15). 2/4/8s."""
    for n in range(attempts):
        try:
            return await server._get(server.BINANCE_BASE_URL, path, params, cache_ttl=0)
        except RuntimeError:
            if n == attempts - 1:
                raise
            await asyncio.sleep(2 ** (n + 1))


def atr_pct(candles, price, period=14):
    """Average true range over `period` completed candles, as a percentage of
    `price`. Docs/20 uses it as the yardstick a stop has to clear: a stop
    nearer than one average candle range sits inside the noise of the very
    timeframe the setup was read on.

    A plain mean of true ranges, not Wilder's smoothing - the question is how
    big a recent candle is, and a 14-bar mean answers it without carrying
    months of decayed history into the number.

    Only completed candles may be passed in. The caller slices off the forming
    candle, because its high and low are still growing at the decision bar.
    """
    if len(candles) < period + 1 or not price:
        return None
    trs = []
    for prev, cur in zip(candles[-period - 1:-1], candles[-period:], strict=True):
        trs.append(max(cur["high"] - cur["low"],
                       abs(cur["high"] - prev["close"]),
                       abs(cur["low"] - prev["close"])))
    return (sum(trs) / len(trs)) / price * 100


def forming_candle(c1h, t1h, open_ms, i):
    """The higher-timeframe candle that opened at open_ms, built only from the
    1H bars that have printed by bar i — the still-forming candle exactly as
    Binance serves it to the live monitor mid-candle. None if it has not
    opened yet at bar i."""
    j = bisect.bisect_left(t1h, open_ms)
    if j > i:
        return None
    bars = c1h[j:i + 1]
    return {"open_time": server._iso_ms(open_ms), "open": bars[0]["open"],
            "high": max(b["high"] for b in bars), "low": min(b["low"] for b in bars),
            "close": bars[-1]["close"], "volume": sum(b["volume"] for b in bars)}


async def fetch_history(symbol: str, interval: str, start_ms: int, end_ms: int):
    """Paginated kline fetch. server._fetch_klines caps at 500 with no date
    range, which is fine live and useless for a backtest."""
    out, cursor = [], start_ms
    while cursor < end_ms:
        raw = await _get_retry(
            "/fapi/v1/klines",
            {"symbol": symbol, "interval": interval, "startTime": cursor,
             "endTime": end_ms, "limit": BINANCE_MAX})
        if not raw:
            break
        out.extend(raw)
        cursor = raw[-1][0] + 1
        if len(raw) < BINANCE_MAX:
            break
    # open_time must be the same ISO string server._fetch_klines produces —
    # structure events inherit it, and evaluate_setup parses those with
    # fromisoformat. Feeding raw milliseconds makes every freshness check
    # throw and silently forces the trigger gate false.
    candles = [
        {"open_time": server._iso_ms(c[0]), "open": float(c[1]),
         "high": float(c[2]), "low": float(c[3]), "close": float(c[4]),
         "volume": float(c[5])}
        for c in out
    ]
    times_ms = [c[0] for c in out]
    return candles, times_ms


async def fetch_funding_history(symbol: str, start_ms: int, end_ms: int):
    """Funding settles every 8h; Binance keeps the full history (unlike open
    interest and taker flow, which stop at ~30 days). Returns parallel lists
    (times_ms, rate_pct) sorted by time, rate as a percent per 8h."""
    times, rates, cursor = [], [], start_ms
    while cursor < end_ms:
        raw = await _get_retry(
            "/fapi/v1/fundingRate",
            {"symbol": symbol, "startTime": cursor, "endTime": end_ms, "limit": 1000})
        if not raw:
            break
        for row in raw:
            times.append(int(row["fundingTime"]))
            rates.append(float(row["fundingRate"]) * 100.0)
        cursor = int(raw[-1]["fundingTime"]) + 1
        if len(raw) < 1000:
            break
    return times, rates


def funding_at(times, rates, t_ms):
    """Most recent settled funding rate at or before t_ms, or None."""
    i = bisect.bisect_right(times, t_ms) - 1
    return rates[i] if i >= 0 else None


def signed_funding(trade):
    """Funding from the trade's point of view: positive means the crowd is
    already on the same side (longs paying when we are long, shorts paying
    when we are short) — i.e. we are joining a crowded position."""
    f = trade.get("funding")
    if f is None:
        return None
    return f if trade["direction"] == "long" else -f


def funding_bucket(trade):
    v = signed_funding(trade)
    if v is None:
        return "unknown"
    if v < -0.005:
        return "crowd-against"
    if v <= 0.0105:
        return "neutral"        # the 0.01% default lives here
    if v <= 0.03:
        return "crowded"
    return "very-crowded"


def rsi_side(trade):
    """Was the RSI divergence at the entry pivot on the trade's own side?
    A bearish divergence under a long is *against* it, so the raw bullish /
    bearish label only means something once paired with direction."""
    d = trade.get("rsi_div")
    if d in (None, "none"):
        return "none"
    wanted = "bullish" if trade["direction"] == "long" else "bearish"
    return "same-side" if d == wanted else "opposite"


def simulate(candles_1h, start_idx, direction, entry, stop, max_hours=240,
             be_at=None, time_stop=None, target_r=2.0):
    """Walk forward from the bar after entry to the first of stop or target_r.

    Returns (outcome, r_multiple, hours_held). Unresolved trades are reported
    separately rather than silently counted as wins — an open trade is not a
    profitable one.

    Optional exits, both off by default (Docs/06 tests them):
      be_at      move the stop to entry once a bar reaches +be_at R; it takes
                 effect from the NEXT bar, and a stop-out there scores 0R.
      time_stop  (hours, min_r): at the close of bar `hours`, exit at that
                 close if the trade has not yet reached +min_r R.
    """
    risk = abs(entry - stop)
    long = direction == "long"
    target = entry + target_r * risk if long else entry - target_r * risk
    cur_stop, best = stop, 0.0
    for offset in range(1, max_hours + 1):
        i = start_idx + offset
        if i >= len(candles_1h):
            break
        c = candles_1h[i]
        if long:
            hit_stop, hit_target = c["low"] <= cur_stop, c["high"] >= target
        else:
            hit_stop, hit_target = c["high"] >= cur_stop, c["low"] <= target
        # Pessimistic when a single candle covers both.
        if hit_stop:
            r_stop = ((cur_stop - entry) if long else (entry - cur_stop)) / risk
            return ("loss" if r_stop < 0 else "scratch"), r_stop, offset
        if hit_target:
            return "win", target_r, offset
        best = max(best, ((c["high"] - entry) if long else (entry - c["low"])) / risk)
        if be_at is not None and best >= be_at:
            cur_stop = entry
        if time_stop is not None and offset == time_stop[0] and best < time_stop[1]:
            r_close = ((c["close"] - entry) if long else (entry - c["close"])) / risk
            return ("win" if r_close > 0 else "loss"), r_close, offset
    return "open", 0.0, max_hours


def simulate_trailing(candles, start_idx, direction, entry, stop,
                       swing_strength=2, max_candles=120, first_candle=None,
                       be_at=1.0):
    """Timeframe-agnostic alternative to simulate()'s fixed 1:2 exit. Added
    2026-08-29 for continuation trades, extended the same day to reversal
    trades too — same policy, just fed a different candle list (4H +
    max_candles=120 for continuation; 1H + max_candles=240 for reversal,
    matching simulate()'s own 240-hour resolution window). A fixed 1:2 works
    against the whole point of a trade meant to run: the 2026-08-12 ETH long
    closed at 2R when 6R+ was briefly available, purely because only one
    fixed TP existed.

    Policy (matches the plan's documented management rules in
    manage_position(), just executed mechanically instead of alerted):
      - stop to breakeven once price reaches 1R
      - half the position locked at 1:2 (0.5R contribution, fixed)
      - the remaining half trails behind the most recent CONFIRMED swing in
        the trade's favor (new higher low for a long, lower high for a
        short) — never moved backward — until it is stopped out or
        max_candles runs out

    Swing detection only ever looks at candles up to the current step (no
    look-ahead). Returns (outcome, r_multiple, candles_held) — r_multiple is
    already the blended total (locked half + trailed half, or the full
    position if it never reached 1:2). `candles_held` is in units of
    whatever `candles` the caller passed (4H for continuation, 1H for
    reversal) — convert to real hours at the call site if needed.

    `first_candle`, if given, is the post-entry remainder of the candle the
    trade was opened inside (built from 1H bars after the entry bar). It is
    checked for stop / 1:2 / 1R before the walk starts at start_idx + 1, and
    never used for trailing. Without it the walk either skipped those hours
    or credited the entry candle's pre-entry range — both wrong.
    """
    risk = abs(entry - stop)
    if risk <= 0:
        return "open", 0.0, 0
    long = direction == "long"
    target_2r = entry + 2 * risk if long else entry - 2 * risk
    state = {"stop": stop, "breakeven": False, "partial": False, "partial_r": 0.0}

    def r_at(price):
        return (price - entry) / risk if long else (entry - price) / risk

    def check(c):
        """Stop / 1:2 / 1R for one candle, pessimistic when a single candle
        covers both (same convention as simulate()). Returns (outcome,
        total_r) when the trade ends on this candle, else None."""
        hit_stop = c["low"] <= state["stop"] if long else c["high"] >= state["stop"]
        hit_2r = c["high"] >= target_2r if long else c["low"] <= target_2r
        if hit_stop:
            total = state["partial_r"] + (0.5 if state["partial"] else 1.0) * r_at(state["stop"])
            return ("win" if total > 0 else "loss"), total
        if hit_2r and not state["partial"]:
            state.update(partial=True, partial_r=0.5 * 2.0, stop=entry, breakeven=True)
        elif not state["breakeven"] and be_at is not None:
            # be_at=1.0 is the live rule; Docs/06 tests 1.5 and None (no
            # early breakeven - the stop still goes to entry at the 1:2 half).
            hit_be = (c["high"] >= entry + be_at * risk if long
                      else c["low"] <= entry - be_at * risk)
            if hit_be:
                state.update(stop=entry, breakeven=True)
        return None

    if first_candle is not None:
        ended = check(first_candle)
        if ended:
            return ended[0], ended[1], 0

    last_idx = min(start_idx + max_candles, len(candles) - 1)
    for offset in range(1, max_candles + 1):
        i = start_idx + offset
        if i >= len(candles):
            break
        ended = check(candles[i])
        if ended:
            return ended[0], ended[1], offset

        # Trail behind the latest swing confirmed using only history up to
        # here — find_swings needs `swing_strength` candles either side, so
        # anything from the last few candles genuinely isn't confirmable yet.
        seen = candles[max(0, i - 199):i + 1]
        swings = structure.find_swings(seen, swing_strength, swing_strength)
        pivots = [s["price"] for s in swings if s["type"] == ("low" if long else "high")]
        if pivots:
            candidate = pivots[-1]
            if (long and candidate > state["stop"]) or (not long and candidate < state["stop"]):
                state["stop"] = candidate

    # Ran out of data or hit max_candles — still open, valued at the last close.
    last_close = candles[last_idx]["close"]
    total = state["partial_r"] + (0.5 if state["partial"] else 1.0) * r_at(last_close)
    return "open", total, min(max_candles, last_idx - start_idx)


async def backtest(symbol: str, months: int, start_date=None, end_date=None,
                    mode: str = "reversal", exit_style: str = "fixed",
                   funding_filter: float = 0.0, rsi_filter: str = "off",
                   fee_cap: float = None, stop_mode: str = "candle",
                   require_kill_zone: bool = True, choch_flip_hours: float = 0.0,
                   be_at="default", time_stop="default", target_r: float = 2.0):
    """start_date/end_date make an out-of-sample run possible: the tuning was
    done on the most recent 18 months, so testing on an earlier window is the
    only way to tell a real edge from a fitted one.

    mode="reversal" replays evaluate_setup (pullback into a demand/supply
    zone, tight stop). mode="continuation" replays
    evaluate_trend_continuation_setup (enter on a fresh trend-aligned 4H BOS,
    wider stop at the breakout candle's own low/high, sized to Binance's
    minimum rather than a fixed 2%) — added 2026-08-29 to test whether it
    would have caught the 2026-08-19->08-28 rally that evaluate_setup missed.

    exit_style="fixed" (default) walks to the stop or a hard 1:2, same as
    always. exit_style="trailing" uses simulate_trailing() instead: breakeven
    at 1R, half off at 1:2, the rest trailed behind new swings — applies to
    both modes now (added for reversal 2026-08-29 after it clearly beat fixed
    for continuation).

    Since 2026-09-15 the 4H and 1D candle under evaluation is rebuilt every
    hour from the 1H bars printed so far, because that is what the live
    monitor sees: Binance serves the still-forming candle with its values so
    far. Replaying the completed candle leaked its final close and low into
    the hours before they existed — every continuation number reported
    before this date carries that optimism, most of all for tight stops.
    """
    if start_date and end_date:
        start = datetime.fromisoformat(start_date).replace(tzinfo=timezone.utc)
        end = datetime.fromisoformat(end_date).replace(tzinfo=timezone.utc)
    else:
        end = datetime.now(timezone.utc)
        start = end - timedelta(days=30 * months)
    # Warm-up so the very first evaluation has as much history behind it as
    # the live monitor would.
    fetch_start = start - timedelta(days=60)
    s_ms, e_ms = int(fetch_start.timestamp() * 1000), int(end.timestamp() * 1000)

    c1h, t1h = await fetch_history(symbol, "1h", s_ms, e_ms)
    c4h, t4h = await fetch_history(symbol, "4h", s_ms, e_ms)
    c1d, t1d = await fetch_history(symbol, "1d", s_ms, e_ms)
    f_times, f_rates = await fetch_funding_history(symbol, s_ms, e_ms)
    funding_filtered = rsi_filtered = 0
    # Pre-registered pairing: divergence on the timeframe the entry keys off —
    # 4H for continuation (the pivot the BOS breaks from), 1H for reversal
    # (the pullback low/high itself). --rsi-filter overrides for diagnosis.
    rsi_tf = rsi_filter if rsi_filter != "off" else ("4h" if mode == "continuation" else "1h")
    print(f"{symbol}: {len(c1h)} 1H, {len(c4h)} 4H, {len(c1d)} 1D candles")

    begin_ms = int(start.timestamp() * 1000)

    trades, gate_hits = [], {}
    busy_until = -1
    # Docs/08: consecutive hours the DAILY trend has held one direction,
    # counted only over hours actually evaluated. Resets to 0 at each window
    # start, so the earliest trades understate persistence -- an edge effect.
    _prev_trend_1d, _trend_run_h = None, 0

    for i, bar in enumerate(c1h):
        if t1h[i] < begin_ms or i < 200:
            continue
        if i <= busy_until:
            continue

        # The VM's cron fires at :07, not on the bar open. Every time gate
        # (kill zone, TRIGGER_MAX_AGE, continuation freshness) is measured
        # against this clock, so replaying at the bar open made the backtest
        # slightly more permissive than the live monitor can ever be —
        # measured at 21 of 1978 continuation events (1.1%). Match live.
        now = datetime.fromtimestamp(t1h[i] / 1000, tz=timezone.utc) + CRON_OFFSET

        i4 = bisect.bisect_right(t4h, t1h[i]) - 1
        i1 = bisect.bisect_right(t1d, t1h[i]) - 1
        if i4 < 20 or i1 < 20:
            continue
        # The last 4H / 1D candle is still forming at this hour. Build it from
        # the 1H bars seen so far instead of using the completed candle, so
        # structure, freshness and the breakout-candle stop all see exactly
        # what check_symbol() would have seen live. event["index"] indexes
        # into c4h_slice, whose last element is that forming candle.
        c4h_slice = c4h[max(0, i4 - 199):i4] + [forming_candle(c1h, t1h, t4h[i4], i)]
        st4h = structure.analyze(c4h_slice, swing_strength=3)
        c1d_slice = c1d[max(0, i1 - 179):i1] + [forming_candle(c1h, t1h, t1d[i1], i)]
        st1d = structure.analyze(c1d_slice, swing_strength=2)

        price = bar["close"]

        _trend_now = st1d.get("trend")
        if _trend_now is not None and _trend_now == _prev_trend_1d:
            _trend_run_h += 1
        else:
            _trend_run_h = 0
        _prev_trend_1d = _trend_now

        if mode == "continuation":
            setup = mon.evaluate_trend_continuation_setup(
                st1d.get("trend"), mon.latest_event(st4h), c4h_slice, price, now,
                max_fee_pct=fee_cap, stop_mode=stop_mode,
                choch_flip_hours=choch_flip_hours,
                event_1d=mon.latest_event(st1d))
        else:
            st1h = structure.analyze(c1h[max(0, i - 199):i + 1], swing_strength=2)
            r = {
                "price": price,
                "trend_1d": st1d.get("trend"),
                "trend_4h": st4h.get("trend"),
                "demand": mon.pick_demand_zone(st4h, price),
                "supply": mon.pick_supply_zone(st4h, price),
                "event_1h": mon.latest_event(st1h),
                "bar_low": bar["low"],
                "bar_high": bar["high"],
            }
            setup = mon.evaluate_setup(r, now, require_kill_zone=require_kill_zone)

        for g, ok in setup["gates"].items():
            gate_hits[g] = gate_hits.get(g, 0) + (1 if ok else 0)

        if setup["ready"]:
            # Docs/20: the volatility yardstick, read on completed 4H candles
            # only - c4h_slice's last element is the still-forming one.
            atr4h = atr_pct(c4h_slice[:-1], setup["entry"])
            funding_at_entry = funding_at(f_times, f_rates, t1h[i])
            if funding_filter and funding_at_entry is not None:
                crowd = funding_at_entry if setup["direction"] == "long" else -funding_at_entry
                if crowd >= funding_filter:
                    # Pre-registered rule: do not join a crowded side.
                    funding_filtered += 1
                    continue
            # Regular RSI divergence at the latest confirmed pivot, computed on
            # history up to this bar only. Recorded on every trade for the
            # breakdown; enforced only when --rsi-filter is on.
            rsi_candles = c4h_slice if rsi_tf == "4h" else c1h[max(0, i - 199):i + 1]
            div = structure.rsi_divergence(rsi_candles)
            rsi_div = div["type"] if div else "none"
            if rsi_filter != "off":
                wanted = "bullish" if setup["direction"] == "long" else "bearish"
                if rsi_div != wanted:
                    # Pre-registered rule: only take a setup the pivot's
                    # momentum already disagrees with price on.
                    rsi_filtered += 1
                    continue
            if mode == "continuation" and exit_style == "trailing":
                # Entry is at 1H bar i, inside 4H candle i4. Only the bars
                # after i in that candle can stop or pay the trade, so they go
                # in as one partial candle; the walk then continues on
                # completed 4H candles from i4 + 1.
                span_end = t4h[i4] + 4 * 3600 * 1000
                k = i + 1
                while k < len(c1h) and t1h[k] < span_end:
                    k += 1
                rem = c1h[i + 1:k]
                first = None
                if rem:
                    first = {"open_time": rem[0]["open_time"], "open": rem[0]["open"],
                             "high": max(b["high"] for b in rem),
                             "low": min(b["low"] for b in rem),
                             "close": rem[-1]["close"],
                             "volume": sum(b["volume"] for b in rem)}
                outcome, rr, candles_held = simulate_trailing(
                    c4h, i4, setup["direction"], setup["entry"], setup["stop"],
                    swing_strength=2, max_candles=120, first_candle=first,
                    be_at=1.0 if be_at == "default" else be_at)
                hours = len(rem) + candles_held * 4
            elif mode == "reversal" and exit_style == "trailing":
                # Reversal already operates directly on c1h at index i — no
                # slice remapping needed, and 1 candle already equals 1 hour.
                outcome, rr, hours = simulate_trailing(
                    c1h, i, setup["direction"], setup["entry"], setup["stop"],
                    swing_strength=2, max_candles=240)
            else:
                outcome, rr, hours = simulate(
                    c1h, i, setup["direction"], setup["entry"], setup["stop"],
                    be_at=None if be_at == "default" else be_at,
                    # Live rule since 2026-11-27 (Docs/06, T3): 8h time stop at +0.5R.
                    time_stop=(8, 0.5) if time_stop == "default" else time_stop,
                    target_r=target_r)
            # Charge the round trip. Reporting gross R flatters every result;
            # on a $200 account with a 2% risk the fee is a real slice of it.
            fee_r = (setup.get("fee_pct") or 0.0) / 100.0
            net_r = rr - fee_r if outcome != "open" else 0.0
            risk_pct_used = setup.get("risk_pct_used", mon.RISK_PCT)
            trades.append({
                "time": now.strftime("%Y-%m-%d %H:%M"),
                "direction": setup["direction"], "entry": setup["entry"],
                "stop": setup["stop"], "outcome": outcome,
                "r": net_r,
                "gross_r": rr, "fee_r": fee_r, "hours": hours,
                "session": mon.active_kill_zone(now),
                "zone_kind": (setup.get("zone") or {}).get("kind") if mode != "continuation" else "continuation",
                # Where in the 4H range the entry happened. Low = deep
                # discount for a long; high = deep premium for a short.
                "range_pct": (st4h.get("premium_discount") or {}).get("position_pct"),
                "weekday": now.strftime("%a"),
                "funding": funding_at_entry,
                "rsi_div": rsi_div,
                "entry_kind": setup.get("entry_kind", "bos"),
                "stop_source": setup.get("stop_source", "candle"),
                "trend_run_days": round(_trend_run_h / 24, 2),
                "stop_dist_pct": abs(setup["entry"] - setup["stop"]) / setup["entry"] * 100,
                # Docs/20: 4H ATR(14) as % of entry, and the stop's headroom
                # over it. None when there is not yet 15 completed 4H candles.
                "atr_pct": atr4h,
                "risk_pct_used": risk_pct_used,
                # Actual $ at Chamara's $200 capital and the risk % this
                # specific trade used — for continuation trades that can be
                # above the default 2% (see evaluate_trend_continuation_setup).
                "usd": net_r * mon.CAPITAL * risk_pct_used / 100,
            })
            busy_until = i + hours

    gate_hits["_funding_filtered"] = funding_filtered
    gate_hits["_rsi_filtered"] = rsi_filtered
    return trades, gate_hits, sum(1 for t in t1h if t >= begin_ms)


def breakdown(trades, key, label):
    """Slice resolved trades by one attribute. Pure diagnosis of data we
    already have — no new parameters, so no new chance to overfit."""
    done = [t for t in trades if t["outcome"] in ("win", "loss")]
    if not done:
        return
    buckets = {}
    for t in done:
        buckets.setdefault(t.get(key), []).append(t)
    print(f"\n  by {label}:")
    for name, group in sorted(buckets.items(), key=lambda kv: str(kv[0])):
        w = sum(1 for t in group if t["outcome"] == "win")
        total = sum(t["r"] for t in group)
        print(f"    {str(name):12s} n={len(group):3d}  win {100*w/len(group):5.1f}%  "
              f"{total:+6.1f}R  exp {total/len(group):+.2f}R")


def depth_bucket(t):
    """Coarse buckets for how far into the range the entry sat."""
    v = t.get("range_pct")
    if v is None:
        return "unknown"
    if v < 25:
        return "deep-disc"
    if v < 50:
        return "discount"
    if v < 75:
        return "premium"
    return "deep-prem"


def stop_bucket(t):
    """How far the stop sat from entry. Fee % of risk is size-independent and
    scales as 1/distance, so the 10% cap binds at roughly the 1% line."""
    v = t.get("stop_dist_pct")
    if v is None:
        return "unknown"
    if v < 1.0:
        return "<1%"
    if v < 2.0:
        return "1-2%"
    if v < 4.0:
        return "2-4%"
    return ">4%"


def report(symbol, trades, gate_hits, bars):
    print(f"\n{'=' * 58}\n{symbol} — {bars} hourly evaluations\n{'=' * 58}")
    filtered = gate_hits.pop("_funding_filtered", 0)
    if filtered:
        print(f"Funding filter removed {filtered} setups before entry.")
    rsi_removed = gate_hits.pop("_rsi_filtered", 0)
    if rsi_removed:
        # Counted per hourly evaluation: with no trade opened there is no busy
        # window, so one still-fresh setup is rejected again every hour. This
        # is NOT a count of distinct setups — compare "Setups fired" instead.
        print(f"RSI-divergence filter rejected {rsi_removed} ready hourly evaluations.")
    print("Gate pass rate (share of hours each gate was satisfied):")
    for g, n in sorted(gate_hits.items(), key=lambda kv: -kv[1]):
        print(f"  {g:12s} {n:6d}  {100 * n / max(bars, 1):5.1f}%")

    if not trades:
        print("\nNO SETUPS FIRED. The gates never aligned.")
        return

    wins = [t for t in trades if t["outcome"] == "win"]
    losses = [t for t in trades if t["outcome"] == "loss"]
    opens = [t for t in trades if t["outcome"] == "open"]
    resolved = len(wins) + len(losses)
    total_r = sum(t["r"] for t in trades)

    print(f"\nSetups fired: {len(trades)}  "
          f"(~1 every {bars / len(trades):.0f} hours)")
    print(f"  wins {len(wins)} | losses {len(losses)} | unresolved {len(opens)}")
    if resolved:
        total_usd = sum(t.get("usd", t["r"] * 4) for t in trades if t["outcome"] != "open")
        avg_risk_pct = sum(t.get("risk_pct_used", 2.0) for t in trades) / len(trades)
        print(f"  win rate {100 * len(wins) / resolved:.1f}%")
        print(f"  total {total_r:+.1f}R, expectancy {total_r / resolved:+.2f}R/trade")
        print(f"  on $200, avg {avg_risk_pct:.2f}% risk/trade: {total_usd:+.2f} USD "
              f"(uses each trade's actual risk %, not a flat 2%)")
    for t in trades:
        t["depth"] = depth_bucket(t)
        t["funding_bucket"] = funding_bucket(t)
        t["rsi_side"] = rsi_side(t)
        t["stop_bucket"] = stop_bucket(t)
    breakdown(trades, "direction", "direction")
    breakdown(trades, "session", "session")
    breakdown(trades, "zone_kind", "zone type")
    breakdown(trades, "depth", "entry depth in 4H range")
    breakdown(trades, "funding_bucket", "funding at entry (crowd on my side?)")
    breakdown(trades, "rsi_side", "RSI divergence at the entry pivot (on my side?)")
    breakdown(trades, "stop_bucket", "stop distance from entry")
    breakdown(trades, "stop_source", "stop placed at (candle vs structure)")
    breakdown(trades, "entry_kind", "entry event (BOS vs CHoCH-on-daily-flip)")

    print("\n  date              dir    entry      stop    result   hrs")
    for t in trades[-5:]:
        print(f"  {t['time']}  {t['direction']:5s} {t['entry']:9.1f} "
              f"{t['stop']:9.1f}  {t['outcome']:7s} {t['hours']:4d}")


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=6)
    ap.add_argument("--symbol", default=None)
    ap.add_argument("--start", default=None, help="YYYY-MM-DD, out-of-sample")
    ap.add_argument("--end", default=None, help="YYYY-MM-DD")
    ap.add_argument("--mode", default="reversal", choices=["reversal", "continuation"],
                     help="reversal = evaluate_setup (pullback into a zone); "
                          "continuation = evaluate_trend_continuation_setup "
                          "(enter on a fresh trend-aligned 4H BOS)")
    ap.add_argument("--funding-filter", dest="funding_filter", type=float, default=0.0,
                    help="Skip setups where funding (%% per 8h) is >= this on the "
                         "trade's own side, e.g. 0.03. 0 disables.")
    ap.add_argument("--rsi-filter", dest="rsi_filter", default="off",
                    choices=["off", "1h", "4h"],
                    help="Pre-registered hypothesis: a setup whose latest confirmed "
                         "pivot carries a same-direction regular RSI divergence "
                         "(lower low / higher RSI for a long, mirror for a short) "
                         "outperforms one without. 1h/4h = require it on that "
                         "timeframe; off = record it per trade but do not filter.")
    ap.add_argument("--fee-cap", dest="fee_cap", type=float, default=None,
                    help="Continuation only. Override MAX_FEE_PCT_OF_RISK (live 10). "
                         "Pre-registered 2026-09-15: the fee gate is the tightest gate "
                         "after structure; test whether 15 / 20 adds net-positive trades.")
    ap.add_argument("--choch-flip-hours", dest="choch_flip_hours", type=float, default=0.0,
                    help="Continuation only. Also take a fresh 4H CHoCH when the DAILY "
                         "flipped the same way within this many hours — the opening leg "
                         "of a new trend, which the BOS-only rule cannot see. 0 = off. "
                         "Pre-registered 2026-09-19 after BTC's rally off the lows "
                         "registered as a CHoCH and was sat out from 78,047 to 81,265.")
    ap.add_argument("--no-kill-zone", dest="no_kill_zone", action="store_true",
                    help="Reversal only. Drop the London/NY session gate and take "
                         "setups at any hour. Pre-registered 2026-09-18 after three "
                         "symbols lined up structurally outside the window.")
    ap.add_argument("--stop-mode", dest="stop_mode", default="candle",
                    choices=["candle", "structure", "hybrid"],
                    help="Continuation only. candle = breakout candle's own low/high "
                         "(live). structure = nearest confirmed 4H swing before the break, "
                         "never tighter than the candle. hybrid = candle, widened to "
                         "structure only when the candle stop fails the fee gate.")
    ap.add_argument("--target-r", dest="target_r", type=float, default=2.0,
                    help="Fixed-exit target as a multiple of risk (default 2.0 = the live "
                         "1:2). Reversal only in practice, since --exit trailing ignores it. "
                         "Pre-registered 2026-12-13 (Docs/07): the live 33%% reversal win rate "
                         "sits under the 1:2 breakeven (35.6%%) but over the 1:3 one (26.9%%).")
    ap.add_argument("--exit", dest="exit_style", default="fixed",
                     choices=["fixed", "trailing"],
                     help="fixed = walk to stop or a hard 1:2 (original). "
                          "trailing = breakeven at 1R, half off at 1:2, rest "
                          "trails behind new swings — 4H swings for "
                          "--mode continuation, 1H swings for --mode reversal.")
    args = ap.parse_args()

    if args.start:
        print(f"OUT-OF-SAMPLE WINDOW {args.start} to {args.end}")
    print(f"MODE: {args.mode}  EXIT: {args.exit_style}  "
          f"FEE CAP: {args.fee_cap if args.fee_cap is not None else mon.MAX_FEE_PCT_OF_RISK}  "
          f"STOP: {args.stop_mode}  "
          f"KILL ZONE: {'off' if args.no_kill_zone else 'required'}  "
          f"CHOCH-FLIP: {(str(args.choch_flip_hours) + 'h') if args.choch_flip_hours else 'off'}  "
          f"TARGET: {args.target_r}R")
    symbols = [args.symbol.upper()] if args.symbol else mon.SYMBOLS
    for sym in symbols:
        trades, gates, bars = await backtest(sym, args.months, args.start, args.end,
                                              args.mode, args.exit_style, args.funding_filter,
                                              args.rsi_filter, args.fee_cap, args.stop_mode,
                                              not args.no_kill_zone, args.choch_flip_hours,
                                              target_r=args.target_r)
        report(sym, trades, gates, bars)


if __name__ == "__main__":
    asyncio.run(main())
