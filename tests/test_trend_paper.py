"""The Family E paper trial (Docs/15, trend_paper.py).

The trial is the only evidence that will decide whether the pass was real, so
the things that would silently corrupt it are tested here: double-counting a
day, scoring the wrong day's return, charging the wrong fee, and sizing from a
candle that has not closed.
"""
import math

import trend_backtest as tb
import trend_paper as tp

SYMS = tp.SYMBOLS


def _market(series, funding=None):
    """series: {symbol: [(date, close), ...]} oldest first."""
    return {s: {"dates": [d for d, _ in rows], "closes": [c for _, c in rows],
                "funding": (funding or {}).get(s, {})}
            for s, rows in series.items()}


def _rising(n=80, step=0.01, start=100.0, day0=1):
    rows, price = [], start
    for i in range(n):
        price *= 1 + step * (1 if i % 2 else -0.5)      # up, with wiggle for vol
        rows.append((f"2026-01-{day0 + i:03d}", price))
    return rows


def _five(rows):
    return {s: list(rows) for s in SYMS}


def test_opening_the_book_records_positions_but_no_return():
    j, note = tp.advance([], _market(_five(_rising())))
    assert len(j) == 1
    assert j[0]["net"] is None and j[0]["equity"] == 1.0
    assert set(j[0]["positions"]) == set(SYMS)
    assert "opened" in note


def test_running_twice_on_the_same_data_changes_nothing():
    market = _market(_five(_rising()))
    j, _ = tp.advance([], market)
    again, note = tp.advance([dict(r) for r in j], market)
    assert len(again) == len(j)
    assert "already up to date" in note


def test_a_new_day_scores_the_position_set_the_day_before():
    rows = _rising(80)
    j, _ = tp.advance([], _market(_five(rows[:-1])))
    pos = j[0]["positions"][SYMS[0]]
    j, _ = tp.advance(j, _market(_five(rows)))
    assert len(j) == 2
    ret = rows[-1][1] / rows[-2][1] - 1
    # Equal weight, no funding, and the first scored day pays the fee of
    # opening the book from flat.
    expected_fee = abs(pos) * tb.TAKER_FEE_PCT / 100.0
    # Rows are stored rounded to 8 decimals, hence the tolerance.
    assert abs(j[1]["gross"] - pos * ret) < 1e-8
    assert abs(j[1]["fee"] - expected_fee) < 1e-8
    assert abs(j[1]["net"] - (pos * ret - expected_fee)) < 1e-8
    assert abs(j[1]["equity"] - (1 + j[1]["net"])) < 1e-8


def test_no_fee_when_the_position_does_not_change():
    rows = _rising(82)
    j, _ = tp.advance([], _market(_five(rows[:-2])))
    j, _ = tp.advance(j, _market(_five(rows[:-1])))
    j, _ = tp.advance(j, _market(_five(rows)))
    assert len(j) == 3
    # Third row's fee is the change between row 0 and row 1's positions.
    change = sum(abs(j[1]["positions"][s] - j[0]["positions"][s]) for s in SYMS) / len(SYMS)
    assert abs(j[2]["fee"] - change * tb.TAKER_FEE_PCT / 100.0) < 1e-9


def test_a_long_pays_positive_funding():
    rows = _rising(80)
    day = rows[-1][0]
    funding = {s: {day: 0.03} for s in SYMS}            # percent, summed over the day
    j, _ = tp.advance([], _market(_five(rows[:-1])))
    j, _ = tp.advance(j, _market(_five(rows), funding))
    assert j[0]["positions"][SYMS[0]] > 0
    assert abs(j[1]["funding"] - j[0]["positions"][SYMS[0]] * 0.03 / 100.0) < 1e-9
    assert j[1]["net"] < j[1]["gross"]


def test_catching_up_scores_every_missed_day_in_order():
    rows = _rising(84)
    j, _ = tp.advance([], _market(_five(rows[:-3])))
    j, note = tp.advance(j, _market(_five(rows)))
    assert len(j) == 4, "three missed days must each be scored, not collapsed"
    assert [r["date"] for r in j[1:]] == [d for d, _ in rows[-3:]]
    assert note.count(";") == 2


