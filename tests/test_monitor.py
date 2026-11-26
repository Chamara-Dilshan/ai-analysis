"""Tests for standalone_monitor's setup-gate logic.

These cover the parts that decide whether Chamara's phone buzzes, which is
where a silent bug is most expensive: a monitor that never fires looks
identical to a quiet market.
"""
from datetime import datetime, timedelta, timezone

import risk
import standalone_monitor as m


# --- zone width filter -----------------------------------------------------

def test_wide_enough_rejects_one_tick_gaps():
    # The real case that broke this: a $10.30 band on a $79k asset. Price can
    # never be meaningfully inside that when the hourly check happens.
    assert not m.wide_enough(77800.0, 77789.7, 79215.3)


def test_wide_enough_accepts_a_real_zone():
    # A genuine 4H gap, ~1.5% wide.
    assert m.wide_enough(74482.8, 73399.7, 79215.3)


def test_pick_demand_zone_skips_micro_gap_for_real_one():
    struct = {
        "order_blocks": {"open": []},
        "fair_value_gaps": {"open": [
            # Nearest to price, but far too thin to trade.
            {"type": "bullish", "top": 77800.0, "bottom": 77789.7},
            # Further away, but an actual zone.
            {"type": "bullish", "top": 74482.8, "bottom": 73399.7},
        ]},
    }
    zone = m.pick_demand_zone(struct, 79215.3)
    assert zone == {"top": 74482.8, "bottom": 73399.7, "kind": "fvg"}


def test_pick_demand_zone_returns_none_when_all_too_thin():
    struct = {
        "order_blocks": {"open": []},
        "fair_value_gaps": {"open": [
            {"type": "bullish", "top": 77800.0, "bottom": 77789.7},
        ]},
    }
    assert m.pick_demand_zone(struct, 79215.3) is None


# --- structure-event regression guard --------------------------------------

def test_is_newer_accepts_a_later_event():
    assert m.is_newer("2026-08-24T12:00:00+00:00", "2026-08-23T04:00:00+00:00")


def test_is_newer_rejects_an_earlier_event():
    # The observed bug: the engine revised "latest" backwards a day and the
    # old != comparison re-alerted on an event already seen.
    assert not m.is_newer("2026-08-23T04:00:00+00:00", "2026-08-24T12:00:00+00:00")


def test_is_newer_rejects_the_same_event():
    assert not m.is_newer("2026-08-24T12:00:00+00:00", "2026-08-24T12:00:00+00:00")


def test_is_newer_accepts_first_ever_event():
    assert m.is_newer("2026-08-24T12:00:00+00:00", None)


# --- kill zones ------------------------------------------------------------

def test_kill_zone_detects_london():
    assert m.active_kill_zone(datetime(2026, 8, 24, 8, 0, tzinfo=timezone.utc)) == "London"


def test_kill_zone_detects_new_york():
    assert m.active_kill_zone(datetime(2026, 8, 24, 14, 0, tzinfo=timezone.utc)) == "New York"


def test_kill_zone_excludes_weekends():
    # 2026-08-23 is a Sunday, 08:00 would otherwise be inside London.
    assert m.active_kill_zone(datetime(2026, 8, 23, 8, 0, tzinfo=timezone.utc)) is None


def test_kill_zone_end_is_exclusive():
    assert m.active_kill_zone(datetime(2026, 8, 24, 15, 0, tzinfo=timezone.utc)) is None


# --- the full gate ---------------------------------------------------------

def _result(price, trend_1d="up", trend_4h="up", zone=None, ev_dir="bullish",
            ev_age_hours=1):
    now = datetime(2026, 8, 24, 14, 0, tzinfo=timezone.utc)
    ev_time = (now - timedelta(hours=ev_age_hours)).isoformat()
    return {
        "price": price,
        "trend_1d": trend_1d,
        "trend_4h": trend_4h,
        "demand": zone,
        "supply": None,
        "event_1h": {"direction": ev_dir, "time": ev_time},
    }, now


ZONE = {"top": 74482.8, "bottom": 73399.7}


def test_setup_ready_when_every_gate_passes():
    # Entry near the top of the zone, so the stop is wide enough that fees
    # stay a small fraction of the risk.
    r, now = _result(74400.0, zone=ZONE)
    setup = m.evaluate_setup(r, now)
    assert setup["ready"], setup["gates"]
    assert setup["direction"] == "long"
    assert setup["entry"] == 74400.0
    # Stop sits just under the zone that is supposed to hold.
    assert setup["stop"] < ZONE["bottom"]


