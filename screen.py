"""A bench for testing many strategy ideas on one cost model (Docs/16).

The point is NOT to find the best row in the table. Testing K ideas and keeping
the winner is how noise gets promoted, and this project has watched that happen
six times. The point is to test a list fixed in advance, show every result
including the failures, and hold survivors to a threshold corrected for how many
were tried - so the table reports its own multiple-testing cost instead of
hiding it.

Every candidate shares the volatility targeting, fees and funding of
`trend_backtest.position_for`, so the numbers are comparable to each other and
to Docs/14 and Docs/15. A candidate is a `signal(ctx, prev) -> -1 | 0 | +1`
and a warm-up length, where ctx carries the closes and whatever else the bench
has aligned to the same days - taker flow, funding, breadth, weekday.

    python screen.py --bed development
"""
import argparse
import asyncio
import datetime as dt
import math
import statistics as st

import trend_backtest as tb

ALPHA = 0.05            # before correction
DEV_BAR_T = 2.0         # Docs/09's raw bar, shown for comparison


# --------------------------------------------------------------------------
# Signals. Each is (warmup, fn). fn sees closes up to and including the signal
# day and the previous position; it returns a direction, never a size.
# --------------------------------------------------------------------------
def _sma(closes, n):
    return sum(closes[-n:]) / n


def tsmom(n):
    def fn(ctx, prev):
        c = ctx["closes"]
        return 1.0 if c[-1] > c[-1 - n] else -1.0
    return n + 1, fn


def donchian(n):
    """Breakout that holds: long on a new n-day high, short on a new n-day low,
    otherwise keep what it had. The classic turtle rule."""
    def fn(ctx, prev):
        c = ctx["closes"]
        window = c[-1 - n:-1]
        if c[-1] >= max(window):
            return 1.0
        if c[-1] <= min(window):
            return -1.0
        return 1.0 if prev > 0 else (-1.0 if prev < 0 else 0.0)
    return n + 2, fn


def ma_cross(fast, slow):
    def fn(ctx, prev):
        c = ctx["closes"]
        return 1.0 if _sma(c, fast) > _sma(c, slow) else -1.0
    return slow + 1, fn


def reversion(n):
    """Fade the last n days. The opposite bet to tsmom(n)."""
    def fn(ctx, prev):
        c = ctx["closes"]
        return -1.0 if c[-1] > c[-1 - n] else 1.0
    return n + 1, fn


def tsmom_calm(n, quiet=250, mult=1.3):
    """tsmom(n), but flat while volatility is high. Trend systems are usually
    said to suffer in turbulent markets; this is that claim, made testable."""
    def fn(ctx, prev):
        closes = ctx["closes"]
        rets = [closes[i] / closes[i - 1] - 1 for i in range(len(closes) - quiet, len(closes))]
        recent = st.pstdev(rets[-tb.VOL_WINDOW:])
        typical = st.median([st.pstdev(rets[i:i + tb.VOL_WINDOW])
                             for i in range(0, len(rets) - tb.VOL_WINDOW, 10)])
        if typical > 0 and recent > mult * typical:
            return 0.0
        return 1.0 if closes[-1] > closes[-1 - n] else -1.0
    return max(n, quiet) + 1, fn


CANDIDATES = {
    # Trend, one idea at five horizons - NOT five independent shots.
    "tsmom 7d":        tsmom(7),
    "tsmom 14d":       tsmom(14),
    "tsmom 30d":       tsmom(30),
    "tsmom 60d":       tsmom(60),
    "tsmom 90d":       tsmom(90),
    # Breakout: the same family entered differently, and it can sit flat.
    "donchian 20d":    donchian(20),
    "donchian 55d":    donchian(55),
    # Moving-average crossover: trend with a smoothed trigger.
    "ma cross 10/50":  ma_cross(10, 50),
    "ma cross 20/100": ma_cross(20, 100),
    # Reversion: the opposite bet, at two horizons.
    "reversion 1d":    reversion(1),
    "reversion 5d":    reversion(5),
    # Trend with a volatility regime filter.
    "tsmom 30d calm":  tsmom_calm(30),
}




