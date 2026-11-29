"""
Two-way Telegram bot for the monitor. Runs as a long-lived service next to
the hourly cron (see trading-bot.service) and answers the one chat id in
monitor.env; every other sender is ignored.

    /status                     monitor health, open trades, records, drawdown
    /took SYM [ENTRY]           log the alerted setup on SYM as a real trade
    /took SYM long|short ENTRY STOP [reversal|continuation]   log any trade
    /fill SYM PRICE             correct a trade's entry to the real fill
    /closed SYM PRICE           log your exit (average if you scaled out); with
                                nothing open, corrects the last exit (3 days)
    /scorecard                  the weekly scorecard, on demand
    /dashboard                  charts of both records, sent as an HTML file
    /pause [HOURS]              hold back setup alerts (default 24h)
    /resume                     turn setup alerts back on
    /help

Setup alerts carry [✅ I took it] [❌ Skipped] buttons and stop/target exits
a [📝 Log exit] button (handle_button): one tap does what the commands do.

Why it exists: the paper journal records every setup the system fires, but
nothing recorded the trades actually taken - so nobody could see whether
real fills, entries and exits match the alerts. real_trades.json is that
record. /took also starts the hourly breakeven / trail / stop management for
the position, exactly as `standalone_monitor.py add` does.
"""
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

import httpx

import scorecard
import standalone_monitor as mon

BOT_STATE_PATH = mon.config.DATA_DIR / "bot_state.json"
STALE_RUN = timedelta(hours=2)      # cron runs hourly; two missed is a problem

HELP = (
    "Commands:\n"
    "/status - monitor health, open trades, records\n"
    "/took ETH - log the alerted ETH setup as a real trade\n"
    "/took ETH 2531.5 - same, at your actual fill price\n"
    "/took ETH short 2531.5 2576.4 - log a trade with no alert\n"
    "/fill ETH 2531.5 - correct a trade's entry to your real fill\n"
    "/closed ETH 2463 - log your exit (average if you scaled out), or fix the last one\n"
    "/scorecard - the weekly scorecard, now\n"
    "/dashboard - charts of both records, as a file\n"
    "/positions - your open trades with live profit/loss\n"
    "/chart BTC - chart image with zones and your trade levels (no coin = BTC)\n"
    "/alert BTC 62000 - tell me when BTC reaches 62000\n"
    "/alerts - list price alerts;  /unalert 3 or /unalert all\n"
    "/month - this month's report (/month 2026-10 for another)\n"
    "/pause 12 - hold back setup alerts for 12h (default 24h)\n"
    "/resume - setup alerts back on\n\n"
    "Stop, breakeven, trail and drawdown messages are never paused."
)

COMMANDS = [("status", "Monitor health, open trades, records"),
            ("took", "Log a trade you took: /took ETH [fill price]"),
            ("fill", "Correct a trade's entry: /fill ETH 2531.5"),
            ("closed", "Log your exit: /closed ETH 2463"),
            ("scorecard", "Live record vs backtests, fills, skipped alerts"),
            ("dashboard", "Charts of both records, as a file"),
            ("positions", "Your open trades with live profit/loss"),
            ("chart", "Chart with zones and trade levels: /chart BTC"),
            ("alert", "Price alert: /alert BTC 62000"),
            ("alerts", "List price alerts"),
            ("unalert", "Remove a price alert: /unalert 3 or all"),
            ("month", "Monthly report: /month [YYYY-MM]"),
            ("pause", "Hold back setup alerts: /pause [hours]"),
            ("resume", "Turn setup alerts back on"),
            ("help", "List commands")]


# --------------------------------------------------------------------------- #
# the real-trade journal
# --------------------------------------------------------------------------- #
def real_summary(trades: list) -> str:
    done = [t for t in trades if t.get("status") in ("win", "loss")]
    open_n = sum(1 for t in trades if t.get("status") == "open")
    if not done:
        return f"Real record: no closed trades yet ({open_n} open)."
    wins = sum(1 for t in done if t["status"] == "win")
    total_r = sum(t["r"] for t in done)
    total_usd = sum(t["usd"] for t in done)
    money = f"{'+' if total_usd >= 0 else '-'}${abs(total_usd):.2f}"
    return (f"Real record: {len(done)} closed, {wins} wins "
            f"({100 * wins / len(done):.0f}%), {total_r:+.2f}R ({money} before "
            f"fees). {open_n} open.")


# --------------------------------------------------------------------------- #
# parsing
# --------------------------------------------------------------------------- #
_SYMBOL = re.compile(r"^[A-Z0-9]{2,15}USDT$")


