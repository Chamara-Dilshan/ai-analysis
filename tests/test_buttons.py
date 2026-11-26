"""
One-tap buttons: setup alerts carry [✅ I took it] [❌ Skipped], stop/target
exits carry [📝 Log exit]. The monitor attaches them, bot.handle_button
answers the taps, and the scorecard counts taken / skipped / no answer.
"""
import json
from datetime import datetime, timedelta, timezone

import pytest

import bot
import scorecard as sc
import standalone_monitor as m
from test_capped_dedup import NOW as RUN_NOW, _run

NOW = datetime(2026, 11, 25, 7, 7, tzinfo=timezone.utc)


@pytest.fixture
def files(tmp_path, monkeypatch):
    for name, fname in (("STATE_PATH", "monitor_state.json"), ("POSITIONS_PATH", "positions.json"),
                        ("PAPER_PATH", "paper_trades.json"), ("REAL_PATH", "real_trades.json"),
                        ("LOG_PATH", "monitor_log.txt"), ("LOCK_PATH", "monitor.lock")):
        monkeypatch.setattr(m, name, tmp_path / fname)

    def write(name, data):
        (tmp_path / name).write_text(json.dumps(data))

    def read(name):
        p = tmp_path / name
        return json.loads(p.read_text()) if p.exists() else None
    return write, read


def _alert(status="open", opened=NOW):
    return {"symbol": "BTCUSDT", "mode": "reversal", "direction": "short",
            "entry": 59300.7, "stop": 60145.19, "target": 57611.72,
            "risk_pct_used": 2.0, "opened": opened.isoformat(), "status": status}


def _ref(opened=NOW):
    return f"BTCUSDT|{int(opened.timestamp())}"


# --------------------------------------------------------------------------- #
# the monitor attaches the buttons
# --------------------------------------------------------------------------- #
def test_a_setup_alert_is_sent_with_took_and_skipped_buttons(monkeypatch, tmp_path):
    out = _run(monkeypatch, tmp_path, state={}, paper=[])
    i = next(i for i, s in enumerate(out["sent"]) if s.startswith("SETUP READY"))
    (took, skip), = out["buttons"][i]
    ref = f"ETHUSDT|{int(RUN_NOW.timestamp())}"
    assert took == ("✅ I took it", f"t|{ref}") and skip == ("❌ Skipped", f"s|{ref}")
    assert len(f"t|{ref}".encode()) <= 64                 # Telegram's callback_data limit


def test_a_stop_hit_on_a_real_position_offers_one_tap_exit(monkeypatch, tmp_path):
    pos = {"symbol": "ETHUSDT", "direction": "short", "entry": 2500.0, "stop": 2530.0,
           "mode": "reversal", "opened": (RUN_NOW - timedelta(hours=5)).isoformat()}
    out = _run(monkeypatch, tmp_path, state={}, paper=[], positions=[pos], mode="quiet")
    i = next(i for i, s in enumerate(out["sent"]) if s.startswith("STOP HIT"))
    assert out["buttons"][i] == [[("📝 Log exit at 2530.0", "x|ETHUSDT|2530.0")]]


def test_send_telegram_puts_buttons_in_reply_markup(monkeypatch):
    sent = []

    class _Resp:
        status_code = 200
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setattr(m.httpx, "post", lambda url, json=None, timeout=None: sent.append(json) or _Resp())
    assert m.send_telegram("SETUP READY — BTCUSDT SHORT", [[("✅ I took it", "t|X|1")]])
    assert sent[0]["reply_markup"] == {"inline_keyboard": [[{"text": "✅ I took it", "callback_data": "t|X|1"}]]}
    assert m.send_telegram("plain")
    assert "reply_markup" not in sent[1]


# --------------------------------------------------------------------------- #
# the bot answers the taps
# --------------------------------------------------------------------------- #
def test_took_logs_the_real_trade_and_marks_the_alert(files):
    write, read = files
    write("paper_trades.json", [_alert()])
    reply, label = bot.handle_button(f"t|{_ref()}", NOW)
    assert reply.startswith("Logged: BTCUSDT SHORT @ 59300.7") and label == "✅ Took it"
    assert "/fill BTC" in reply
    assert read("paper_trades.json")[0]["decision"] == "taken"
    assert read("real_trades.json")[0]["alert_entry"] == 59300.7
    assert read("positions.json")[0]["stop"] == 60145.19       # now managed hourly