# --------------------------------------------------------------------------
# Docs/17: families that are not trend. Each reads a channel the bench aligns
# to the same days - taker flow from the klines themselves, funding from the
# settlement history, breadth across the bed, the weekday from the candle.
# --------------------------------------------------------------------------
def taker_flow(n):
    """Aggressive buying as a share of volume. Binance puts taker-buy base
    volume in every kline, so unlike open interest this has full history."""
    def fn(ctx, prev):
        share = [x for x in ctx["taker"][-n:] if x is not None]
        if len(share) < n:
            return None
        return 1.0 if sum(share) / len(share) > 0.5 else -1.0
    return n + 1, fn


def taker_divergence(n=7):
    """Flow against price: heavy buying while price falls is the claim that
    order flow leads, not follows. Flat when flow and price agree, which is
    what the plain taker-flow candidates already cover."""
    def fn(ctx, prev):
        share = [x for x in ctx["taker"][-n:] if x is not None]
        c = ctx["closes"]
        if len(share) < n:
            return None
        buying = sum(share) / len(share) > 0.5
        rising = c[-1] > c[-1 - n]
        if buying and not rising:
            return 1.0
        if not buying and rising:
            return -1.0
        return 0.0
    return n + 1, fn


def funding_crowd(n=7, fade=False):
    """Positive funding means longs are paying - the crowd is long. Docs/10
    tested COLLECTING that payment and failed. This is the other claim: that
    the positioning itself says something about price. Both signs are declared,
    because only one of them can be right and neither is obviously so."""
    def fn(ctx, prev):
        rates = [x for x in ctx["funding"][-n:] if x is not None]
        if len(rates) < n:
            return None
        mean = sum(rates) / len(rates)
        if mean == 0:
            return 0.0
        with_crowd = 1.0 if mean > 0 else -1.0
        return -with_crowd if fade else with_crowd
    return n + 1, fn


def breadth(threshold=0.5):
    """Risk-on/risk-off measured across the bed rather than per coin: what
    share of the universe is above its own price 30 days ago."""
    def fn(ctx, prev):
        b = ctx["breadth"][-1]
        if b is None:
            return None
        return 1.0 if b > threshold else -1.0
    return 31, fn


def volume_shock(mult=2.0, window=30):
    """Follow the direction of a day that trades far more than usual, and hold
    it until the next such day. Volume as the trigger, not price."""
    def fn(ctx, prev):
        vols, c = ctx["volume"], ctx["closes"]
        recent = [v for v in vols[-window - 1:-1] if v]
        if len(recent) < window or not vols[-1]:
            return None
        if vols[-1] > mult * (sum(recent) / len(recent)):
            return 1.0 if c[-1] > c[-2] else -1.0
        return prev / abs(prev) if prev else 0.0
    return window + 2, fn


def weekend():
    """The weekend effect, fixed rather than fitted: long on Saturday and
    Sunday, flat the rest of the week. Thin weekend books are supposed to
    drift; this is that claim with a number attached."""
    def fn(ctx, prev):
        return 1.0 if ctx["dow"][-1] >= 5 else 0.0
    return 2, fn


FLOW_CANDIDATES = {
    "taker flow 7d":    taker_flow(7),
    "taker flow 30d":   taker_flow(30),
    "taker divergence": taker_divergence(7),
    "funding crowd":    funding_crowd(7, fade=False),
    "funding fade":     funding_crowd(7, fade=True),
    "breadth":          breadth(),
    "volume shock":     volume_shock(),
    "weekend":          weekend(),
}



# --------------------------------------------------------------------------
# Docs/19: ten candidates chosen to explain the result rather than add variants.
# Four are CONTROLS - they are expected to do well, and a control doing as well
# as the strategy is bad news for the strategy, which is the point of running
# them. A candidate may carry scale=False to turn volatility targeting off.
# --------------------------------------------------------------------------
def always_long():
    """Control. No signal at all, just the bed held long and vol-targeted. If
    this matches the 30-day signal, the signal is decoration on the sizing."""
    def fn(ctx, prev):
        return 1.0
    return 2, fn


def trend_long_flat(n=30):
    """The 30-day signal with the short side removed: long or flat, never
    short. Separates 'trend works' from 'being short in a bear market works'."""
    def fn(ctx, prev):
        c = ctx["closes"]
        return 1.0 if c[-1] > c[-1 - n] else 0.0
    return n + 1, fn


def trend_weekly(n=30):
    """The 30-day signal rebalanced on Mondays only. If daily rebalancing is
    not paying for its turnover, this should match or beat it."""
    def fn(ctx, prev):
        c = ctx["closes"]
        if ctx["dow"][-1] != 0 and prev:
            return 1.0 if prev > 0 else -1.0
        return 1.0 if c[-1] > c[-1 - n] else -1.0
    return n + 1, fn