def test_no_setup_when_fees_eat_the_risk():
    # Entering at the zone floor makes the stop very tight; on a $200 account
    # the round trip then costs a large slice of the $4 risked, which demands
    # a far higher win rate than the stated R:R implies.
    r, now = _result(74000.0, zone=ZONE)
    setup = m.evaluate_setup(r, now)
    assert not setup["ready"]
    assert setup["gates"]["fee_ok"] is False
    assert setup["fee_pct"] > m.MAX_FEE_PCT_OF_RISK


def test_no_setup_during_a_news_blackout():
    r, now = _result(74400.0, zone=ZONE)
    setup = m.evaluate_setup(r, now, news_blocked=True)
    assert not setup["ready"]
    assert setup["gates"]["news_clear"] is False


def test_news_gate_passes_when_calendar_is_clear():
    r, now = _result(74400.0, zone=ZONE)
    setup = m.evaluate_setup(r, now, news_blocked=False)
    assert setup["gates"]["news_clear"] is True


def test_no_setup_when_price_outside_zone():
    r, now = _result(79000.0, zone=ZONE)
    setup = m.evaluate_setup(r, now)
    assert not setup["ready"]
    assert setup["gates"]["in_zone"] is False


def test_no_setup_when_timeframes_disagree():
    r, now = _result(74000.0, trend_4h="down", zone=ZONE)
    setup = m.evaluate_setup(r, now)
    assert not setup["ready"]
    assert setup["gates"]["aligned"] is False


def test_no_setup_when_trigger_points_the_wrong_way():
    r, now = _result(74000.0, zone=ZONE, ev_dir="bearish")
    setup = m.evaluate_setup(r, now)
    assert not setup["ready"]
    assert setup["gates"]["trigger"] is False


def test_no_setup_when_trigger_is_stale():
    # Older than TRIGGER_MAX_AGE (12h) — the 1H turn is history, not a signal.
    r, now = _result(74000.0, zone=ZONE, ev_age_hours=20)
    setup = m.evaluate_setup(r, now)
    assert not setup["ready"]
    assert setup["gates"]["trigger"] is False


def test_trigger_still_counts_just_inside_the_window():
    # Backtesting showed a 3h window passed 0 times in 4,320 hours; this
    # guards the widened bound so it cannot silently tighten again.
    r, now = _result(74400.0, zone=ZONE, ev_age_hours=11)
    assert m.evaluate_setup(r, now)["gates"]["trigger"] is True


def test_no_setup_outside_kill_zone():
    r, _ = _result(74000.0, zone=ZONE)
    off_hours = datetime(2026, 8, 24, 3, 0, tzinfo=timezone.utc)
    setup = m.evaluate_setup(r, off_hours)
    assert not setup["ready"]
    assert setup["gates"]["kill_zone"] is False


def test_alert_message_carries_the_numbers_that_matter():
    r, now = _result(74400.0, zone=ZONE)
    setup = m.evaluate_setup(r, now)
    msg = m.format_setup_alert("BTCUSDT", r, setup, now)
    for expected in ("SETUP READY", "BTCUSDT", "LONG", "Entry", "Stop",
                     "ORDER", "Qty", "Targets", "breakeven", "NOT a recommendation"):
        assert expected in msg


# --- open position management ---------------------------------------------

def _pos(direction="long", entry=77200.0, stop=76780.0, **flags):
    p = {"symbol": "BTCUSDT", "direction": direction, "entry": entry,
         "stop": stop}
    p.update(flags)
    return p


def _tick(price, ev_dir=None, ev_age_hours=1):
    now = datetime(2026, 8, 24, 14, 0, tzinfo=timezone.utc)
    r = {"price": price, "event_1h": None}
    if ev_dir:
        r["event_1h"] = {
            "direction": ev_dir, "type": "CHoCH", "level": price,
            "time": (now - timedelta(hours=ev_age_hours)).isoformat(),
        }
    return r, now


def test_position_quiet_before_any_milestone():
    pos = _pos()
    r, now = _tick(77300.0)          # only ~0.24R
    assert m.manage_position(pos, r, now) == []


