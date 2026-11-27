"""
The /chart image: recent 4H candles with the zones the monitor is watching
and, if a real trade is open on the symbol, its entry, stop and target.

Built from the same check_symbol() read the hourly run uses, so the zones on
the picture are exactly the ones the gates evaluate. matplotlib is imported
here only, so nothing else pays for it.
"""
import asyncio
import io
from datetime import datetime

import matplotlib

matplotlib.use("Agg")                     # no display on the VM
import matplotlib.pyplot as plt          # noqa: E402

import standalone_monitor as mon         # noqa: E402

BARS = 90                                 # 15 days of 4H candles

UP, DOWN = "#1baf7a", "#e34948"           # validated categorical greens/reds
DEMAND, SUPPLY = "#1baf7a", "#e34948"
TEXT, MUTED, GRID, BG = "#0b0b0b", "#52514e", "#ecebe7", "#fcfcfb"


def _draw(symbol: str, candles: list, read: dict, position: dict = None) -> bytes:
    candles = candles[-BARS:]
    fig, ax = plt.subplots(figsize=(9, 5), dpi=130)
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)

    for i, c in enumerate(candles):
        o, h, lo, cl = (float(c[k]) for k in ("open", "high", "low", "close"))
        color = UP if cl >= o else DOWN
        ax.vlines(i, lo, h, color=color, linewidth=0.8)
        ax.add_patch(plt.Rectangle((i - 0.32, min(o, cl)), 0.64, max(abs(cl - o), 1e-9),
                                   color=color, linewidth=0))

    n = len(candles)
    for zone, color, name in ((read.get("demand"), DEMAND, "demand"),
                              (read.get("supply"), SUPPLY, "supply")):
        if zone:
            ax.axhspan(zone["bottom"], zone["top"], color=color, alpha=0.13, linewidth=0)
            ax.text(n + 0.5, (zone["bottom"] + zone["top"]) / 2,
                    f"{name} {zone['bottom']:g}-{zone['top']:g}", va="center",
                    fontsize=8, color=MUTED)

    price = read["price"]
    ax.axhline(price, color=TEXT, linewidth=0.8, alpha=0.6)
    ax.text(n + 0.5, price, f"now {price:g}", va="center", fontsize=8, color=TEXT)

    if position:
        entry, stop = position["entry"], position.get("trail_stop") or position["stop"]
        dist = abs(position["entry"] - position["stop"])
        long = position["direction"] == "long"
        target = entry + 2 * dist if long else entry - 2 * dist
        for level, label in ((entry, "entry"), (stop, "stop"), (target, "1:2")):
            ax.axhline(level, color=MUTED, linewidth=1, linestyle="--")
            ax.text(-1, level, f"{label} {level:g}", va="bottom", ha="left",
                    fontsize=8, color=MUTED)

    step = max(1, n // 6)
    ax.set_xticks(range(0, n, step))
    ax.set_xticklabels([datetime.fromisoformat(candles[i]["open_time"]).strftime("%d %b")
                        if isinstance(candles[i].get("open_time"), str) else ""
                        for i in range(0, n, step)], fontsize=8, color=MUTED)
    ax.tick_params(axis="y", labelsize=8, colors=MUTED)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.set_xlim(-2, n + 14)
    trend = f"1D {read.get('trend_1d')} · 4H {read.get('trend_4h')} · 1H {read.get('trend_1h')}"
    ax.set_title(f"{symbol}  4H  ({trend})", loc="left", fontsize=11, color=TEXT)

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", facecolor=BG)
    plt.close(fig)
    return buf.getvalue()


def build_chart(symbol: str, positions: list) -> bytes:
    read = asyncio.run(mon.check_symbol(symbol))
    pos = next((p for p in positions if p["symbol"] == symbol and not p.get("closed")), None)
    return _draw(symbol, read["candles_4h"], read, pos)
