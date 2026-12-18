"""Docs/20: the ATR yardstick and the split it drives.

The failure that matters here is a quiet one: an ATR that peeks at the candle
being decided on would make every headroom number meaningless while looking
perfectly reasonable. So the tests pin the arithmetic by hand and pin which
candles the function is allowed to see.
"""
import math

import backtest as bt
import vol_filter_test as vf


def _c(high, low, close):
    return {"high": high, "low": low, "close": close, "open": close}


def test_atr_is_the_mean_true_range_by_hand():
    # Three flat candles then one 10-wide: TR = high-low for each, since the
    # previous close sits inside each range.
    candles = [_c(10, 9, 9.5) for _ in range(14)] + [_c(20, 10, 15)]
    # period=2 over the last two: TRs are (10-9)=1 and max(20-10, |20-9.5|,
    # |10-9.5|) = 10.5  ->  mean 5.75
    got = bt.atr_pct(candles, price=100.0, period=2)
    assert math.isclose(got, 5.75, rel_tol=1e-9), got


def test_atr_needs_one_more_candle_than_its_period():
    candles = [_c(10, 9, 9.5) for _ in range(14)]
    assert bt.atr_pct(candles, 100.0, period=14) is None, "14 candles cannot give ATR(14)"
    assert bt.atr_pct(candles + [_c(10, 9, 9.5)], 100.0, period=14) is not None


def test_atr_ignores_everything_before_its_window():
    """Ancient history must not move the number - otherwise a long slice and a
    short one disagree about the same moment."""
    recent = [_c(10, 9, 9.5) for _ in range(15)]
    assert bt.atr_pct([_c(999, 1, 500)] * 50 + recent, 100.0, period=14) == \
           bt.atr_pct(recent, 100.0, period=14)


def test_the_last_candle_counts_which_is_why_the_caller_slices_it_off():
    """backtest passes c4h_slice[:-1] precisely because the final element is
    the forming candle. If appending a candle did NOT change the answer, that
    slice would be pointless and the guard could rot unnoticed."""
    base = [_c(10, 9, 9.5) for _ in range(15)]
    assert bt.atr_pct(base + [_c(90, 10, 50)], 100.0, period=14) != \
           bt.atr_pct(base, 100.0, period=14)


def test_zero_price_or_empty_is_none_not_a_crash():
    assert bt.atr_pct([], 100.0) is None
    assert bt.atr_pct([_c(10, 9, 9.5)] * 15, 0.0) is None


def _t(stop, atr, r):
    return {"stop_dist_pct": stop, "atr_pct": atr, "r": r}


def test_headroom_split_is_on_the_right_side_of_the_line():
    trades = [_t(2.0, 1.0, 1.0),      # headroom 2.0  kept
              _t(1.0, 1.0, -1.0),     # headroom 1.0  kept - the bar is >=
              _t(0.5, 1.0, -1.0)]     # headroom 0.5  cut
    kept, cut = vf.split_by_headroom(trades, 1.0)
    assert len(kept) == 2 and len(cut) == 1
    assert cut[0]["stop_dist_pct"] == 0.5


def test_the_control_cuts_the_same_number_of_trades():
    """A control that cut a different number would be comparing two rules of
    different strength, and the comparison would mean nothing."""
    trades = [_t(3.0, 1.0, 1.0), _t(2.0, 4.0, -1.0), _t(1.0, 1.0, 0.5), _t(0.5, 1.0, -1.0)]
    _kept, cut = vf.split_by_headroom(trades, 1.0)
    c_kept, c_cut = vf.split_by_raw_stop(trades, len(cut))
    assert len(c_cut) == len(cut)
    assert len(c_kept) + len(c_cut) == len(trades)
    assert max(t["stop_dist_pct"] for t in c_cut) <= min(t["stop_dist_pct"] for t in c_kept)


def test_the_two_rules_can_disagree():
    """If headroom and raw stop always picked the same trades the control
    could never fail, and Docs/20's whole test would be theatre."""
    trades = [_t(3.0, 9.0, -1.0),     # wide stop, wilder market -> headroom cuts it
              _t(0.6, 0.1, +1.0)]     # tight stop, calm market  -> raw stop cuts it
    _k, cut = vf.split_by_headroom(trades, 1.0)
    _ck, c_cut = vf.split_by_raw_stop(trades, len(cut))
    assert cut[0]["stop_dist_pct"] != c_cut[0]["stop_dist_pct"]


def test_welch_needs_both_sides_and_finds_a_real_difference():
    assert vf.welch([1.0] * 3, [0.0] * 9) is None, "too few on one side"
    t = vf.welch([1.0, 1.2, 0.9, 1.1, 1.0, 1.05], [-1.0, -0.9, -1.1, -1.0, -1.05, -0.95])
    assert t > 10, "a clean separation must show a large t"
    assert vf.welch([0.0] * 6, [0.0] * 6) is None, "no variance, no test"