def test_a_second_tap_changes_nothing(files):
    write, read = files
    write("paper_trades.json", [_alert()])
    bot.handle_button(f"t|{_ref()}", NOW)
    reply, label = bot.handle_button(f"s|{_ref()}", NOW)
    assert reply == "Already recorded as taken." and label is None
    assert len(read("real_trades.json")) == 1


def test_skipped_is_recorded_without_a_real_trade(files):
    write, read = files
    write("paper_trades.json", [_alert()])
    reply, label = bot.handle_button(f"s|{_ref()}", NOW)
    assert label == "❌ Skipped"
    assert read("paper_trades.json")[0]["decision"] == "skipped"
    assert read("real_trades.json") is None


def test_took_on_an_alert_that_already_closed_explains_instead(files):
    write, read = files
    write("paper_trades.json", [_alert(status="win")])
    reply, label = bot.handle_button(f"t|{_ref()}", NOW)
    assert "already closed" in reply and label is None
    assert read("real_trades.json") is None


def test_log_exit_button_closes_the_real_trade(files):
    write, read = files
    write("paper_trades.json", [_alert()])
    bot.handle_button(f"t|{_ref()}", NOW)
    reply, label = bot.handle_button("x|BTCUSDT|57611.72", NOW + timedelta(hours=8))
    assert reply.startswith("Closed:") and label == "📝 Exit logged"
    assert read("real_trades.json")[0]["r"] == pytest.approx(2.0, abs=0.01)


def test_unknown_or_stale_buttons_are_harmless(files):
    assert bot.handle_button("garbage", NOW) == ("That button has expired.", None)
    assert bot.handle_button(f"t|{_ref(NOW - timedelta(days=9))}", NOW)[0] == \
        "That alert is no longer in the journal."


def test_fill_corrects_the_entry_of_an_open_trade(files):
    write, read = files
    write("paper_trades.json", [_alert()])
    bot.handle_button(f"t|{_ref()}", NOW)
    assert bot.handle("/fill BTC 59250", NOW).startswith("Entry corrected: BTCUSDT 59300.7 -> 59250.0")
    assert read("real_trades.json")[0]["entry"] == 59250.0
    assert read("positions.json")[0]["entry"] == 59250.0
    assert "past the stop" in bot.handle("/fill BTC 60500", NOW)


def test_taps_from_another_chat_are_ignored(files, monkeypatch):
    calls = []
    monkeypatch.setattr(bot, "_api", lambda token, method, **k: calls.append(method))
    monkeypatch.setattr(bot, "handle_button", lambda *a: pytest.fail("must not handle"))
    bot._on_button("tok", "111", {"id": "q", "data": "t|BTCUSDT|1",
                                  "from": {"id": 999}, "message": {"chat": {"id": 999}}})
    assert calls == ["answerCallbackQuery"]


# --------------------------------------------------------------------------- #
# the scorecard counts the answers
# --------------------------------------------------------------------------- #
def test_scorecard_separates_tapped_skips_from_no_answer():
    paper = [dict(_alert(status="win"), r=1.9, decision="taken", closed="2026-11-25T15:00:00+00:00"),
             dict(_alert(status="loss"), r=-1.0, decision="skipped", closed="2026-11-25T16:00:00+00:00"),
             dict(_alert(status="loss"), r=-1.0, closed="2026-11-25T17:00:00+00:00")]
    msg = sc.weekly_scorecard(paper, [], 0.0, NOW + timedelta(days=1), sequences=[[1, -1] * 20])
    assert "Alerts you took: 1 (+1.90R avg). Skipped: 2 (-1.00R avg; 1 tapped Skipped, 1 no answer)." in msg


def test_ping_button_touches_nothing(files):
    _, read = files
    assert bot.handle_button("ping", NOW) == ("Buttons work - taps reach the bot.", "✅ Buttons work")
    assert read("paper_trades.json") is None and read("real_trades.json") is None