def test_position_flags_breakeven_at_1r():
    pos = _pos(mode="continuation")
    r, now = _tick(77620.0)          # exactly 1R
    msgs = m.manage_position(pos, r, now)
    assert any("BREAKEVEN" in x for x in msgs)
    assert pos["breakeven_done"]


def test_position_breakeven_announced_only_once():
    pos = _pos(breakeven_done=True)
    r, now = _tick(77620.0)
    assert not any("BREAKEVEN" in x for x in m.manage_position(pos, r, now))


def test_position_flags_first_target_at_2r():
    pos = _pos(breakeven_done=True)
    r, now = _tick(78040.0)          # 2R
    msgs = m.manage_position(pos, r, now)
    assert any("1:2 TARGET" in x for x in msgs)
    assert pos["partial_done"]


def test_position_reports_stop_hit_and_closes():
    pos = _pos()
    r, now = _tick(76770.0)          # through the stop
    msgs = m.manage_position(pos, r, now)
    assert any("STOP HIT" in x for x in msgs)
    assert pos["closed"]


def test_position_warns_on_opposing_1h_signal():
    pos = _pos()
    r, now = _tick(77300.0, ev_dir="bearish")
    msgs = m.manage_position(pos, r, now)
    assert any("OPPOSING SIGNAL" in x for x in msgs)


def test_position_ignores_a_signal_in_its_favour():
    pos = _pos()
    r, now = _tick(77300.0, ev_dir="bullish")
    assert not any("OPPOSING" in x for x in m.manage_position(pos, r, now))


def test_position_opposing_warning_rearms_after_structure_turns_back():
    pos = _pos(opposing_flagged=True)
    favourable, now = _tick(77300.0, ev_dir="bullish")
    m.manage_position(pos, favourable, now)
    assert pos["opposing_flagged"] is False


def test_short_position_milestones_run_the_other_way():
    pos = _pos(direction="short", entry=77200.0, stop=77620.0, mode="continuation")
    r, now = _tick(76780.0)          # 1R in profit for a short
    msgs = m.manage_position(pos, r, now)
    assert any("BREAKEVEN" in x for x in msgs)


# --- zone reachability (the bug the backtest found) ------------------------

def test_reached_zone_is_proximity_not_containment():
    # Open zones are open BECAUSE price has not returned to them, so a
    # containment test can never pass. Price just above the zone counts.
    zone = {"top": 77728.4, "bottom": 76857.1}
    assert m.reached_zone(zone, 77800.0)


def test_reached_zone_false_when_price_is_far_away():
    zone = {"top": 77728.4, "bottom": 76857.1}
    assert not m.reached_zone(zone, 79500.0)


def test_reached_zone_uses_the_hours_range_not_just_the_close():
    # Price dipped into the zone during the hour and closed well above it.
    # A close-only test misses this; the trade was available.
    zone = {"top": 77728.4, "bottom": 76857.1}
    assert not m.reached_zone(zone, 79000.0)
    assert m.reached_zone(zone, 79000.0, low=77500.0, high=79100.0)


def test_reached_zone_handles_missing_zone():
    assert not m.reached_zone(None, 79000.0)


# --- paper journal ---------------------------------------------------------

def _paper(direction="long", entry=74400.0, stop=73326.3, fee_pct=6.0):
    setup = {"direction": direction, "entry": entry, "stop": stop,
             "fee_pct": fee_pct}
    return m.record_paper_trade("BTCUSDT", setup, datetime(2026, 8, 24, 14, 0,
                                                            tzinfo=timezone.utc))


def test_paper_trade_records_a_1to2_target():
    t = _paper()
    assert t["status"] == "open"
    # 2R above entry for a long.
    assert t["target"] == round(74400.0 + 2 * (74400.0 - 73326.3), 2)


def test_paper_trade_stays_open_while_price_is_between():
    t = _paper()
    now = datetime(2026, 8, 24, 15, 0, tzinfo=timezone.utc)
    assert not m.update_paper_trade(t, {"price": 74800.0, "bar_low": 74500.0,
                                        "bar_high": 74900.0}, now)
    assert t["status"] == "open"


def test_paper_trade_resolves_as_a_win_and_charges_fees():
    t = _paper()
    now = datetime(2026, 8, 24, 18, 0, tzinfo=timezone.utc)
    assert m.update_paper_trade(t, {"price": 76600.0, "bar_low": 75000.0,
                                    "bar_high": 76600.0}, now)
    assert t["status"] == "win"
    assert t["r"] == 2.0 - 0.06          # gross 2R minus the round trip