def zscore_reversion(n=20, k=2.0):
    """Fade a move more than k standard deviations from its own n-day mean.
    Docs/12 killed an ATR-triggered version; this is the normalised one."""
    def fn(ctx, prev):
        c = ctx["closes"][-n:]
        mean = sum(c) / len(c)
        sd = st.pstdev(c)
        if sd <= 0:
            return 0.0
        z = (c[-1] - mean) / sd
        if z > k:
            return -1.0
        if z < -k:
            return 1.0
        return 0.0
    return n + 1, fn


def relative_value(n=20):
    """Long what has lagged the bed's own index over n days. Cross-sectional
    momentum (Docs/11) is this with the sign flipped, and it failed."""
    def fn(ctx, prev):
        c, idx = ctx["closes"], ctx["index"]
        if idx[-1] is None or idx[-1 - n] is None or idx[-1 - n] == 0:
            return None
        mine = c[-1] / c[-1 - n] - 1
        theirs = idx[-1] / idx[-1 - n] - 1
        return 1.0 if mine < theirs else -1.0
    return n + 1, fn


def dual_momentum(n=30):
    """Long only when a coin is above its own n-day price AND beating the bed.
    Absolute and relative strength together, the classic combination."""
    def fn(ctx, prev):
        c, idx = ctx["closes"], ctx["index"]
        if idx[-1] is None or idx[-1 - n] is None or idx[-1 - n] == 0:
            return None
        up = c[-1] > c[-1 - n]
        beating = (c[-1] / c[-1 - n]) > (idx[-1] / idx[-1 - n])
        if up and beating:
            return 1.0
        if not up and not beating:
            return -1.0
        return 0.0
    return n + 1, fn


def index_trend(n=30):
    """Every coin takes its direction from the BED's trend, not its own. If
    this matches the per-coin signal, there is one market, not five."""
    def fn(ctx, prev):
        idx = ctx["index"]
        if idx[-1] is None or idx[-1 - n] is None:
            return None
        return 1.0 if idx[-1] > idx[-1 - n] else -1.0
    return n + 1, fn


def trend_funding_filter(n=30):
    """The 30-day signal, flat whenever funding is paying against the position.
    Docs/10 and Docs/17 both found funding says nothing; this asks whether it
    is at least useful as a veto."""
    def fn(ctx, prev):
        c = ctx["closes"]
        rates = [x for x in ctx["funding"][-7:] if x is not None]
        if len(rates) < 7:
            return None
        direction = 1.0 if c[-1] > c[-1 - n] else -1.0
        mean = sum(rates) / len(rates)
        if direction > 0 and mean > 0:        # long while longs pay
            return 0.0
        if direction < 0 and mean < 0:        # short while shorts pay
            return 0.0
        return direction
    return n + 1, fn


def turn_of_month():
    """Long the last two and first three days of a month, flat otherwise.
    Fixed, not fitted: the dates are the rule, whatever the data says."""
    def fn(ctx, prev):
        day, days_in = ctx["dom"][-1], ctx["dim"][-1]
        return 1.0 if (day <= 3 or day > days_in - 2) else 0.0
    return 2, fn


CONTROL_CANDIDATES = {
    "CONTROL long only":   always_long(),
    "CONTROL trend raw":   (31, tsmom(30)[1]),      # scale=False, set in NO_SCALE
    "trend long or flat":  trend_long_flat(),
    "trend weekly":        trend_weekly(),
    "zscore reversion":    zscore_reversion(),
    "relative value":      relative_value(),
    "dual momentum":       dual_momentum(),
    "index trend":         index_trend(),
    "trend funding veto":  trend_funding_filter(),
    "turn of month":       turn_of_month(),
}

# Candidates run without volatility targeting (Docs/19's sizing control).
NO_SCALE = {"CONTROL trend raw"}


BENCHES = {"trend": CANDIDATES, "flow": FLOW_CANDIDATES,
           "controls": CONTROL_CANDIDATES,
           "all": {**CANDIDATES, **FLOW_CANDIDATES, **CONTROL_CANDIDATES}}


