"""
Telegram icons (alerts.decorate): each kind of message gets its own icon so
it can be told apart at a glance. They are added only as a message leaves
(send_telegram), so /pause, dedup and the log keep matching plain text.
"""
import json
from datetime import datetime, timezone

import alerts
import standalone_monitor as m

NOW = datetime(2026, 11, 25, 7, 7, tzinfo=timezone.utc)

SETUP = """SETUP READY — BTCUSDT SHORT
All gates passed (London kill zone).

ORDER - SELL / SHORT BTCUSDT
Qty 0.004  (~$237)
Stop-market 60145.19
Take-profit 57611.72 on the FULL qty
Risk if stopped: $3.38

Manage: breakeven stop at 58456.21 (1R), then take the FULL position off at 1:2.
Math only, NOT a recommendation. You decide.
UTC 07:07 | SL 12:37 (UTC+5:30) | next 4H close ~52 min
Took it? Reply /took BTCUSDT"""


def test_every_kind_of_message_gets_its_own_icon():
    cases = {
        "SETUP READY — BTCUSDT SHORT": "🎯 SETUP READY — BTCUSDT 🔴 SHORT",
        "CONTINUATION SETUP — BNBUSDT LONG": "⚡ CONTINUATION SETUP — BNBUSDT 🟢 LONG",
        "HEADS UP — BNBUSDT short zone reached": "👀 HEADS UP — BNBUSDT 🔴 short zone reached",
        "STOP HIT — ETHUSDT LONG": "❌ STOP HIT — ETHUSDT 🟢 LONG",
        "MOVE STOP TO BREAKEVEN — ETHUSDT LONG": "🛡️ MOVE STOP TO BREAKEVEN — ETHUSDT 🟢 LONG",
        "MOVE STOP — ETHUSDT LONG": "📍 MOVE STOP — ETHUSDT 🟢 LONG",
        "1:2 TARGET REACHED — ETHUSDT SHORT": "💰 1:2 TARGET REACHED — ETHUSDT 🔴 SHORT",
        "OPPOSING SIGNAL — ETHUSDT SHORT": "🔄 OPPOSING SIGNAL — ETHUSDT 🔴 SHORT",
        "DRAWDOWN STOP — paper record is $101.00": "⛔ DRAWDOWN STOP — paper record is $101.00",
        "DRAWDOWN REVIEW — paper record is $61.00": "⚠️ DRAWDOWN REVIEW — paper record is $61.00",
        "MONITOR PROBLEM — 3 consecutive degraded runs.": "🚨 MONITOR PROBLEM — 3 consecutive degraded runs.",
        "Daily check-in — monitor is alive (all good).": "💓 Daily check-in — monitor is alive (all good).",
        "WEEKLY SCORECARD - 26 Nov 2026": "📊 WEEKLY SCORECARD - 26 Nov 2026",
    }
    for plain, iconned in cases.items():
        assert alerts.decorate(plain) == iconned


def test_order_block_footer_and_hints_are_iconned():
    out = alerts.decorate(SETUP).split("\n")
    assert "📝 ORDER - SELL / SHORT BTCUSDT" in out
    assert "🛑 Stop-market 60145.19" in out
    assert "🎯 Take-profit 57611.72 on the FULL qty" in out
    assert "💵 Risk if stopped: $3.38" in out
    assert "👉 Took it? Reply /took BTCUSDT" in out
    assert "🕒 UTC 07:07 · 🇱🇰 SL 12:37 · ⏳ next 4H close ~52 min" in out
    assert out[-3].startswith("ℹ️ Math only")


def test_heartbeat_trends_become_arrows():
    line = "BTCUSDT $60613.8 — 1D down/4H down/1H up, zone 58899.0-59774.5"
    assert alerts.decorate("Daily check-in — x\n" + line).split("\n")[1] == \
        "BTCUSDT $60613.8 — 1D 🔻/4H 🔻/1H 🔺, zone 58899.0-59774.5"


def test_scorecard_verdict_icon_follows_the_verdict():
    for verdict, icon in (("Verdict: on track - inside", "✅"),
                          ("Verdict: below the usual range, but 20 trades", "⚠️"),
                          ("Verdict: BELOW the backtests' worst 5%.", "⛔"),
                          ("Verdict: above the usual range", "📈")):
        assert alerts.decorate("WEEKLY SCORECARD - x\n" + verdict).split("\n")[1] == f"{icon} {verdict}"


def test_decorating_twice_changes_nothing():
    once = alerts.decorate(SETUP)
    assert alerts.decorate(once) == once


def test_unknown_text_passes_through():
    assert alerts.decorate("Logged: something") == "Logged: something"


def test_send_telegram_sends_the_iconned_text_but_pause_matches_plain(monkeypatch):
    sent = []

    class _Resp:
        status_code = 200

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "x")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "1")
    monkeypatch.setattr(m.httpx, "post", lambda url, json=None, timeout=None: sent.append(json) or _Resp())
    assert m.send_telegram("SETUP READY — BTCUSDT SHORT")
    assert sent[0]["text"] == "🎯 SETUP READY — BTCUSDT 🔴 SHORT"
    # /pause keeps working because it filters the plain text, before icons.
    assert "SETUP READY — BTCUSDT SHORT".startswith(m.SETUP_ALERT_PREFIXES)
    json.dumps(sent[0])                                      # still valid JSON payload
