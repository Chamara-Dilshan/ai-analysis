"""The three-month paper trial of Family E (Docs/15), scored every day.

Docs/15 passed its bar on Bed D and its own rule says what happens next: paper
only, for three months minimum, scored against the figure recorded there - net
Sharpe +0.92, +14.7% a year at 16% volatility, worst drawdown -25%. This is the
record that does the scoring. It places no orders and recommends no trades.

Positions come from `trend_backtest.position_for`, the same function the
backtest sizes with, so the live record and the replay cannot drift apart.

    python trend_paper.py --build-reference   # once, from the Bed D replay
    python trend_paper.py                     # daily, from cron
    python trend_paper.py --report            # where the trial stands
"""
import argparse
import asyncio
import datetime as dt
import math
import statistics as st
from pathlib import Path

import backtest as bt
import standalone_monitor as mon
import trend_backtest as tb

ROOT = Path(__file__).resolve().parent
JOURNAL_PATH = ROOT / "trend_paper.json"
REF_PATH = ROOT / "trend_reference.json"

SYMBOLS = tb.VALIDATION          # Bed D, the bed the pre-registered test spent
SIGNAL_DAYS = 30                 # Docs/15's lookback. tb.LOOKBACK is Docs/14's 90, which
                                 # FAILED - using it here would track the wrong strategy.
TRIAL_DAYS = 90                  # Docs/15: three months minimum


# --------------------------------------------------------------------------
# The daily step, as a pure function so tests can drive it without a network.
# --------------------------------------------------------------------------
def advance(journal: list, market: dict) -> tuple:
    """Score every completed day after the last recorded one, then record the
    position for the newest completed day.

    `market` is {symbol: {"dates": [...], "closes": [...], "funding": {date: pct}}}
    where dates are ISO days of COMPLETED candles, oldest first.

    Each row holds the position set at that date's close - which earns the NEXT
    date's return - and the net return earned DURING that date by the position
    set the day before. Same convention as trend_backtest.build_series, where
    the fee for a position change is charged to the day the position is held.
    """
    dates = sorted(set.intersection(*(set(m["dates"]) for m in market.values())))
    if not dates:
        return journal, "no overlapping market data"

    if not journal:
        day = dates[-1]
        row = _position_row(day, market)
        if row is None:
            return journal, "not enough history to size the book yet"
        return [row], f"opened the book on {day}"

    last = journal[-1]["date"]
    pending = [d for d in dates if d > last]
    if not pending:
        return journal, f"already up to date ({last})"

    notes = []
    for day in pending:
        prev, prev2 = journal[-1], (journal[-2] if len(journal) > 1 else None)
        gross = fee = funding = 0.0
        n = len(prev["positions"])
        for sym, pos in prev["positions"].items():
            m = market[sym]
            i = m["dates"].index(day)
            ret = m["closes"][i] / m["closes"][i - 1] - 1
            before = (prev2 or {}).get("positions", {}).get(sym, 0.0)
            gross += pos * ret / n
            fee += abs(pos - before) * tb.TAKER_FEE_PCT / 100.0 / n
            funding += pos * m["funding"].get(day, 0.0) / 100.0 / n
        net = gross - fee - funding

        row = _position_row(day, market)
        if row is None:
            notes.append(f"{day}: no position (history too short)")
            continue
        row.update({"net": round(net, 8), "gross": round(gross, 8),
                    "fee": round(fee, 8), "funding": round(funding, 8),
                    "equity": round(prev.get("equity", 1.0) * (1 + net), 8)})
        journal.append(row)
        notes.append(f"{day}: {100 * net:+.2f}%")
    return journal, "; ".join(notes)


def _position_row(day: str, market: dict):
    """The target positions set at `day`'s close, or None if any symbol is short
    of history. All five or none: a partial book is not the tested strategy."""
    positions = {}
    for sym, m in market.items():
        i = m["dates"].index(day) if day in m["dates"] else -1
        if i < 0:
            return None
        pos = tb.position_for(m["closes"][:i + 1], SIGNAL_DAYS)
        if pos is None:
            return None
        positions[sym] = round(pos, 6)
    return {"date": day, "positions": positions, "net": None, "equity": 1.0}


# --------------------------------------------------------------------------
# Scoring against the pre-registered band
# --------------------------------------------------------------------------
def expected_band(n: int, reference: list):
    """The 5th, 50th and 95th percentile of every run of n consecutive days in
    the Bed D replay, compounded. Sliding windows, not shuffling, so real
    losing streaks are kept - the same method scorecard.py uses for R."""
    if n < 1 or len(reference) < n:
        return None
    totals = []
    for i in range(len(reference) - n + 1):
        eq = 1.0
        for r in reference[i:i + n]:
            eq *= 1 + r
        totals.append(eq - 1)
    totals.sort()

    def pct(p):
        return totals[min(len(totals) - 1, int(p * (len(totals) - 1)))]
    return pct(0.05), pct(0.50), pct(0.95)


def verdict(total: float, band) -> str:
    if band is None:
        return "too few days to score yet."
    lo, mid, hi = band
    if total < lo:
        return "BELOW the range the backtest produced - Docs/15 says this kills it."
    if total > hi:
        return "above the range the backtest produced."
    return "on track - inside the range the backtest produced."