def bonferroni_t(k: int, alpha: float = ALPHA) -> float:
    """Two-sided t threshold for k tests, normal approximation. With ~2,000
    daily observations the t distribution is close enough to normal that the
    difference does not change any verdict here."""
    p = alpha / k / 2
    # Inverse normal CDF, Acklam's rational approximation (plenty accurate here).
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    plow = 0.02425
    if p < plow:
        q = math.sqrt(-2 * math.log(p))
        return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    q = p - 0.5
    r = q * q
    return -(((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
           (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)


async def fetch_bars(symbol: str, s_ms: int, e_ms: int):
    """Daily klines keeping the fields bt.fetch_history drops: base volume and
    taker-buy base volume, which is where order flow lives for the whole
    history. Binance's own taker-ratio endpoint only keeps ~30 days."""
    import backtest as bt
    out, cursor = [], s_ms
    while cursor < e_ms:
        raw = await bt._get_retry("/fapi/v1/klines",
                                  {"symbol": symbol, "interval": "1d",
                                   "startTime": cursor, "endTime": e_ms, "limit": 1500})
        if not raw:
            break
        out.extend(raw)
        cursor = raw[-1][0] + 1
        if len(raw) < 1500:
            break
    import server
    candles, times, volume, taker, dow = [], [], [], [], []
    for k in out:
        vol = float(k[5])
        candles.append({"open_time": server._iso_ms(k[0]), "open": float(k[1]),
                        "high": float(k[2]), "low": float(k[3]), "close": float(k[4]),
                        "volume": vol})
        times.append(k[0])
        volume.append(vol)
        taker.append(float(k[9]) / vol if vol else None)
        dow.append(dt.datetime.fromtimestamp(k[0] / 1000, dt.timezone.utc).weekday())
    return candles, times, volume, taker, dow


def _funding_by_day(times, f_times, f_rates):
    """Funding settled during each candle's own day, aligned to the candle."""
    by_day, out = {}, []
    for t, r in zip(f_times, f_rates, strict=True):
        day = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        by_day[day] = by_day.get(day, 0.0) + r
    for t in times:
        day = dt.datetime.fromtimestamp(t / 1000, dt.timezone.utc).strftime("%Y-%m-%d")
        out.append(by_day.get(day))
    return out


def _index(cache):
    """An equal-weight index of the bed: the mean daily return across whichever
    symbols have one, compounded. Aligned back to each symbol's own candles."""
    rets = {}
    for d in cache.values():
        cs = d["candles"]
        for i in range(1, len(cs)):
            day = cs[i]["open_time"][:10]
            rets.setdefault(day, []).append(cs[i]["close"] / cs[i - 1]["close"] - 1)
    level, series = 1.0, {}
    for day in sorted(rets):
        level *= 1 + sum(rets[day]) / len(rets[day])
        series[day] = level
    for d in cache.values():
        d["index"] = [series.get(c["open_time"][:10]) for c in d["candles"]]


def _calendar(cache):
    """Day of month and days in that month, for the fixed calendar rules."""
    import calendar as cal
    for d in cache.values():
        dom, dim = [], []
        for c in d["candles"]:
            y, m, day = (int(x) for x in c["open_time"][:10].split("-"))
            dom.append(day)
            dim.append(cal.monthrange(y, m)[1])
        d["dom"], d["dim"] = dom, dim


def _breadth(cache, lookback=30):
    """Share of the bed above its own close `lookback` days ago, per date, then
    aligned back to each symbol's own candle index."""
    rising = {}
    for d in cache.values():
        for i, c in enumerate(d["candles"]):
            if i < lookback:
                continue
            day = c["open_time"][:10]
            up = c["close"] > d["candles"][i - lookback]["close"]
            hit, total = rising.get(day, (0, 0))
            rising[day] = (hit + (1 if up else 0), total + 1)
    share = {day: hit / total for day, (hit, total) in rising.items() if total}
    for d in cache.values():
        d["breadth"] = [share.get(c["open_time"][:10]) for c in d["candles"]]


async def run_bed(symbols, start, end, candidates):
    """Every candidate over one bed. History is fetched once per symbol and
    reused, so adding an idea costs compute, not another pull."""
    import backtest as bt
    warm = max(w for w, _ in candidates.values()) + tb.VOL_WINDOW + 5
    s_ms = int((start - dt.timedelta(days=warm)).timestamp() * 1000)
    e_ms = int(end.timestamp() * 1000)

    cache = {}
    for sym in symbols:
        candles, times, volume, taker, dow = await fetch_bars(sym, s_ms, e_ms)
        f_times, f_rates = await bt.fetch_funding_history(sym, s_ms, e_ms)
        cache[sym] = {"candles": candles, "times": times, "f_times": f_times,
                      "f_rates": f_rates, "volume": volume, "taker": taker, "dow": dow,
                      "funding": _funding_by_day(times, f_times, f_rates)}
        print(f"  {sym:9s} {len(candles):5d} daily candles")
    _breadth(cache)
    _index(cache)
    _calendar(cache)

    begin_ms = int(start.timestamp() * 1000)
    results = {}
    for name, (warmup, fn) in candidates.items():
        per = {}
        for sym, d in cache.items():
            per[sym] = tb.build_series(
                d["candles"], d["times"], d["f_times"], d["f_rates"], begin_ms,
                warmup, 0, fn,
                extra={"taker": d["taker"], "funding": d["funding"],
                       "breadth": d["breadth"], "volume": d["volume"], "dow": d["dow"],
                       "index": d["index"], "dom": d["dom"], "dim": d["dim"]},
                scale=name not in NO_SCALE)
        daily = tb.portfolio(per)
        results[name] = tb.stats(daily, "net") if daily else {"n": 0}
        if daily and "buy and hold" not in results:
            results["buy and hold"] = tb.stats(daily, "bh")
    return results


def report(results: dict, cumulative: int = 0) -> None:
    hold = results.pop("buy and hold", None)
    k = len(results)
    bar = bonferroni_t(k)
    rows = sorted(results.items(), key=lambda kv: -(kv[1].get("sharpe") or -9))

    print(f"\n{'candidate':18s} {'days':>5} {'ann':>8} {'Sharpe':>7} {'t':>6} "
          f"{'maxDD':>7}  verdict")
    for name, s in rows:
        if s.get("n", 0) < 2:
            print(f"{name:18s} no data")
            continue
        raw = "raw pass" if s["t"] >= DEV_BAR_T else "-"
        corrected = "SURVIVES" if s["t"] >= bar else raw
        print(f"{name:18s} {s['n']:5d} {100 * s['ann_ret']:+7.1f}% {s['sharpe']:+7.2f} "
              f"{s['t']:+6.2f} {100 * s['mdd']:6.1f}%  {corrected}")
    if hold:
        print(f"{'buy and hold':18s} {hold['n']:5d} {100 * hold['ann_ret']:+7.1f}% "
              f"{hold['sharpe']:+7.2f} {hold['t']:+6.2f} {100 * hold['mdd']:6.1f}%  benchmark")

    passed_raw = sum(1 for _, s in rows if s.get("t", 0) >= DEV_BAR_T)
    passed_corr = sum(1 for _, s in rows if s.get("t", 0) >= bar)
    print(f"\n{k} candidates tested.")
    print(f"  Raw bar (t >= {DEV_BAR_T}): {passed_raw} pass. Expected by chance alone with "
          f"{k} tries: about {k * ALPHA / 2:.1f}.")
    print(f"  Bonferroni bar (t >= {bar:.2f}): {passed_corr} survive.")
    if cumulative and cumulative != k:
        cum_bar = bonferroni_t(cumulative)
        survive = sum(1 for _, s in rows if s.get("t", 0) >= cum_bar)
        print(f"  Across all {cumulative} candidates this project has benched "
              f"(t >= {cum_bar:.2f}): {survive} survive.")
    print("\nSurviving here is permission to pre-register ONE idea and spend ONE")
    print("validation bed on it - not a strategy, and not a result. Two beds remain.")


async def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bed", default="development", choices=list(tb.BEDS))
    ap.add_argument("--bench", default="all", choices=list(BENCHES),
                    help="trend = Docs/16's twelve, flow = Docs/17's eight, all = both")
    ap.add_argument("--start", default="2021-01-01")
    ap.add_argument("--end", default="2026-12-15")
    args = ap.parse_args()
    start = dt.datetime.fromisoformat(args.start).replace(tzinfo=dt.timezone.utc)
    end = dt.datetime.fromisoformat(args.end).replace(tzinfo=dt.timezone.utc)

    candidates = BENCHES[args.bench]
    print(f"SCREEN - {len(candidates)} candidates ({args.bench}), {args.bed} bed, "
          f"{args.start} to {args.end}")
    print("one cost model: vol target 20%, max 3x, fee 0.05%/side, funding charged\n")
    report(await run_bed(tb.BEDS[args.bed], start, end, candidates),
           cumulative=len(BENCHES["all"]))


if __name__ == "__main__":
    asyncio.run(main())
