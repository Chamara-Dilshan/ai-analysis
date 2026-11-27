"""
2026-11-27 batch: /positions, /alert price alerts, /month, /chart, the
settings file, and the security-audit fixes (NaN prices, unwatched coins,
sender check, atomic journal writes, corrupt-file quarantine).
"""
import json
import tomllib
from datetime import datetime, timedelta, timezone

import pytest

import bot
import config
import scorecard as sc
import standalone_monitor as m

NOW = datetime(2026, 11, 27, 9, 0, tzinfo=timezone.utc)


@pytest.fixture
def files(tmp_path, monkeypatch):
    for name, fname in (("STATE_PATH", "monitor_state.json"), ("POSITIONS_PATH", "positions.json"),
                        ("PAPER_PATH", "paper_trades.json"), ("REAL_PATH", "real_trades.json"),
                        ("PRICE_ALERTS_PATH", "price_alerts.json"),
                        ("LOG_PATH", "monitor_log.txt"), ("LOCK_PATH", "monitor.lock")):
        monkeypatch.setattr(m, name, tmp_path / fname)

    def write(name, data):
        (tmp_path / name).write_text(json.dumps(data))

    def read(name):
        p = tmp_path / name
        return json.loads(p.read_text()) if p.exists() else None
    return write, read, tmp_path


def _prices(monkeypatch, table):
    monkeypatch.setattr(bot, "live_prices", lambda syms: {s: table[s] for s in syms if s in table})


# --------------------------------------------------------------------------- #
# /positions
# --------------------------------------------------------------------------- #
def test_positions_shows_live_profit_and_time_stop(files, monkeypatch):
    write, _, _ = files
    write("real_trades.json", [{"symbol": "BTCUSDT", "direction": "short", "mode": "reversal",
                                "entry": 60000.0, "stop": 61000.0, "risk_pct": 2,
                                "opened": (NOW - timedelta(hours=3)).isoformat(), "status": "open"}])
    _prices(monkeypatch, {"BTCUSDT": 59500.0})
    out = bot.handle("/positions", NOW)
    assert "BTCUSDT SHORT @ 60000.0 -> 59500: +0.50R (+$2.00)" in out
    assert "time stop in 5h00m" in out and "Total open: +$2.00" in out


def test_positions_with_nothing_open(files):
    assert bot.handle("/positions", NOW).startswith("No open trades.")


# --------------------------------------------------------------------------- #
# /alert, /alerts, /unalert, and the minute check
# --------------------------------------------------------------------------- #
def test_alert_set_list_remove(files, monkeypatch):
    _, read, _ = files
    _prices(monkeypatch, {"BTCUSDT": 60000.0})
    assert bot.handle("/alert btc 62000", NOW).startswith("Alert #1 set: BTCUSDT rises to 62000")
    assert bot.handle("/alert BTC 58000", NOW).startswith("Alert #2 set: BTCUSDT falls to 58000")
    assert "#1 BTCUSDT >= 62000" in bot.handle("/alerts", NOW)
    assert bot.handle("/unalert 1", NOW) == "Removed alert #1."
    assert [a["id"] for a in read("price_alerts.json")] == [2]
    assert bot.handle("/unalert all", NOW) == "Removed all 1 price alert(s)."


def test_alert_fires_once_and_only_when_delivered(files, monkeypatch):
    write, read, _ = files
    write("price_alerts.json", [{"id": 1, "symbol": "BTCUSDT", "price": 62000.0, "direction": "above"},
                                {"id": 2, "symbol": "BTCUSDT", "price": 50000.0, "direction": "below"}])
    sent = []
    # Send fails: the alert must stay, to fire again next minute.
    assert bot.check_price_alerts(NOW, send=lambda msg: False, prices={"BTCUSDT": 62100.0}) == 0
    assert len(read("price_alerts.json")) == 2
    assert bot.check_price_alerts(NOW, send=lambda msg: sent.append(msg) or True,
                                  prices={"BTCUSDT": 62100.0}) == 1
    assert sent[0].startswith("PRICE ALERT — BTCUSDT reached 62000 (now 62100)")
    assert [a["id"] for a in read("price_alerts.json")] == [2]


# --------------------------------------------------------------------------- #
# /month and the 1st-of-month report
# --------------------------------------------------------------------------- #
def test_monthly_report_counts_the_month_by_close_date():
    paper = [{"symbol": "BTCUSDT", "mode": "reversal", "status": "win", "r": 1.93, "risk_pct_used": 2,
              "closed": "2026-11-25T15:07:00+00:00"},
             {"symbol": "ETHUSDT", "mode": "continuation", "status": "loss", "r": -1.06, "risk_pct_used": 2,
              "closed": "2026-11-18T10:07:00+00:00"},
             {"symbol": "BNBUSDT", "mode": "reversal", "status": "loss", "r": -0.2, "risk_pct_used": 2,
              "closed": "2026-11-20T10:07:00+00:00", "exit_reason": "time_stop"},
             {"symbol": "SOLUSDT", "mode": "reversal", "status": "win", "r": 2.0, "risk_pct_used": 2,
              "closed": "2026-10-31T10:07:00+00:00"}]
    out = sc.monthly_report(paper, [], 2026, 11)
    assert out.startswith("MONTHLY REPORT - November 2026")
    assert "System (paper): 3 trades, 1 wins (33%), +0.67R (+$2.68)." in out
    assert "Best: BTC +1.93R" in out and "worst: ETH -1.06R" in out
    assert "Time stops: 1 reversal trade(s) closed at 8h." in out
    assert "You (real, before fees): no closed trades." in out