def test_paper_trade_resolves_as_a_loss():
    t = _paper()
    now = datetime(2026, 8, 24, 16, 0, tzinfo=timezone.utc)
    assert m.update_paper_trade(t, {"price": 73300.0, "bar_low": 73000.0,
                                    "bar_high": 74400.0}, now)
    assert t["status"] == "loss"
    assert t["r"] == -1.0 - 0.06


def test_paper_trade_counts_a_bar_covering_both_as_a_loss():
    # Pessimistic: without tick data there is no way to know which came first.
    t = _paper()
    now = datetime(2026, 8, 24, 16, 0, tzinfo=timezone.utc)
    m.update_paper_trade(t, {"price": 74400.0, "bar_low": 73000.0,
                             "bar_high": 77000.0}, now)
    assert t["status"] == "loss"


def test_paper_trade_does_not_reopen_once_closed():
    t = _paper()
    now = datetime(2026, 8, 24, 16, 0, tzinfo=timezone.utc)
    m.update_paper_trade(t, {"price": 73300.0, "bar_low": 73000.0,
                             "bar_high": 74400.0}, now)
    assert not m.update_paper_trade(t, {"price": 76600.0, "bar_low": 76000.0,
                                        "bar_high": 76600.0}, now)
    assert t["status"] == "loss"


def test_paper_summary_reports_the_running_record():
    trades = [
        {"symbol": "BTCUSDT", "status": "win", "r": 1.94},
        {"symbol": "BTCUSDT", "status": "loss", "r": -1.06},
        {"symbol": "ETHUSDT", "status": "open"},
    ]
    out = m.paper_summary(trades)
    assert "2 resolved" in out and "1 wins" in out and "1 still open" in out


def test_paper_summary_before_anything_resolves():
    assert "no trades resolved yet" in m.paper_summary(
        [{"symbol": "BTCUSDT", "status": "open"}])


# --- trend-continuation setup (added 2026-08-29) ----------------------------
#
# The reversal gate above requires price to pull back into a demand/supply
# zone. Backtesting showed that requirement missed almost the entire
# 2026-08-19->08-28 rally — every check saw a confirmed bullish BOS but no
# qualifying pullback ever came. This gate trades the break itself instead:
# a fresh BOS (not CHoCH — that stays a reversal signal) in the direction of
# the 1D trend, stop at the breakout candle's own low/high, no zone or
# kill-zone requirement.

def _cont_candles(breakout_index=5, breakout_low=73500.0, breakout_high=74600.0):
    """Six flat candles, then one wide breakout candle at `breakout_index`
    whose [low, high] is what evaluate_trend_continuation_setup should pick
    up as the stop for a long/short respectively."""
    candles = [
        {"open_time": f"c{i}", "open": 74000.0, "high": 74050.0, "low": 73950.0,
         "close": 74000.0, "volume": 1.0}
        for i in range(breakout_index)
    ]
    candles.append({
        "open_time": "breakout", "open": 74000.0, "high": breakout_high,
        "low": breakout_low, "close": 74400.0, "volume": 5.0,
    })
    return candles


def _cont_event(direction="bullish", kind="BOS", level=74050.0, age_hours=1, index=5):
    now = datetime(2026, 8, 24, 14, 0, tzinfo=timezone.utc)
    ev_time = (now - timedelta(hours=age_hours)).isoformat()
    return {"type": kind, "direction": direction, "level": level,
            "time": ev_time, "index": index}, now


def test_continuation_fires_long_on_fresh_aligned_bos():
    event, now = _cont_event(direction="bullish")
    candles = _cont_candles()
    setup = m.evaluate_trend_continuation_setup("up", event, candles, 74400.0, now)
    assert setup["ready"], setup["gates"]
    assert setup["direction"] == "long"
    assert setup["entry"] == 74400.0
    assert setup["stop"] == candles[5]["low"]          # breakout candle's low


def test_continuation_fires_short_on_fresh_aligned_bos():
    # A wider high than the long test's default so the stop distance (~1.35%)
    # keeps fees under MAX_FEE_PCT_OF_RISK — a tight stop failing on fee drag
    # is a real, separate gate covered elsewhere, not what this test targets.
    event, now = _cont_event(direction="bearish")
    candles = _cont_candles(breakout_high=75000.0)
    setup = m.evaluate_trend_continuation_setup("down", event, candles, 74000.0, now)
    assert setup["ready"], setup["gates"]
    assert setup["direction"] == "short"
    assert setup["stop"] == candles[5]["high"]         # breakout candle's high


