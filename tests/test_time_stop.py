"""
Docs/06 outcomes in the live system:
  T3 passed -> reversal trades get an 8-hour time stop (paper journal and
               real-position management).
  T1 failed -> reversal trades no longer get a breakeven move.
"""
from datetime import datetime, timedelta, timezone

import journal
import standalone_monitor as m

OPENED = datetime(2026, 11, 25, 7, 7, tzinfo=timezone.utc)


def _paper(**kw):
    t = {"symbol": "BTCUSDT", "mode": "reversal", "direction": "short", "entry": 100.0,
         "stop": 110.0, "target": 80.0, "fee_pct": 5.0, "opened": OPENED.isoformat(),
         "status": "open"}
    t.update(kw)
    return t


def _bar(price, lo=None, hi=None):
    return {"price": price, "bar_low": lo if lo is not None else price,
            "bar_high": hi if hi is not None else price}


# --------------------------------------------------------------------------- #
# paper journal
# --------------------------------------------------------------------------- #
def test_paper_trade_that_never_worked_is_closed_at_8h():
    t = _paper()
    for h in range(1, 8):                    # drifts around entry, best +0.3R
        assert not m.update_paper_trade(t, _bar(99.0, lo=97.0, hi=101.0), OPENED + timedelta(hours=h))
    assert m.update_paper_trade(t, _bar(102.0), OPENED + timedelta(hours=8))
    assert t["status"] == "loss" and t["exit_reason"] == "time_stop"
    assert t["r"] == -0.25                   # -0.2R at the close, minus 5% fee


def test_paper_trade_that_reached_half_r_is_left_alone():
    t = _paper()
    m.update_paper_trade(t, _bar(96.0, lo=94.0), OPENED + timedelta(hours=2))   # +0.6R
    assert not m.update_paper_trade(t, _bar(101.0), OPENED + timedelta(hours=8))
    assert t["status"] == "open"


def test_time_stop_checks_once_and_never_again():
    t = _paper()
    m.update_paper_trade(t, _bar(96.0, lo=94.0), OPENED + timedelta(hours=8))   # worked
    t["best_r"] = 0.0                        # even if it later looked unworked...
    assert not m.update_paper_trade(t, _bar(101.0), OPENED + timedelta(hours=9))


def test_continuation_paper_trades_have_no_time_stop():
    t = _paper(mode="continuation", current_stop=110.0, partial_r=0.0,
               breakeven_done=False, partial_done=False)
    assert not m.update_paper_trade(t, _bar(101.0), OPENED + timedelta(hours=8))


# --------------------------------------------------------------------------- #
# real positions
# --------------------------------------------------------------------------- #
def _pos(mode="reversal"):
    return {"symbol": "BTCUSDT", "direction": "short", "entry": 100.0, "stop": 110.0,
            "mode": mode, "opened": OPENED.isoformat()}


def test_real_reversal_position_gets_a_time_stop_message_with_exit_price():
    pos = _pos()
    msgs = m.manage_position(pos, _bar(101.0), OPENED + timedelta(hours=8))
    assert msgs and msgs[0].startswith("TIME STOP — BTCUSDT SHORT")
    assert pos["closed"] and pos["exit_price"] == 101.0


def test_real_reversal_position_gets_no_breakeven_move():
    pos = _pos()
    msgs = m.manage_position(pos, _bar(90.0, lo=89.0), OPENED + timedelta(hours=2))   # +1.1R
    assert not any("BREAKEVEN" in x for x in msgs) and not pos.get("breakeven_done")


def test_continuation_position_still_moves_to_breakeven():
    pos = _pos(mode="continuation")
    msgs = m.manage_position(pos, _bar(90.0, lo=89.0), OPENED + timedelta(hours=2))
    assert any("BREAKEVEN" in x for x in msgs)


def test_the_rule_constants_match_the_preregistration():
    assert (journal.TIME_STOP_HOURS, journal.TIME_STOP_MIN_R) == (8, 0.5)


def test_reversal_alert_states_the_time_stop_and_drops_breakeven():
    setup = {"entry": 59300.7, "stop": 60145.19, "direction": "short",
             "kill_zone": "London", "zone": {"bottom": 59451.1, "top": 60085.1}}
    msg = m.format_setup_alert("BTCUSDT", {"trend_1d": "down", "trend_4h": "down"},
                               setup, datetime(2026, 11, 25, 7, 7, tzinfo=timezone.utc))
    assert "by 15:07 UTC / 20:37 SL, close at market" in msg
    assert "breakeven stop at" not in msg
