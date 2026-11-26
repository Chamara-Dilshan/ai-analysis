"""backtest.simulate's optional exits (Docs/06): breakeven and a time stop.
Both are off by default, so every existing result is unchanged."""
import backtest as bt


def _bars(*hl):
    """1H bars from (high, low, close) tuples; bar 0 is the entry bar."""
    return [{"high": h, "low": lo, "close": c} for h, lo, c in [(100, 100, 100)] + list(hl)]


# A long: entry 100, stop 90 (1R = 10), target 120.
def test_defaults_are_unchanged():
    bars = _bars((111, 99, 105), (106, 89, 90))          # reaches +1.1R, then the stop
    assert bt.simulate(bars, 0, "long", 100, 90) == ("loss", -1.0, 2)


def test_breakeven_turns_that_loser_into_a_scratch():
    bars = _bars((111, 99, 105), (106, 89, 90))
    assert bt.simulate(bars, 0, "long", 100, 90, be_at=1.0) == ("scratch", 0.0, 2)


def test_breakeven_only_applies_from_the_next_bar():
    bars = _bars((111, 89, 95))                          # +1R and the stop in one bar
    assert bt.simulate(bars, 0, "long", 100, 90, be_at=1.0) == ("loss", -1.0, 1)


def test_time_stop_exits_a_trade_that_has_not_worked():
    bars = _bars((103, 98, 101), (102, 97, 99), (101, 96, 97))
    assert bt.simulate(bars, 0, "long", 100, 90, time_stop=(2, 0.5)) == ("loss", -0.1, 2)


def test_time_stop_leaves_a_trade_that_already_worked():
    bars = _bars((106, 99, 104), (105, 101, 103), (121, 102, 120))   # +0.6R by hour 1
    assert bt.simulate(bars, 0, "long", 100, 90, time_stop=(2, 0.5)) == ("win", 2.0, 3)


def test_short_side_mirrors():
    bars = _bars((101, 89, 95), (111, 94, 110))          # short reaches +1.1R, then stop
    assert bt.simulate(bars, 0, "short", 100, 110, be_at=1.0) == ("scratch", 0.0, 2)