def test_month_command_parses_its_argument(files):
    assert bot.handle("/month 2026-10", NOW).startswith("MONTHLY REPORT - October 2026")
    assert bot.handle("/month garbage", NOW).startswith("Usage: /month")


# --------------------------------------------------------------------------- #
# /chart
# --------------------------------------------------------------------------- #
def test_chart_image_renders():
    import chart
    candles = [{"open_time": f"2026-11-{1 + i // 6:02d}T{(i % 6) * 4:02d}:00:00+00:00",
                "open": 100 + i, "high": 102 + i, "low": 99 + i, "close": 101 + i} for i in range(60)]
    read = {"price": 160.0, "demand": {"bottom": 120, "top": 125}, "supply": {"bottom": 170, "top": 175},
            "trend_1d": "up", "trend_4h": "up", "trend_1h": "down"}
    png = chart._draw("BTCUSDT", candles, read, {"direction": "long", "entry": 150, "stop": 140})
    assert png[:8] == b"\x89PNG\r\n\x1a\n" and len(png) > 10_000


def test_chart_command_sends_a_photo(files, monkeypatch):
    import chart
    monkeypatch.setattr(chart, "build_chart", lambda sym, positions: b"PNG")
    photos = []
    monkeypatch.setattr(m, "send_photo", lambda name, content, caption="": photos.append(name) or True)
    assert bot.handle("/chart eth", NOW) == "Chart sent above."
    assert photos[0].startswith("ETHUSDT-")
    # No coin given: BTC, not a usage error.
    assert bot.handle("/chart", NOW) == "Chart sent above."
    assert photos[1].startswith("BTCUSDT-")
    assert bot.handle("/chart btc eth", NOW).startswith("Usage: /chart BTC")


# --------------------------------------------------------------------------- #
# settings file
# --------------------------------------------------------------------------- #
def test_example_config_matches_the_defaults():
    with open(config.HERE / "config.example.toml", "rb") as f:
        ex = tomllib.load(f)
    assert ex["account"] == {"capital": config.CAPITAL, "risk_pct": config.RISK_PCT,
                             "leverage": config.LEVERAGE}
    assert ex["coins"]["reversal"] == config.REVERSAL_SYMBOLS
    assert ex["coins"]["continuation"] == config.CONTINUATION_SYMBOLS
    assert ex["risk"]["max_open_positions"] == config.MAX_OPEN_POSITIONS
    assert ex["schedule"]["heartbeat_hour_utc"] == config.HEARTBEAT_HOUR_UTC


def test_bad_settings_fail_loudly(monkeypatch):
    monkeypatch.setattr(config, "_CFG", {"account": {"capital": "lots"}})
    with pytest.raises(ValueError):
        config.get("account", "capital", 200)
    with pytest.raises(ValueError):
        config._between("account", "risk_pct", 3, 0.1, 2)          # above the 2% cap
    monkeypatch.setattr(config, "_CFG", {"coins": {"reversal": ["BTC/USDT"]}})
    with pytest.raises(ValueError):
        config._symbols("reversal", ["BTCUSDT"])


# --------------------------------------------------------------------------- #
# security-audit fixes
# --------------------------------------------------------------------------- #
def test_nan_and_infinite_prices_are_rejected(files):
    for bad in ("nan", "inf", "-inf", "1e308", "0", "-5"):
        assert "Couldn't read that" in bot.handle(f"/closed ETH {bad}", NOW), bad


def test_symbols_must_be_plain(files):
    assert bot.handle("/alert ../../etc 5", NOW).startswith("Couldn't read that")
    with pytest.raises(ValueError):
        bot.symbol_of("BTC;rm -rf /")


def test_a_coin_the_monitor_does_not_watch_is_refused(files):
    _, read, _ = files
    out = bot.handle("/took DOGE long 0.1 0.09", NOW)
    assert "isn't one of the coins the monitor watches" in out
    assert read("real_trades.json") is None and read("positions.json") is None


def test_journal_writes_are_atomic(files):
    _, read, tmp = files
    m.save_paper([{"a": 1}])
    assert read("paper_trades.json") == [{"a": 1}]
    assert not list(tmp.glob("*.tmp"))


def test_a_corrupt_journal_is_kept_aside_and_stops_the_run(files):
    write, _, tmp = files
    (tmp / "paper_trades.json").write_text('[{"half": ')
    with pytest.raises(RuntimeError):
        m.load_paper()
    assert list(tmp.glob("paper_trades.json.corrupt-*"))
    assert not (tmp / "paper_trades.json").exists()


def test_corrupt_state_is_not_fatal(files):
    _, _, tmp = files
    (tmp / "monitor_state.json").write_text("{oops")
    assert m.load_state() == {}