def report(journal: list, reference: list) -> str:
    scored = [r for r in journal if r.get("net") is not None]
    n = len(scored)
    if not n:
        opened = journal[0]["date"] if journal else "never"
        return f"Family E paper trial: book opened {opened}, no scored days yet."
    rets = [r["net"] for r in scored]
    equity = journal[-1]["equity"]
    total = equity - 1
    mean, sd = st.mean(rets), (st.pstdev(rets) if n > 1 else 0.0)
    sharpe = (mean * tb.DAYS_PER_YEAR) / (sd * math.sqrt(tb.DAYS_PER_YEAR)) if sd else 0.0
    peak, mdd, eq = 1.0, 0.0, 1.0
    for r in rets:
        eq *= 1 + r
        peak = max(peak, eq)
        mdd = min(mdd, eq / peak - 1)
    band = expected_band(n, reference)
    lines = [
        f"FAMILY E PAPER TRIAL - day {n} of {TRIAL_DAYS} minimum (Docs/15)",
        f"  net {100 * total:+.2f}%   ann {100 * mean * tb.DAYS_PER_YEAR:+.1f}%   "
        f"vol {100 * sd * math.sqrt(tb.DAYS_PER_YEAR):.1f}%   Sharpe {sharpe:+.2f}   "
        f"worst drop {100 * mdd:.1f}%",
        "  registered: Sharpe +0.92, +14.7%/yr at 16% vol, worst drop -25.0%",
    ]
    if band:
        lines.append(f"  backtest range for {n} days: {100 * band[0]:+.1f}% to "
                     f"{100 * band[2]:+.1f}% (median {100 * band[1]:+.1f}%)")
    lines.append(f"  {verdict(total, band)}")
    if n < TRIAL_DAYS:
        lines.append(f"  NOT A RESULT YET. {TRIAL_DAYS - n} days to go, and a pass at the "
                     "end still means paper, not money (Docs/13: it needs ~$2,241).")
    return "\n".join(lines)


# --------------------------------------------------------------------------
# Market data
# --------------------------------------------------------------------------
async def fetch_market(now: dt.datetime, days: int = 150) -> dict:
    """Completed daily candles only. The forming day is dropped: a position
    sized from a candle that has not closed is the look-ahead bug of 2026-09."""
    start = now - dt.timedelta(days=days)
    s_ms, e_ms = int(start.timestamp() * 1000), int(now.timestamp() * 1000)
    today = now.strftime("%Y-%m-%d")
    market = {}
    for sym in SYMBOLS:
        candles, times = await bt.fetch_history(sym, "1d", s_ms, e_ms)
        f_times, f_rates = await bt.fetch_funding_history(sym, s_ms, e_ms)
        dates, closes = [], []
        for c in candles:
            day = c["open_time"][:10]
            if day >= today:            # not closed yet
                continue
            dates.append(day)
            closes.append(c["close"])
        funding = {}
        for t, r in zip(f_times, f_rates, strict=True):
            day = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
            funding[day] = funding.get(day, 0.0) + r
        market[sym] = {"dates": dates, "closes": closes, "funding": funding}
    return market


async def build_reference(start: str = "2021-01-01", end: str = "2026-12-15") -> None:
    """Regenerate the scoring reference from the Bed D replay Docs/15 passed on."""
    s = dt.datetime.fromisoformat(start).replace(tzinfo=dt.timezone.utc)
    e = dt.datetime.fromisoformat(end).replace(tzinfo=dt.timezone.utc)
    per = {}
    for sym in SYMBOLS:
        per[sym] = await tb.symbol_series(sym, s, e, SIGNAL_DAYS)
        print(f"  {sym:9s} {len(per[sym]):5d} days")
    daily = tb.portfolio(per)
    rets = [round(d["net"], 8) for d in daily]
    mon._write_json(REF_PATH, {
        "about": ("Daily net returns of the Family E strategy (Docs/15) over Bed D, "
                  f"{start} to {end}, fees and funding included. The paper trial slides "
                  "an N-day window along this to say what range N consecutive days has "
                  "historically produced."),
        "symbols": SYMBOLS, "days": len(rets), "r": rets})
    s_ = tb.stats(daily, "net")
    print(f"\nwrote {REF_PATH.name}: {len(rets)} days, Sharpe {s_['sharpe']:+.2f}, "
          f"ann {100 * s_['ann_ret']:+.1f}%")


def load_reference() -> list:
    return mon._read_json(REF_PATH, {"r": []}, critical=False).get("r", [])


async def run_once(now: dt.datetime) -> str:
    market = await fetch_market(now)
    with mon.state_lock():
        journal = mon._read_json(JOURNAL_PATH, [], critical=True)
        journal, note = advance(journal, market)
        mon._write_json(JOURNAL_PATH, journal)
    return note


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--report", action="store_true", help="print the trial's standing")
    ap.add_argument("--build-reference", action="store_true",
                    help="regenerate trend_reference.json from the Bed D replay")
    args = ap.parse_args()

    if args.build_reference:
        asyncio.run(build_reference())
        return
    if not args.report:
        print(asyncio.run(run_once(dt.datetime.now(dt.timezone.utc))))
    print(report(mon._read_json(JOURNAL_PATH, [], critical=False), load_reference()))
    print("\nPaper only. Not financial advice; this places no orders.")


if __name__ == "__main__":
    main()