def symbol_of(raw: str) -> str:
    """BTC / btc / BTCUSDT -> BTCUSDT. Anything that is not a plain symbol is
    rejected (ValueError), so it can never reach a URL, a file or a message
    as anything but letters and digits."""
    sym = raw.upper().strip()
    sym = sym if sym.endswith("USDT") else sym + "USDT"
    if not _SYMBOL.match(sym):
        raise ValueError(f"not a symbol: {raw!r}")
    return sym


def live_prices(symbols) -> dict:
    """Last price for each symbol from Binance futures, in one request."""
    resp = httpx.get(f"{mon.server.BINANCE_BASE_URL}/fapi/v1/ticker/price", timeout=15)
    resp.raise_for_status()
    wanted = set(symbols)
    return {row["symbol"]: float(row["price"]) for row in resp.json() if row["symbol"] in wanted}


def price_of(raw: str) -> float:
    value = float(raw.replace(",", "").replace("$", ""))
    if not math.isfinite(value) or value <= 0 or value > 1e9:
        raise ValueError
    return value


def _levels(direction: str, entry: float, stop: float) -> str:
    dist = abs(entry - stop)
    sign = 1 if direction == "long" else -1
    return (f"Breakeven alert at {round(entry + sign * dist, 4)} (1R), "
            f"1:2 at {round(entry + sign * 2 * dist, 4)}.")


