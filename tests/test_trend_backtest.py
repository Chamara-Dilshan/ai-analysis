"""Audit of the Docs/14 / Docs/15 trend harness.

Episode 1 of the case study was a backtest that was 96% wrong because it read
candle values that did not exist yet. Family E is the first hypothesis in this
project to pass its bar, so the harness that produced the pass is checked here
against numbers computed by hand, and the lookahead test is written so that it
FAILS if the signal is allowed to see the return it earns.
"""
import math
import statistics as st

import trend_backtest as tb

DAY_MS = 86_400_000
START_MS = 1_600_000_000_000          # arbitrary, aligned to nothing


def _candles(closes, start_ms=START_MS):
    candles = [{"open_time": f"day{i}", "open": c, "high": c, "low": c,
                "close": c, "volume": 1.0} for i, c in enumerate(closes)]
    times = [start_ms + i * DAY_MS for i in range(len(closes))]
    return candles, times


def _wiggle(n, step=0.01, base=100.0):
    """Alternating +/- step so realised volatility is non-zero and constant."""
    out, price = [], base
    for i in range(n):
        price *= (1 + step) if i % 2 else (1 - step)
        out.append(price)
    return out


def test_signal_cannot_see_the_return_it_earns():
    """The position for a day must depend only on closes up to that day.

    Two series are identical up to day K and then diverge violently. Every
    position whose signal day is before K must be identical in both. Letting
    the sign or the size read closes[i+1] breaks this on day K-1, so this test
    fails on a lookahead harness - verified by breaking it on purpose.
    """
    K = 60
    base = _wiggle(K)
    tail_up = [base[-1] * 2.0 * (1.01 ** i) for i in range(1, 21)]
    tail_dn = [base[-1] * 0.5 * (0.99 ** i) for i in range(1, 21)]
    cand_up, times = _candles(base + tail_up)
    cand_dn, _ = _candles(base + tail_dn)
    out_up = tb.build_series(cand_up, times, [], [], START_MS, 30)
    out_dn = tb.build_series(cand_dn, times, [], [], START_MS, 30)
    checked = 0
    for a, b in zip(out_up, out_dn, strict=True):
        if times.index(a["t"]) - 1 >= K:              # day K legitimately sees close K
            break
        assert a["pos"] == b["pos"], "a position changed because of a future close"
        checked += 1
    assert checked > 10


def test_position_earns_the_next_days_return_exactly():
    closes = _wiggle(90)
    candles, times = _candles(closes)
    rows = tb.build_series(candles, times, [], [], START_MS, 30)
    assert rows
    for r in rows:
        i = times.index(r["t"]) - 1            # the day the position was set
        expected_sign = 1.0 if closes[i] > closes[i - 30] else -1.0
        window = [closes[k] / closes[k - 1] - 1 for k in range(i - 29, i + 1)]
        vol = st.pstdev(window) * math.sqrt(tb.DAYS_PER_YEAR)
        expected = expected_sign * min(tb.MAX_LEVERAGE, tb.VOL_TARGET / vol)
        assert abs(r["pos"] - expected) < 1e-12
        assert abs(r["gross"] - expected * (closes[i + 1] / closes[i] - 1)) < 1e-12


def test_fees_are_charged_on_the_change_in_position_only():
    """A series whose sign never flips pays no fee once the book is built."""
    closes = [100.0 * (1.01 ** i) for i in range(90)]      # strictly rising
    rows = tb.build_series(*_candles(closes), [], [], START_MS, 30)
    assert rows and all(r["pos"] > 0 for r in rows)
    # Volatility is constant here, so the size never changes either.
    assert all(r["fee"] == 0 for r in rows[1:])
    flips = [r for r in tb.build_series(*_candles(_wiggle(200, step=0.06)), [], [],
                                        START_MS, 30) if r["fee"] > 0]
    assert flips, "an alternating series must pay fees somewhere"


def test_a_long_pays_positive_funding_and_a_short_receives_it():
    closes = [100.0 * (1.01 ** i) for i in range(90)]
    candles, times = _candles(closes)
    rate = 0.01                                            # percent per settlement
    f_times = [t + h for t in times for h in (0, DAY_MS // 3, 2 * DAY_MS // 3)]
    rows = tb.build_series(candles, times, f_times, [rate] * len(f_times), START_MS, 30)
    assert rows
    r = rows[0]
    assert r["pos"] > 0
    assert abs(r["funding"] - r["pos"] * 3 * rate / 100.0) < 1e-12
    assert r["net"] < r["gross"]                           # the long pays

    falling = [100.0 * (0.99 ** i) for i in range(90)]
    short = tb.build_series(*_candles(falling), f_times, [rate] * len(f_times),
                            START_MS, 30)[0]
    assert short["pos"] < 0
    assert short["funding"] < 0                            # the short receives


def test_lag_shifts_which_return_is_earned():
    closes = _wiggle(90)
    candles, times = _candles(closes)
    base = tb.build_series(candles, times, [], [], START_MS, 30)
    lagged = tb.build_series(candles, times, [], [], START_MS, 30, lag=1)
    assert base[0]["pos"] == lagged[0]["pos"]              # same signal
    i = times.index(base[0]["t"]) - 1
    assert abs(lagged[0]["gross"] - base[0]["pos"] * (closes[i + 2] / closes[i + 1] - 1)) < 1e-12


def test_warm_up_days_are_sized_but_not_recorded():
    closes = _wiggle(120)
    candles, times = _candles(closes)
    begin = times[60]
    rows = tb.build_series(candles, times, [], [], begin, 30)
    assert rows and all(r["t"] > begin for r in rows)
    assert rows[0]["fee"] == 0, "the book was already built during warm-up"


def test_extra_channels_are_sliced_to_the_signal_day():
    """The bench feeds signals more than price (taker flow, funding, breadth).
    That is a second way to leak the future, so it gets the same guard: a
    signal must never see an `extra` value dated after its own day.
    """
    closes = _wiggle(90)
    candles, times = _candles(closes)
    marker = list(range(len(closes)))          # each day's own index
    seen = []

    def signal(ctx, prev):
        seen.append((len(ctx["closes"]), ctx["marker"][-1], len(ctx["marker"])))
        return 1.0

    rows = tb.build_series(candles, times, [], [], START_MS, 30,
                           signal=signal, extra={"marker": marker})
    assert rows and seen
    for n_closes, last_marker, n_marker in seen:
        assert n_marker == n_closes, "extra must be sliced like closes"
        assert last_marker == n_closes - 1, "a signal saw a value from the future"


def test_scale_false_takes_the_direction_at_full_size():
    """The control used by Docs/19: no volatility targeting, so a result can be
    split into what the signal did and what the sizing did."""
    closes = _wiggle(90)
    scaled = tb.build_series(*_candles(closes), [], [], START_MS, 30)
    raw = tb.build_series(*_candles(closes), [], [], START_MS, 30, scale=False)
    assert all(abs(r["pos"]) == 1.0 for r in raw)
    assert any(abs(r["pos"]) != 1.0 for r in scaled)
    # Same signs throughout: only the size differs.
    assert [1 if r["pos"] > 0 else -1 for r in raw] == \
           [1 if r["pos"] > 0 else -1 for r in scaled]
