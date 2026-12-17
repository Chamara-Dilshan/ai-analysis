"""Store the market data Binance does not keep, so it can be tested later.

Docs/17 closed every non-trend channel that has history. The two most
interesting ones left - open interest and how retail is positioned - are kept
by Binance for only about 30 days, so they cannot be backtested at all. The
only way they ever become testable is to start writing them down.

This collector does nothing clever. Once a day it pulls the last ~20 days of
five endpoints at hourly resolution for twenty symbols and appends whatever is
new to an append-only file per endpoint and symbol. The long overlap means the
record survives the VM being down for a fortnight without leaving a hole.

    python collect.py            # one collection, for cron
    python collect.py --status   # what has been gathered so far

**Nothing here may be looked at as a strategy test.** Docs/18 fixes when this
data becomes usable and which symbols are off limits until a pre-registration
exists.
"""
import argparse
import asyncio
import datetime as dt
import json
from pathlib import Path

import backtest as bt
import standalone_monitor as mon

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "oi_data"
PERIOD = "1h"
PERIOD_MS = 3_600_000
LIMIT = 500                    # ~20.8 days of hourly rows per request
HOUR_GAP_ALLOWANCE = 1         # a single missing hour is Binance, not us
STALE_HOURS = 6                # how old the newest row may be before a run is a failure

ENDPOINTS = {
    "open_interest":   "/futures/data/openInterestHist",
    "top_accounts":    "/futures/data/topLongShortAccountRatio",
    "top_positions":   "/futures/data/topLongShortPositionRatio",
    "global_accounts": "/futures/data/globalLongShortAccountRatio",
    "taker_ratio":     "/futures/data/takerlongshortRatio",
}

# Every bed, including the two still reserved. Collecting is not looking: a
# validation bed is spent when a RESULT is read from it, and Docs/18 forbids
# reading E and F until something is pre-registered against them. Not
# collecting them now would mean having no history for them when that day
# comes, which is the mistake this whole file exists to avoid.
SYMBOLS = [
    "BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT",          # development
    "XLMUSDT", "VETUSDT", "FILUSDT", "UNIUSDT", "NEARUSDT",         # Bed D (spent)
    "THETAUSDT", "GRTUSDT", "CRVUSDT", "SNXUSDT", "COMPUSDT",       # Bed E (reserved)
    "MKRUSDT", "YFIUSDT", "ENJUSDT", "ZILUSDT", "EGLDUSDT",         # Bed F (reserved)
]
RESERVED = set(SYMBOLS[10:])


def path_for(endpoint: str, symbol: str) -> Path:
    return DATA_DIR / endpoint / f"{symbol}.jsonl"


def last_timestamp(path: Path) -> int:
    """The newest timestamp already stored, or -1. Reads the tail rather than
    the file: after a year these are a megabyte each and this runs daily."""
    if not path.exists() or path.stat().st_size == 0:
        return -1
    with path.open("rb") as fh:
        size = path.stat().st_size
        fh.seek(max(0, size - 4096))
        tail = fh.read().decode("utf-8", "ignore").splitlines()
    for line in reversed(tail):
        try:
            return int(json.loads(line)["t"])
        except (ValueError, KeyError):
            continue
    # A tail with no complete line (very long rows): fall back to the whole file.
    best = -1
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            best = max(best, int(json.loads(line)["t"]))
        except (ValueError, KeyError):
            continue
    return best


def new_rows(rows: list, after_ms: int, symbol: str) -> list:
    """Rows newer than what is stored, oldest first, each tagged with its
    symbol so a file explains itself without its own name."""
    out = []
    for r in rows:
        try:
            t = int(r["timestamp"])
        except (KeyError, TypeError, ValueError):
            continue
        if t <= after_ms:
            continue
        row = {k: v for k, v in r.items() if k != "timestamp"}
        row["t"] = t
        row["symbol"] = symbol
        out.append(row)
    out.sort(key=lambda r: r["t"])
    return out


def append(path: Path, rows: list) -> None:
    """Append-only, one JSON object per line. Never rewrites what is there:
    a collector that can corrupt its own history is worse than no collector."""
    if not rows:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, separators=(",", ":")) + "\n")