# --------------------------------------------------------------------------- #
# commands - each runs under mon.state_lock(), so the hourly run never
# overwrites what a command just wrote, or the reverse
# --------------------------------------------------------------------------- #
def cmd_status(now: datetime) -> str:
    state = mon.load_state()
    out = []

    last = state.get("last_run")
    if last:
        age = now - datetime.fromisoformat(last)
        mins = int(age.total_seconds() // 60)
        health = "healthy"
        if state.get("consecutive_failures"):
            health = f"WARNING: {state['consecutive_failures']} degraded run(s) in a row"
        if age > STALE_RUN:
            health = f"WARNING: no completed run for {mins // 60}h - check the VM"
        out.append(f"Monitor: last run {mins} min ago - {health}.")
    else:
        out.append("Monitor: no completed run recorded yet.")

    until = mon.paused_until(state, now)
    out.append(f"Setup alerts: PAUSED until {until.strftime('%m-%d %H:%M')} UTC."
               if until else "Setup alerts: on.")

    real = mon.load_real()
    open_real = [t for t in real if t.get("status") == "open"]
    tracked = {p["symbol"]: p for p in mon.load_positions() if not p.get("closed")}
    if open_real:
        out.append("\nYour open trades:")
        for t in open_real:
            p = tracked.get(t["symbol"])
            if p is None:
                note = "monitor saw it exit - log it with /closed"
            else:
                flags = [n for k, n in (("breakeven_done", "at breakeven"),
                                        ("partial_done", "half taken"))
                         if p.get(k)]
                stop = p.get("trail_stop") or (p["entry"] if p.get("breakeven_done") else p["stop"])
                note = f"stop {stop}" + (f", {', '.join(flags)}" if flags else "")
            out.append(f"- {t['symbol']} {t['direction'].upper()} @ {t['entry']} ({note})")
    else:
        out.append("\nYour open trades: none.")

    paper = mon.load_paper()
    _, dd = mon.paper_drawdown(paper)
    out.append("\n" + mon.paper_summary(paper))
    out.append(f"Drawdown: ${-dd:.2f} below the high (review at "
               f"${mon.DRAWDOWN_REVIEW_USD:.0f}, stop at ${mon.DRAWDOWN_STOP_USD:.0f}).")
    out.append(real_summary(real))
    return "\n".join(out)


def _latest_open_paper(sym: str):
    opens = [t for t in mon.load_paper()
             if t.get("symbol") == sym and t.get("status") == "open"]
    return max(opens, key=lambda t: t.get("opened", ""), default=None)


def cmd_took(args: list, now: datetime) -> str:
    if not args:
        return "Which symbol? e.g. /took ETH  or  /took ETH 2531.5"
    sym = symbol_of(args[0])

    if len(args) in (4, 5):
        direction = args[1].lower()
        if direction not in ("long", "short"):
            return "Direction must be long or short."
        entry, stop = price_of(args[2]), price_of(args[3])
        mode = args[4].lower() if len(args) == 5 else "reversal"
        if mode not in ("reversal", "continuation"):
            return "Mode must be reversal or continuation."
        alert_entry, risk_pct, source = None, mon.RISK_PCT, "manual"
    elif len(args) in (1, 2):
        alert = _latest_open_paper(sym)
        if alert is None:
            return (f"No open alert on {sym} to match. Log it by hand:\n"
                    f"/took {sym.replace('USDT', '')} long|short ENTRY STOP")
        direction, stop = alert["direction"], alert["stop"]
        mode = alert.get("mode", "reversal")
        alert_entry = alert["entry"]
        entry = price_of(args[1]) if len(args) == 2 else alert_entry
        risk_pct, source = alert.get("risk_pct_used", mon.RISK_PCT), "alert"
    else:
        return HELP

    return _log_trade(sym, direction, entry, stop, mode, alert_entry, risk_pct, source, now)


def _log_trade(sym, direction, entry, stop, mode, alert_entry, risk_pct, source, now):
    """Record a real trade and start managing it. Shared by /took and the
    'I took it' button. Returns the reply; refusals start with a non-'Logged' word."""
    if (direction == "long" and stop >= entry) or (direction == "short" and stop <= entry):
        return (f"Entry {entry} is on the wrong side of the stop {stop} for a "
                f"{direction} - price has already passed the stop. Not logged.")

    if sym not in mon.SYMBOLS:
        return (f"{sym} isn't one of the coins the monitor watches "
                f"({', '.join(s.replace('USDT', '') for s in mon.SYMBOLS)}), so it could not "
                f"send stop or target messages for it. Not logged.")

    real = mon.load_real()
    if any(t["symbol"] == sym and t.get("status") == "open" for t in real):
        return f"You already have an open {sym} trade logged. Close it first: /closed {sym.replace('USDT', '')} PRICE"
    positions = mon.load_positions()
    if any(p["symbol"] == sym and not p.get("closed") for p in positions):
        return f"{sym} is already being tracked. Close it first: /closed {sym.replace('USDT', '')} PRICE"

    opened = now.isoformat()
    positions.append({"symbol": sym, "direction": direction, "entry": entry,
                      "stop": stop, "mode": mode, "opened": opened})
    real.append({"symbol": sym, "direction": direction, "mode": mode,
                 "entry": entry, "alert_entry": alert_entry, "stop": stop,
                 "risk_pct": risk_pct, "source": source, "opened": opened,
                 "status": "open"})
    mon.save_positions(positions)
    mon.save_real(real)

    slip = ""
    if alert_entry is not None and entry != alert_entry:
        worse = (entry > alert_entry) if direction == "long" else (entry < alert_entry)
        slip = (f"\nFill vs alert: {entry} vs {alert_entry} "
                f"({'worse' if worse else 'better'} by {abs(entry - alert_entry):.4g}).")
    risk_usd = mon.CAPITAL * risk_pct / 100
    return (f"Logged: {sym} {direction.upper()} @ {entry}, stop {stop} "
            f"({mode}, risk ${risk_usd:.2f} at {risk_pct:g}%).{slip}\n"
            f"{_levels(direction, entry, stop)}\n"
            f"I'll message breakeven, trail and stop moves every hour.\n"
            f"When you exit: /closed {sym.replace('USDT', '')} PRICE")


SL_OFFSET = timedelta(hours=5, minutes=30)
CORRECTABLE_FOR = timedelta(days=3)   # how long a closed trade's prices can still be fixed


def _when(iso: str) -> str:
    """'29 Nov 14:07 UTC / 19:37 SL' for a journal timestamp."""
    try:
        t = datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return "earlier"
    return f"{t:%d %b %H:%M} UTC / {(t + SL_OFFSET):%H:%M} SL"


def _score(t: dict) -> None:
    """Set r / usd / status of a closed real trade from its entry, stop and
    exit. Before fees, like everything in the real journal."""
    long = t["direction"] == "long"
    risk_dist = abs(t["entry"] - t["stop"])
    r = ((t["exit"] - t["entry"]) if long else (t["entry"] - t["exit"])) / risk_dist
    usd = r * mon.CAPITAL * t["risk_pct"] / 100
    t.update(status="win" if r > 0 else "loss", r=round(r, 3), usd=round(usd, 2))


def _recent_closed(real: list, sym: str, now: datetime):
    """The latest closed real trade on `sym`, if it closed recently enough to
    still be corrected with /fill or /closed."""
    done = [t for t in real if t["symbol"] == sym and t.get("status") in ("win", "loss")]
    t = max(done, key=lambda x: x.get("closed", ""), default=None)
    try:
        if t and now - datetime.fromisoformat(t["closed"]) <= CORRECTABLE_FOR:
            return t
    except (KeyError, TypeError, ValueError):
        pass
    return None


def _log_closed_alert(sym: str, alert: dict):
    """'I took it' tapped after the alert's trade had already closed. Record
    the real trade as taken and closed at the paper record's exit (its R is
    net of the estimated fee; the real journal is before fees, so add it
    back). None if the paper trade lacks what that needs."""
    risk = abs(alert["entry"] - alert["stop"])
    if risk <= 0 or alert.get("r") is None or not alert.get("closed"):
        return None
    real = mon.load_real()
    if any(t["symbol"] == sym and t.get("opened") == alert.get("opened") for t in real):
        return f"That {sym} trade is already in your real journal."
    gross_r = alert["r"] + (alert.get("fee_pct") or 0) / 100
    long = alert["direction"] == "long"
    exit_px = alert["entry"] + gross_r * risk if long else alert["entry"] - gross_r * risk
    t = {"symbol": sym, "direction": alert["direction"], "mode": alert.get("mode", "reversal"),
         "entry": alert["entry"], "alert_entry": alert["entry"], "stop": alert["stop"],
         "risk_pct": alert.get("risk_pct_used", mon.RISK_PCT), "source": "alert-late",
         "opened": alert["opened"], "exit": float(f"{exit_px:.6g}"), "closed": alert["closed"]}
    _score(t)
    real.append(t)
    mon.save_real(real)
    coin = sym.replace("USDT", "")
    money = f"{'+' if t['usd'] >= 0 else '-'}${abs(t['usd']):.2f}"
    return (f"Logged: {sym} {t['direction'].upper()} {t['entry']} -> {t['exit']} = "
            f"{t['r']:+.2f}R ({money} before fees).\n"
            f"It had already closed ({_when(alert['closed'])}) before you tapped, so it is "
            f"recorded as taken and closed, at the alert's prices.\n"
            f"Different prices? /fill {coin} YOUR_ENTRY  or  /closed {coin} YOUR_EXIT\n"
            f"{real_summary(real)}")


def cmd_closed(args: list, now: datetime, correct: bool = True) -> str:
    """Close the open real trade on a coin at your exit price. With nothing
    open, it corrects the exit of the last trade closed in the past 3 days
    (correct=False for the one-tap button, which must never overwrite an exit
    you typed)."""
    if len(args) != 2:
        return "Usage: /closed ETH 2463  (your exit price; the average if you scaled out)"
    sym, exit_price = symbol_of(args[0]), price_of(args[1])
    real = mon.load_real()
    opens = [t for t in real if t["symbol"] == sym and t.get("status") == "open"]
    if not opens:
        t = _recent_closed(real, sym, now) if correct else None
        if t is None:
            others = ", ".join(t["symbol"] for t in real if t.get("status") == "open") or "none"
            return f"No open {sym} trade logged. Open ones: {others}."
        # Already closed: this corrects its exit price.
        old = t["exit"]
        t["exit"] = exit_price
        _score(t)
        mon.save_real(real)
        money = f"{'+' if t['usd'] >= 0 else '-'}${abs(t['usd']):.2f}"
        return (f"Exit corrected: {sym} {old} -> {exit_price}. Now {t['entry']} -> {exit_price} = "
                f"{t['r']:+.2f}R ({money} before fees).\n{real_summary(real)}")
    t = max(opens, key=lambda x: x["opened"])

    t.update(exit=exit_price, closed=now.isoformat())
    _score(t)
    r, usd = t["r"], t["usd"]

    positions = mon.load_positions()
    mon.save_positions([p for p in positions if p["symbol"] != sym])
    mon.save_real(real)

    money = f"{'+' if usd >= 0 else '-'}${abs(usd):.2f}"
    return (f"Closed: {sym} {t['direction'].upper()} {t['entry']} -> {exit_price} = "
            f"{r:+.2f}R ({money} before fees).\n{real_summary(real)}")


def cmd_fill(args: list, now: datetime) -> str:
    """Correct the entry of a real trade to the actual fill, e.g. after
    tapping 'I took it' (which logs the alert's price). Works on the open
    trade, or with none open on the last one closed in the past 3 days."""
    if len(args) != 2:
        return "Usage: /fill BTC 59310  (your actual entry price)"
    sym, fill = symbol_of(args[0]), price_of(args[1])
    real = mon.load_real()
    opens = [t for t in real if t["symbol"] == sym and t.get("status") == "open"]
    t = max(opens, key=lambda x: x["opened"]) if opens else _recent_closed(real, sym, now)
    if t is None:
        return f"No open or recently closed {sym} trade logged to correct."
    if (t["direction"] == "long" and t["stop"] >= fill) or \
            (t["direction"] == "short" and t["stop"] <= fill):
        return f"A fill of {fill} is past the stop {t['stop']} - not changed."
    if not opens:
        old = t["entry"]
        t["entry"] = fill
        _score(t)
        mon.save_real(real)
        money = f"{'+' if t['usd'] >= 0 else '-'}${abs(t['usd']):.2f}"
        return (f"Entry corrected: {sym} {old} -> {fill}. Now {fill} -> {t['exit']} = "
                f"{t['r']:+.2f}R ({money} before fees).\n{real_summary(real)}")
    old = t["entry"]
    t["entry"] = fill
    positions = mon.load_positions()
    for p in positions:
        if p["symbol"] == sym and not p.get("closed"):
            p["entry"] = fill
    mon.save_real(real)
    mon.save_positions(positions)
    return (f"Entry corrected: {sym} {old} -> {fill}.\n"
            f"{_levels(t['direction'], fill, t['stop'])}")


def _paper_by_ref(sym: str, ts: str, paper: list):
    for t in paper:
        try:
            if (t.get("symbol") == sym
                    and str(int(datetime.fromisoformat(t["opened"]).timestamp())) == ts):
                return t
        except (KeyError, ValueError):
            continue
    return None


def handle_button(data: str, now: datetime = None) -> tuple:
    """Answer one tap on an alert's inline button. Returns (reply, label):
    the reply is sent as a message, the label replaces the buttons so a
    second tap cannot log the same thing twice. Never raises.

        t|SYM|ts   I took it   -> log the real trade at the alert's entry
        s|SYM|ts   Skipped     -> mark the paper trade skipped
        x|SYM|px   Log exit    -> /closed SYM px
    """
    now = now or datetime.now(timezone.utc)
    if data == "ping":
        # A harmless button for checking taps reach the bot. Touches nothing.
        return "Buttons work - taps reach the bot.", "✅ Buttons work"
    parts = (data or "").split("|")
    if len(parts) != 3 or parts[0] not in ("t", "s", "x"):
        return "That button has expired.", None
    kind, sym, arg = parts
    try:
        with mon.state_lock():
            if kind == "x":
                reply = cmd_closed([sym, arg], now, correct=False)
                return reply, ("📝 Exit logged" if reply.startswith("Closed:") else None)

            paper = mon.load_paper()
            alert = _paper_by_ref(sym, arg, paper)
            if alert is None:
                return "That alert is no longer in the journal.", None
            if alert.get("decision"):
                return f"Already recorded as {alert['decision']}.", None

            if kind == "s":
                alert["decision"] = "skipped"
                mon.save_paper(paper)
                return (f"Marked {sym} skipped. The paper record still tracks it, "
                        f"so the scorecard can compare taken vs skipped."), "❌ Skipped"

            if alert.get("status") != "open":
                # Tapped after the trade had already run to its stop or
                # target: record it as taken AND closed, at the exit the
                # paper record used, instead of refusing.
                reply = _log_closed_alert(sym, alert)
                if reply is None:
                    return (f"That {sym} alert already closed. Log it by hand: /took "
                            f"{sym.replace('USDT', '')} {alert['direction']} YOUR_ENTRY "
                            f"{alert['stop']}  then /closed {sym.replace('USDT', '')} "
                            f"YOUR_EXIT"), None
                alert["decision"] = "taken"
                mon.save_paper(paper)
                return reply, "✅ Took it"
            reply = _log_trade(sym, alert["direction"], alert["entry"], alert["stop"],
                               alert.get("mode", "reversal"), alert["entry"],
                               alert.get("risk_pct_used", mon.RISK_PCT), "alert", now)
            if not reply.startswith("Logged:"):
                return reply, None
            alert["decision"] = "taken"
            mon.save_paper(paper)
            return (reply + f"\nFilled at a different price? /fill {sym.replace('USDT', '')} "
                    "<your price>"), "✅ Took it"
    except TimeoutError:
        return "The hourly check is busy - tap again in a minute.", None
    except Exception as e:
        mon.log(f"(bot: button {kind} failed: {e!r})")
        return "Something went wrong with that button. Use /took or /closed instead.", None


def cmd_positions(now: datetime) -> str:
    """Open real trades with live profit/loss, effective stop and, for a
    reversal trade, how long until its 8-hour time stop."""
    opens = [t for t in mon.load_real() if t.get("status") == "open"]
    if not opens:
        return "No open trades. (Log one with the ✅ button or /took.)"
    prices = live_prices({t["symbol"] for t in opens})
    tracked = {p["symbol"]: p for p in mon.load_positions() if not p.get("closed")}
    lines, total = ["Open trades:"], 0.0
    for t in opens:
        sym, long = t["symbol"], t["direction"] == "long"
        px = prices.get(sym)
        dist = abs(t["entry"] - t["stop"])
        if px is None or dist <= 0:
            lines.append(f"- {sym}: no live price")
            continue
        r = ((px - t["entry"]) if long else (t["entry"] - px)) / dist
        usd = r * mon.CAPITAL * t.get("risk_pct", mon.RISK_PCT) / 100
        total += usd
        p = tracked.get(sym, {})
        stop = p.get("trail_stop") or (t["entry"] if p.get("breakeven_done") else t["stop"])
        extra = ""
        if t.get("mode") == "reversal" and not p.get("time_stop_checked"):
            left = datetime.fromisoformat(t["opened"]) + timedelta(hours=8) - now
            if left.total_seconds() > 0:
                extra = f", time stop in {int(left.total_seconds() // 3600)}h{int(left.total_seconds() % 3600 // 60):02d}m"
        lines.append(f"- {sym} {t['direction'].upper()} @ {t['entry']} -> {px:g}: "
                     f"{r:+.2f}R ({'+' if usd >= 0 else '-'}${abs(usd):.2f}), stop {stop}{extra}")
    lines.append(f"Total open: {'+' if total >= 0 else '-'}${abs(total):.2f} before fees.")
    return "\n".join(lines)


MAX_PRICE_ALERTS = 20


def cmd_alert(args: list, now: datetime) -> str:
    if len(args) != 2:
        return "Usage: /alert BTC 62000"
    sym, level = symbol_of(args[0]), price_of(args[1])
    alerts = mon.load_price_alerts()
    if len(alerts) >= MAX_PRICE_ALERTS:
        return f"You already have {MAX_PRICE_ALERTS} alerts. Remove some: /alerts, /unalert N"
    px = live_prices({sym}).get(sym)
    if px is None:
        return f"Binance has no price for {sym}."
    if px == level:
        return f"{sym} is at {px:g} right now."
    new_id = max((a["id"] for a in alerts), default=0) + 1
    alerts.append({"id": new_id, "symbol": sym, "price": level,
                   "direction": "above" if level > px else "below",
                   "created": now.isoformat()})
    mon.save_price_alerts(alerts)
    return (f"Alert #{new_id} set: {sym} {'rises to' if level > px else 'falls to'} "
            f"{level:g} (now {px:g}). Checked about once a minute.")


def cmd_alerts() -> str:
    alerts = mon.load_price_alerts()
    if not alerts:
        return "No price alerts. Set one: /alert BTC 62000"
    return "Price alerts:\n" + "\n".join(
        f"#{a['id']} {a['symbol']} {'>=' if a['direction'] == 'above' else '<='} {a['price']:g}"
        for a in alerts) + "\nRemove: /unalert N  or  /unalert all"


def cmd_unalert(args: list) -> str:
    if len(args) != 1:
        return "Usage: /unalert 3  or  /unalert all"
    alerts = mon.load_price_alerts()
    if args[0].lower() == "all":
        mon.save_price_alerts([])
        return f"Removed all {len(alerts)} price alert(s)."
    try:
        n = int(args[0].lstrip("#"))
    except ValueError:
        return "Usage: /unalert 3  or  /unalert all"
    keep = [a for a in alerts if a["id"] != n]
    if len(keep) == len(alerts):
        return f"No alert #{n}. See /alerts"
    mon.save_price_alerts(keep)
    return f"Removed alert #{n}."


def due_price_alerts(alerts: list, prices: dict) -> list:
    """(alert, price) for every alert whose level price has reached."""
    due = []
    for a in alerts:
        px = prices.get(a["symbol"])
        if px is not None and (px >= a["price"] if a["direction"] == "above" else px <= a["price"]):
            due.append((a, px))
    return due


def check_price_alerts(now: datetime, send=None, prices: dict = None) -> int:
    """Fire the price alerts that are due; returns how many were delivered.

    The Binance request happens OUTSIDE the state lock (it can take seconds,
    and the hourly run must not wait on it). An alert is removed only after
    its message actually reached Telegram - a failed send leaves it in place
    to fire again on the next check."""
    send = send or mon.send_telegram
    alerts = mon.load_price_alerts()
    if not alerts:
        return 0
    prices = prices if prices is not None else live_prices({a["symbol"] for a in alerts})
    delivered = set()
    for a, px in due_price_alerts(alerts, prices):
        if send(f"PRICE ALERT — {a['symbol']} reached {a['price']:g} (now {px:g}).\n"
                f"{mon.footer(now)}"):
            delivered.add(a["id"])
    if delivered:
        with mon.state_lock(timeout=20):
            # Re-read under the lock: /alert or /unalert may have changed it.
            mon.save_price_alerts([a for a in mon.load_price_alerts()
                                   if a["id"] not in delivered])
    return len(delivered)


def cmd_month(args: list, now: datetime) -> str:
    year, month = now.year, now.month
    if args:
        try:
            year, month = (int(x) for x in args[0].split("-"))
            datetime(year, month, 1)
        except ValueError:
            return "Usage: /month  or  /month 2026-10"
    return scorecard.monthly_report(mon.load_paper(), mon.load_real(), year, month)


def cmd_chart(args: list, now: datetime) -> str:
    if len(args) > 1:
        return "Usage: /chart BTC  (no coin = BTC)"
    sym = symbol_of(args[0] if args else "BTC")
    import chart                                   # matplotlib loads only when asked
    png = chart.build_chart(sym, mon.load_positions())
    if mon.send_photo(f"{sym}-{now.strftime('%Y%m%d-%H%M')}.png", png,
                      f"{sym} 4H: green = demand zone, red = supply zone, "
                      f"dashed = your entry / stop / target"):
        return "Chart sent above."
    return "Couldn't send the chart. Try again in a minute."


def cmd_pause(args: list, now: datetime) -> str:
    try:
        hours = float(args[0]) if args else 24.0
    except ValueError:
        return "Usage: /pause 12  (hours; default 24)"
    if not 0 < hours <= 24 * 14:
        return "Pause for between a few minutes and 14 days (336 hours)."
    state = mon.load_state()
    until = now + timedelta(hours=hours)
    state["paused_until"] = until.isoformat()
    mon.save_state(state)
    return (f"Setup alerts paused until {until.strftime('%Y-%m-%d %H:%M')} UTC. "
            f"Setups still go in the paper journal. Stop, breakeven, trail and "
            f"drawdown messages still come through. /resume to undo.")


def cmd_resume(now: datetime) -> str:
    state = mon.load_state()
    was = mon.paused_until(state, now)
    state.pop("paused_until", None)
    mon.save_state(state)
    return "Setup alerts back on." if was else "Setup alerts were already on."


def handle(text: str, now: datetime = None) -> str:
    """Answer one message. Never raises: a bad command gets a reply, not a
    crashed service."""
    now = now or datetime.now(timezone.utc)
    parts = (text or "").strip().split()
    if not parts or not parts[0].startswith("/"):
        return HELP
    cmd, args = parts[0][1:].split("@")[0].lower(), parts[1:]
    try:
        with mon.state_lock():
            if cmd == "status":
                return cmd_status(now)
            if cmd == "took":
                return cmd_took(args, now)
            if cmd == "closed":
                return cmd_closed(args, now)
            if cmd == "fill":
                return cmd_fill(args, now)
            if cmd == "scorecard":
                paper = mon.load_paper()
                return scorecard.weekly_scorecard(paper, mon.load_real(),
                                                  mon.paper_drawdown(paper)[1], now)
            if cmd == "dashboard":
                name, content = mon.dashboard_file(now)
                if mon.send_document(name, content, "Open it in your browser."):
                    return "Dashboard sent above - tap the file to open it."
                return "Couldn't send the dashboard file. Try again in a minute."
            if cmd == "positions":
                return cmd_positions(now)
            if cmd == "alert":
                return cmd_alert(args, now)
            if cmd == "alerts":
                return cmd_alerts()
            if cmd == "unalert":
                return cmd_unalert(args)
            if cmd == "month":
                return cmd_month(args, now)
            if cmd == "chart":
                return cmd_chart(args, now)
            if cmd == "pause":
                return cmd_pause(args, now)
            if cmd == "resume":
                return cmd_resume(now)
    except ValueError:
        return "Couldn't read that - check the coin and the price. Example: /closed ETH 2463.5"
    except TimeoutError:
        return "The hourly check is busy - try again in a minute."
    except Exception as e:
        mon.log(f"(bot: {cmd} failed: {e!r})")
        return f"Something went wrong running /{cmd}; nothing was changed by the failed part. Check the VM log."
    return HELP


# --------------------------------------------------------------------------- #
# the service loop
# --------------------------------------------------------------------------- #
def _api(token: str, method: str, **kwargs):
    return httpx.post(f"https://api.telegram.org/bot{token}/{method}", **kwargs)


def _load_offset() -> int:
    try:
        return json.loads(BOT_STATE_PATH.read_text())["offset"]
    except Exception:
        return 0


def _save_offset(offset: int) -> None:
    BOT_STATE_PATH.write_text(json.dumps({"offset": offset}))


def _on_button(token: str, chat_id: str, cq: dict) -> None:
    """A tap on an inline button. Only taps on messages in our own chat, by
    our own user, count; anything else is acknowledged and ignored."""
    msg = cq.get("message") or {}
    chat = str((msg.get("chat") or {}).get("id"))
    if chat != str(chat_id) or str((cq.get("from") or {}).get("id")) != str(chat_id):
        try:
            _api(token, "answerCallbackQuery", timeout=15,
                 json={"callback_query_id": cq.get("id")})
        except Exception:
            pass
        print(f"ignored button from chat {chat}", flush=True)
        return
    if cq.get("data") == "done":
        reply, label = "Already recorded.", None
    else:
        reply, label = handle_button(cq.get("data", ""))
    try:
        _api(token, "answerCallbackQuery", timeout=15,
             json={"callback_query_id": cq["id"], "text": reply.splitlines()[0][:190]})
        if label:
            # Swap the buttons for one done-marker, so a second tap cannot
            # log the same trade twice.
            _api(token, "editMessageReplyMarkup", timeout=15,
                 json={"chat_id": chat_id, "message_id": msg.get("message_id"),
                       "reply_markup": {"inline_keyboard": [[{"text": label,
                                                              "callback_data": "done"}]]}})
    except Exception as e:
        print(f"button ack failed: {type(e).__name__}", flush=True)
    print(f"button {cq.get('data', '')[:24]} -> {reply.splitlines()[0]}", flush=True)
    if cq.get("data") != "done":
        mon.send_telegram(reply)


def run() -> int:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_id = os.environ.get("TELEGRAM_CHAT_ID")
    if not token or not chat_id:
        print("TELEGRAM_BOT_TOKEN / TELEGRAM_CHAT_ID not set", file=sys.stderr)
        return 1
    try:
        _api(token, "setMyCommands", timeout=15,
             json={"commands": [{"command": c, "description": d} for c, d in COMMANDS]})
    except Exception:
        pass        # the menu is a nicety; commands work without it

    offset = _load_offset()
    print(f"bot up, offset {offset}", flush=True)
    last_alert_check = 0.0
    while True:
        if time.monotonic() - last_alert_check >= 60:
            last_alert_check = time.monotonic()
            try:
                check_price_alerts(datetime.now(timezone.utc))
            except Exception as e:
                print(f"price alert check failed: {type(e).__name__}", flush=True)
        try:
            resp = _api(token, "getUpdates", timeout=65,
                        json={"offset": offset, "timeout": 50,
                              "allowed_updates": ["message", "callback_query"]})
            updates = resp.json().get("result", []) if resp.status_code == 200 else []
            if resp.status_code != 200:
                print(f"getUpdates HTTP {resp.status_code}", flush=True)
                time.sleep(10)
        except Exception as e:
            # Never print the exception's URL - it carries the token.
            print(f"getUpdates failed: {type(e).__name__}", flush=True)
            time.sleep(10)
            continue
        for upd in updates:
            # Saved BEFORE handling: a crash mid-command must not replay it
            # on restart and log the same trade twice. At most once.
            offset = upd["update_id"] + 1
            _save_offset(offset)
            if "callback_query" in upd:
                _on_button(token, chat_id, upd["callback_query"])
                continue
            msg = upd.get("message") or {}
            # Both the chat AND the sender must be the owner: in a private
            # chat they are the same id; if TELEGRAM_CHAT_ID were ever a
            # group, this stops any other member running commands.
            if (str((msg.get("chat") or {}).get("id")) != str(chat_id)
                    or str((msg.get("from") or {}).get("id")) != str(chat_id)):
                print(f"ignored message from chat {(msg.get('chat') or {}).get('id')}", flush=True)
                continue
            text = msg.get("text", "")
            reply = handle(text)
            print(f"{text.split()[0] if text.split() else '(empty)'} -> {reply.splitlines()[0]}", flush=True)
            mon.send_telegram(reply)


if __name__ == "__main__":
    raise SystemExit(run())
