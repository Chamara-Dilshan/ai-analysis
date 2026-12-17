"""The Docs/18 collector.

Its whole value is a year from now, which means a quiet failure costs twelve
months and is only noticed when the data is wanted. So the tests are about the
ways it could lose data silently: re-appending what it already has, dropping
rows it should keep, corrupting the file it writes, and reporting success on a
run that collected nothing.
"""
import json

import collect as col

T0 = 1_700_000_000_000


def _rows(n, start=T0, step=col.PERIOD_MS, **fields):
    return [{"timestamp": start + i * step, "sumOpenInterest": str(100 + i), **fields}
            for i in range(n)]


def test_only_rows_newer_than_the_file_are_kept():
    rows = _rows(5)
    fresh = col.new_rows(rows, T0 + 2 * col.PERIOD_MS, "BTCUSDT")
    assert [r["t"] for r in fresh] == [T0 + 3 * col.PERIOD_MS, T0 + 4 * col.PERIOD_MS]
    assert all(r["symbol"] == "BTCUSDT" for r in fresh)
    assert "timestamp" not in fresh[0], "timestamp is renamed to t, not duplicated"


def test_an_empty_file_keeps_everything():
    assert len(col.new_rows(_rows(5), -1, "ETHUSDT")) == 5


def test_rows_are_sorted_and_unparseable_ones_dropped():
    rows = list(reversed(_rows(3))) + [{"no_timestamp": 1}, {"timestamp": "bad"}]
    fresh = col.new_rows(rows, -1, "XRPUSDT")
    assert [r["t"] for r in fresh] == sorted(r["t"] for r in fresh)
    assert len(fresh) == 3


def test_appending_twice_does_not_duplicate(tmp_path):
    path = tmp_path / "BTCUSDT.jsonl"
    col.append(path, col.new_rows(_rows(5), col.last_timestamp(path), "BTCUSDT"))
    first = path.read_text(encoding="utf-8")
    col.append(path, col.new_rows(_rows(5), col.last_timestamp(path), "BTCUSDT"))
    assert path.read_text(encoding="utf-8") == first, "a second run re-appended old rows"
    assert len(col.read_timestamps(path)) == 5


def test_a_later_run_extends_the_same_file(tmp_path):
    path = tmp_path / "BTCUSDT.jsonl"
    col.append(path, col.new_rows(_rows(5), -1, "BTCUSDT"))
    later = _rows(5, start=T0 + 3 * col.PERIOD_MS)        # overlapping window
    col.append(path, col.new_rows(later, col.last_timestamp(path), "BTCUSDT"))
    ts = col.read_timestamps(path)
    assert len(ts) == len(set(ts)) == 8, "the overlap must be deduped, not dropped"


def test_last_timestamp_reads_the_tail_of_a_long_file(tmp_path):
    path = tmp_path / "BTCUSDT.jsonl"
    col.append(path, col.new_rows(_rows(900), -1, "BTCUSDT"))
    assert path.stat().st_size > 4096, "the file must exceed the tail window"
    assert col.last_timestamp(path) == T0 + 899 * col.PERIOD_MS


def test_last_timestamp_of_a_missing_or_empty_file(tmp_path):
    assert col.last_timestamp(tmp_path / "nope.jsonl") == -1
    empty = tmp_path / "empty.jsonl"
    empty.write_text("", encoding="utf-8")
    assert col.last_timestamp(empty) == -1


def test_every_line_is_valid_json(tmp_path):
    path = tmp_path / "BTCUSDT.jsonl"
    col.append(path, col.new_rows(_rows(3), -1, "BTCUSDT"))
    for line in path.read_text(encoding="utf-8").splitlines():
        json.loads(line)


def test_coverage_counts_missing_hours_and_gaps():
    ts = [T0 + i * col.PERIOD_MS for i in range(10)]
    clean = col.coverage(ts)
    assert clean["rows"] == 10 and clean["gaps"] == 0 and clean["missing"] == 0

    holed = ts[:3] + ts[8:]                                # five hours lost
    c = col.coverage(holed)
    assert c["rows"] == 5
    assert c["missing"] == 5
    assert c["gaps"] == 1, "a run of missing hours is one gap, not five"


def test_a_single_missing_hour_is_tolerated():
    ts = [T0 + i * col.PERIOD_MS for i in range(10) if i != 4]
    assert col.coverage(ts)["gaps"] == 0, "Binance drops the odd hour; that is not a gap"


def test_reserved_beds_are_collected_but_marked():
    assert "THETAUSDT" in col.SYMBOLS and "MKRUSDT" in col.SYMBOLS
    assert col.RESERVED == {"THETAUSDT", "GRTUSDT", "CRVUSDT", "SNXUSDT", "COMPUSDT",
                            "MKRUSDT", "YFIUSDT", "ENJUSDT", "ZILUSDT", "EGLDUSDT"}
    assert not col.RESERVED & set(col.SYMBOLS[:10]), "spent beds must not be marked reserved"


def test_a_run_that_adds_nothing_is_not_a_failure():
    """Cron fires more often than Binance publishes and the fetch window
    overlaps by weeks, so zero new rows is the normal case. Only a record that
    has stopped advancing is a failure."""
    now = T0 + 10 * col.PERIOD_MS
    assert not col.is_stale(now - 2 * 3_600_000, now)
    assert not col.is_stale(now, now)


def test_a_record_that_stops_advancing_is_a_failure():
    now = T0 + 10 * col.PERIOD_MS
    assert col.is_stale(now - 7 * 3_600_000, now)
    assert col.is_stale(-1, now), "no data at all must fail loudly"