def test_a_symbol_short_of_history_blocks_the_whole_book():
    rows = _rising(80)
    series = _five(rows)
    series[SYMS[0]] = rows[-10:]                        # far too short to size
    j, note = tp.advance([], _market(series))
    assert j == [] and "not enough history" in note


def test_the_tracker_tracks_the_30_day_signal_not_the_90_day_one():
    """Docs/14's 90-day lookback failed; Docs/15's 30-day one passed. Tracking
    the wrong constant would quietly run the dead strategy for three months."""
    assert tp.SIGNAL_DAYS == 30
    assert tb.LOOKBACK == 90
    rows = _rising(80)
    j, _ = tp.advance([], _market(_five(rows)))
    closes = [c for _, c in rows]
    assert abs(j[0]["positions"][SYMS[0]] - round(tb.position_for(closes, 30), 6)) < 1e-9
    assert tb.position_for(closes, 90) is None, "90 days needs more history than this"


def test_the_tracker_sizes_through_the_backtest_function():
    rows = _rising(80)
    j, _ = tp.advance([], _market(_five(rows)))
    expected = tb.position_for([c for _, c in rows], tp.SIGNAL_DAYS)
    assert abs(j[0]["positions"][SYMS[0]] - round(expected, 6)) < 1e-9


def test_band_and_verdict_use_sliding_windows():
    ref = [0.01, -0.02, 0.03, -0.01, 0.02, 0.00, -0.03, 0.01]
    band = tp.expected_band(3, ref)
    assert band and band[0] <= band[1] <= band[2]
    assert tp.expected_band(99, ref) is None
    assert "BELOW" in tp.verdict(band[0] - 0.5, band)
    assert "on track" in tp.verdict(band[1], band)
    assert "above" in tp.verdict(band[2] + 0.5, band)


def test_report_never_calls_an_unfinished_trial_a_result():
    j, _ = tp.advance([], _market(_five(_rising())))
    text = tp.report(j, [0.001] * 500)
    assert "no scored days yet" in text
    rows = _rising(81)
    j, _ = tp.advance([], _market(_five(rows[:-1])))
    j, _ = tp.advance(j, _market(_five(rows)))
    text = tp.report(j, [0.001] * 500)
    assert "NOT A RESULT YET" in text and "day 1 of 90" in text
    assert "Sharpe +0.92" in text, "the registered figure must stay visible"


def test_sharpe_matches_a_hand_computation():
    ret = [0.01, -0.005, 0.02]
    j = [{"date": "2026-01-01", "positions": {}, "net": None, "equity": 1.0}]
    eq = 1.0
    for i, r in enumerate(ret):
        eq *= 1 + r
        j.append({"date": f"2026-01-{i + 2:02d}", "positions": {}, "net": r, "equity": eq})
    text = tp.report(j, [])
    mean = sum(ret) / 3
    sd = (sum((x - mean) ** 2 for x in ret) / 3) ** 0.5
    sharpe = (mean * tb.DAYS_PER_YEAR) / (sd * math.sqrt(tb.DAYS_PER_YEAR))
    assert f"Sharpe {sharpe:+.2f}" in text
    assert f"net {100 * (eq - 1):+.2f}%" in text


def test_the_scored_return_uses_yesterdays_position_not_todays():
    """The lookahead that matters for a live tracker.

    Scoring a day with the position computed FROM that day's close is the 2026-09
    backtest bug wearing different clothes: it would credit the record with a
    size chosen after the move was known. The last day here jumps hard, so the
    two positions are far apart and the wrong one cannot hide in rounding.
    """
    rows = _rising(80)
    jump_day, last_close = "2026-01-081", rows[-1][1] * 1.4
    full = rows + [(jump_day, last_close)]

    j, _ = tp.advance([], _market(_five(rows)))
    yesterday = j[0]["positions"][SYMS[0]]
    j, _ = tp.advance(j, _market(_five(full)))
    today = j[1]["positions"][SYMS[0]]

    assert abs(today - yesterday) > 1e-4, "the jump must move the position"
    ret = last_close / rows[-1][1] - 1
    assert abs(j[1]["gross"] - yesterday * ret) < 1e-8
    assert abs(j[1]["gross"] - today * ret) > 1e-6