def test_continuation_ignores_a_choch():
    # A CHoCH is the reversal signal evaluate_setup already handles — this
    # gate is only for continuation (BOS), so it must not double-fire.
    event, now = _cont_event(direction="bullish", kind="CHoCH")
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    assert not setup["ready"]
    assert setup["gates"]["trend_aligned_bos"] is False


def test_continuation_ignores_bos_against_the_daily_trend():
    # A bullish BOS while daily is still down is a 4H-only counter-trend
    # move, not continuation of anything — belongs to the stricter reversal
    # rule (if it belongs anywhere), not this one.
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup("down", event, _cont_candles(), 74400.0, now)
    assert not setup["ready"]
    assert setup["direction"] is None


def test_continuation_rejects_a_stale_event():
    event, now = _cont_event(direction="bullish", age_hours=9)
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    assert not setup["ready"]
    assert setup["gates"]["fresh"] is False


def test_continuation_blocked_by_news():
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup(
        "up", event, _cont_candles(), 74400.0, now, news_blocked=True)
    assert not setup["ready"]
    assert setup["gates"]["news_clear"] is False


def test_continuation_stays_at_default_risk_when_stop_is_tight():
    # 73500 stop / 74400 entry is ~1.2% away — 2% risk already clears
    # Binance's $100 minimum, so no bump is needed.
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    assert setup["risk_pct_used"] == m.RISK_PCT


def test_continuation_skips_a_stop_too_wide_for_two_percent():
    # A much wider breakout candle (low far below entry, like the real
    # 2026-08-19 BTC candle) pushes 2%-of-$200 below Binance's $100 minimum.
    # Until 2026-10-21 the gate sized up to clear it (the 2026-08-29 call);
    # "2% strict" passed its pre-registered test on the never-used 2019-2020
    # window (Docs/05), so the setup is now skipped. The risk it WOULD have
    # needed is still reported, so the log says why.
    event, now = _cont_event(direction="bullish")
    candles = _cont_candles(breakout_low=70000.0)
    setup = m.evaluate_trend_continuation_setup("up", event, candles, 74400.0, now)
    assert not setup["ready"]
    assert setup["gates"]["risk_ok"] is False
    assert all(v for k, v in setup["gates"].items() if k != "risk_ok")
    stop_dist_pct = (74400.0 - 70000.0) / 74400.0 * 100
    expected = round(risk.MIN_NOTIONAL_USD * stop_dist_pct / m.CAPITAL, 3)
    assert setup["risk_pct_used"] == expected > m.RISK_PCT


def test_continuation_within_two_percent_still_fires():
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    assert setup["ready"] and setup["gates"]["risk_ok"] is True
    assert setup["risk_pct_used"] == m.RISK_PCT


def test_continuation_rejects_when_breakout_candle_no_longer_validates_the_stop():
    # If price has already traded back through the breakout candle's own low
    # by the time this runs, "stop below that low" no longer makes sense.
    event, now = _cont_event(direction="bullish")
    candles = _cont_candles()
    setup = m.evaluate_trend_continuation_setup("up", event, candles, 73000.0, now)
    assert not setup["ready"]
    assert setup["gates"]["stop_valid"] is False


def test_continuation_alert_carries_the_numbers_that_matter():
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    msg = m.format_continuation_alert("BTCUSDT", setup, now)
    for expected in ("CONTINUATION SETUP", "BTCUSDT", "LONG", "Entry", "Stop",
                      "ORDER", "Qty", "Targets", "breakeven", "NOT a recommendation"):
        assert expected in msg


def test_paper_trade_tags_its_mode():
    event, now = _cont_event(direction="bullish")
    setup = m.evaluate_trend_continuation_setup("up", event, _cont_candles(), 74400.0, now)
    t = m.record_paper_trade("BTCUSDT", setup, now, mode="continuation")
    assert t["mode"] == "continuation"
    assert t["risk_pct_used"] == setup["risk_pct_used"]


def test_paper_trade_defaults_to_reversal_mode():
    t = _paper()
    assert t["mode"] == "reversal"