def coverage(timestamps: list) -> dict:
    """What is actually in a file: span, count, and the hours missing from it."""
    ts = sorted(set(timestamps))
    if not ts:
        return {"rows": 0, "gaps": 0, "first": None, "last": None, "missing": 0}
    expected = (ts[-1] - ts[0]) // PERIOD_MS + 1
    gaps = sum(1 for a, b in zip(ts[:-1], ts[1:], strict=True)
               if (b - a) // PERIOD_MS > 1 + HOUR_GAP_ALLOWANCE)
    return {"rows": len(ts), "gaps": gaps, "missing": expected - len(ts),
            "first": dt.datetime.fromtimestamp(ts[0] / 1000, dt.timezone.utc),
            "last": dt.datetime.fromtimestamp(ts[-1] / 1000, dt.timezone.utc)}


def read_timestamps(path: Path) -> list:
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            out.append(int(json.loads(line)["t"]))
        except (ValueError, KeyError):
            continue
    return out


async def collect_once() -> dict:
    """One pass over every endpoint and symbol. A failure on one is logged and
    does not stop the rest - but the count of failures is returned, because a
    run that quietly collected nothing is the bug this project already shipped
    once (19 green CI runs that fetched nothing)."""
    added, failed = 0, []
    for endpoint, path_suffix in ENDPOINTS.items():
        for symbol in SYMBOLS:
            target = path_for(endpoint, symbol)
            try:
                rows = await bt._get_retry(
                    path_suffix, {"symbol": symbol, "period": PERIOD, "limit": LIMIT})
            except Exception as exc:                      # noqa: BLE001 - logged, not swallowed
                failed.append(f"{endpoint}/{symbol}: {type(exc).__name__}")
                continue
            if not isinstance(rows, list) or not rows:
                failed.append(f"{endpoint}/{symbol}: empty response")
                continue
            fresh = new_rows(rows, last_timestamp(target), symbol)
            append(target, fresh)
            added += len(fresh)
            await asyncio.sleep(0.1)
    return {"added": added, "failed": failed,
            "pairs": len(ENDPOINTS) * len(SYMBOLS)}


def status() -> str:
    lines = ["COLLECTOR STATUS (Docs/18)"]
    total = 0
    for endpoint in ENDPOINTS:
        spans, rows, gaps = [], 0, 0
        for symbol in SYMBOLS:
            c = coverage(read_timestamps(path_for(endpoint, symbol)))
            rows += c["rows"]
            gaps += c["gaps"]
            if c["first"]:
                spans.append((c["first"], c["last"]))
        total += rows
        if not spans:
            lines.append(f"  {endpoint:16s} nothing collected yet")
            continue
        first, last = min(s[0] for s in spans), max(s[1] for s in spans)
        days = (last - first).days + 1
        lines.append(f"  {endpoint:16s} {rows:7d} rows  {first:%Y-%m-%d} to {last:%Y-%m-%d}"
                     f"  ({days}d)  gaps: {gaps}")
    lines.append(f"  {'TOTAL':16s} {total:7d} rows across {len(SYMBOLS)} symbols")
    earliest = min((coverage(read_timestamps(path_for(e, s)))["first"]
                    for e in ENDPOINTS for s in SYMBOLS
                    if coverage(read_timestamps(path_for(e, s)))["first"]), default=None)
    if earliest:
        have = (dt.datetime.now(dt.timezone.utc) - earliest).days
        lines.append(f"\n  {have} days of history. Docs/18 says a test needs 365.")
        lines.append(f"  {max(0, 365 - have)} days to go.")
    return "\n".join(lines)


def newest_stored() -> int:
    """The newest timestamp in any file, or -1 when nothing has been collected."""
    best = -1
    for endpoint in ENDPOINTS:
        for symbol in SYMBOLS:
            best = max(best, last_timestamp(path_for(endpoint, symbol)))
    return best


def is_stale(newest_ms: int, now_ms: int, hours: int = STALE_HOURS) -> bool:
    """A run that adds nothing is normal - cron fires more often than Binance
    publishes, and the fetch window overlaps by weeks. A record whose NEWEST
    row is hours old is not normal, and is the only thing worth failing on.

    This project has shipped the other mistake once already: a scheduled job
    went green nineteen times in a row while every run fetched nothing.
    """
    if newest_ms < 0:
        return True
    return now_ms - newest_ms > hours * 3_600_000


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--status", action="store_true", help="what has been gathered")
    args = ap.parse_args()
    if args.status:
        print(status())
        return

    with mon.state_lock():
        result = asyncio.run(collect_once())
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    print(f"collector {stamp}: {result['added']} new rows, "
          f"{len(result['failed'])}/{result['pairs']} pairs failed")
    for f in result["failed"][:10]:
        print(f"  FAILED {f}")
    newest = newest_stored()
    now_ms = int(dt.datetime.now(dt.timezone.utc).timestamp() * 1000)
    if len(result["failed"]) == result["pairs"]:
        raise SystemExit("collector: every pair failed - the record is not advancing")
    if is_stale(newest, now_ms):
        age = "nothing at all" if newest < 0 else (
            f"{(now_ms - newest) / 3_600_000:.1f}h old")
        raise SystemExit(f"collector: newest row is {age} - the record is going stale")
    print(f"  newest row {(now_ms - newest) / 3_600_000:.1f}h old; "
          f"{result['pairs'] - len(result['failed'])}/{result['pairs']} pairs healthy")


if __name__ == "__main__":
    main()
