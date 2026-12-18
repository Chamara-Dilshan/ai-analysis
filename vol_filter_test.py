"""Docs/20 — are setups unplayable when the permitted stop is inside the noise?

Replays both live gates over a window, records each trade's 4H ATR alongside
the stop distance the backtest already stored, and asks one question:

    do the trades a headroom rule would REMOVE perform worse than the ones it
    keeps, by more than a plain stop-distance rule cutting the same number?

The control is the point. Docs/13 showed fee drag scales as 1/stop%, so tight
stops are already known to be worse for a reason that has nothing to do with
volatility. A headroom rule that cannot beat raw stop distance has discovered
nothing.

    python vol_filter_test.py --bed development
    python vol_filter_test.py --bed validation

Replays are slow (minutes per symbol), so each one is cached under
.vol_cache/ and reused until the window changes.
"""
import argparse
import asyncio
import json
import math
import statistics as st
from pathlib import Path

import backtest as bt

ROOT = Path(__file__).resolve().parent
CACHE = ROOT / ".vol_cache"
START, END = "2024-01-01", "2026-12-15"
GRID = [0.5, 0.75, 1.0, 1.5, 2.0]
PRIMARY = 1.0
BAR_T = 2.57                       # Bonferroni over the five-point grid

BEDS = {
    # The live configuration: these gates have been replayed on these coins.
    "development": {"reversal":     ["BTCUSDT", "ETHUSDT", "BNBUSDT"],
                    "continuation": ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]},
    # Never replayed through these gates. Used once for Family E, a different
    # hypothesis family on a different timeframe - Docs/20 says so out loud.
    "validation":  {"reversal":     ["XLMUSDT", "VETUSDT", "FILUSDT"],
                    "continuation": ["XLMUSDT", "VETUSDT", "FILUSDT", "UNIUSDT", "NEARUSDT"]},
}


async def gate_trades(symbol: str, mode: str) -> list:
    """One replay, cached. Exit style is whatever the live system uses for
    that gate: fixed 1:2 for reversal, trailing for continuation (Docs/02)."""
    CACHE.mkdir(exist_ok=True)
    key = CACHE / f"{symbol}_{mode}_{START}_{END}.json"
    if key.exists():
        return json.loads(key.read_text(encoding="utf-8"))
    exit_style = "trailing" if mode == "continuation" else "fixed"
    trades, _hits, _bars = await bt.backtest(
        symbol, 0, start_date=START, end_date=END, mode=mode, exit_style=exit_style)
    rows = [{"r": t["r"], "stop_dist_pct": t["stop_dist_pct"], "atr_pct": t["atr_pct"],
             "time": t["time"], "symbol": symbol, "mode": mode}
            for t in trades if t["outcome"] != "open" and t["atr_pct"]]
    key.write_text(json.dumps(rows), encoding="utf-8")
    return rows


def welch(a: list, b: list):
    """t for the difference of two independent means. Returns None when either
    side is too small to have a variance worth the name."""
    if len(a) < 5 or len(b) < 5:
        return None
    va, vb = st.variance(a) / len(a), st.variance(b) / len(b)
    if va + vb <= 0:
        return None
    return (st.mean(a) - st.mean(b)) / math.sqrt(va + vb)


def split_by_headroom(trades: list, k: float):
    """Kept and skipped under the Docs/20 rule: skip when stop < k x ATR."""
    kept = [t for t in trades if t["stop_dist_pct"] / t["atr_pct"] >= k]
    cut = [t for t in trades if t["stop_dist_pct"] / t["atr_pct"] < k]
    return kept, cut


def split_by_raw_stop(trades: list, n_cut: int):
    """The CONTROL: cut the same NUMBER of trades, by smallest raw stop
    distance. If this separates as well, headroom has added nothing."""
    order = sorted(trades, key=lambda t: t["stop_dist_pct"])
    return order[n_cut:], order[:n_cut]


def line(label: str, kept: list, cut: list, total: int) -> str:
    rk = [t["r"] for t in kept]
    rc = [t["r"] for t in cut]
    t_stat = welch(rk, rc)
    mk = st.mean(rk) if rk else float("nan")
    mc = st.mean(rc) if rc else float("nan")
    return (f"  {label:22s} cut {len(cut):4d}/{total:4d} ({100*len(cut)/total:4.1f}%)"
            f"  kept {mk:+.3f}R  skipped {mc:+.3f}R"
            f"  diff {mk - mc:+.3f}R  t {t_stat:+5.2f}" if t_stat is not None else
            f"  {label:22s} cut {len(cut):4d}/{total:4d} - too few to test")


def report(trades: list, title: str) -> dict:
    print(f"\n{title}  ({len(trades)} closed trades)")
    if len(trades) < 20:
        print("  too few trades to say anything.")
        return {}
    allr = [t["r"] for t in trades]
    print(f"  unfiltered expectancy {st.mean(allr):+.3f}R over {len(allr)} trades")
    out = {}
    for k in GRID:
        kept, cut = split_by_headroom(trades, k)
        if not cut or not kept:
            print(f"  headroom < {k:<4}      cuts nothing on this sample")
            continue
        tag = f"headroom < {k}" + ("  *" if k == PRIMARY else "")
        print(line(tag, kept, cut, len(trades)))
        if k == PRIMARY:
            out["primary"] = {"t": welch([x["r"] for x in kept], [x["r"] for x in cut]),
                              "kept_mean": st.mean([x["r"] for x in kept]),
                              "n_cut": len(cut)}
            ctrl_kept, ctrl_cut = split_by_raw_stop(trades, len(cut))
            print(line("CONTROL raw stop", ctrl_kept, ctrl_cut, len(trades)))
            out["control"] = {"t": welch([x["r"] for x in ctrl_kept],
                                         [x["r"] for x in ctrl_cut]),
                              "kept_mean": st.mean([x["r"] for x in ctrl_kept])}
    return out


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bed", choices=sorted(BEDS), default="development")
    args = ap.parse_args()

    plan = BEDS[args.bed]
    everything = []
    for mode in ("reversal", "continuation"):
        rows = []
        for symbol in plan[mode]:
            got = await gate_trades(symbol, mode)
            print(f"  {symbol:10s} {mode:12s} {len(got):4d} trades")
            rows += got
        everything += rows
        report(rows, f"=== {args.bed.upper()} / {mode} gate ===")
    res = report(everything, f"=== {args.bed.upper()} / both gates together ===")

    if res.get("primary") and res.get("control"):
        p, c = res["primary"]["t"], res["control"]["t"]
        print(f"\n  VERDICT at headroom < {PRIMARY}")
        print(f"    separation t {p:+.2f}   bar {BAR_T}  -> "
              f"{'clears' if p >= BAR_T else 'FAILS'}")
        print(f"    kept expectancy {res['primary']['kept_mean']:+.3f}R  -> "
              f"{'positive' if res['primary']['kept_mean'] > 0 else 'STILL NEGATIVE'}")
        print(f"    control raw-stop t {c:+.2f}  -> headroom "
              f"{'beats it' if p > c else 'DOES NOT BEAT IT'}")


if __name__ == "__main__":
    asyncio.run(main())
