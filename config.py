"""
Settings, from one optional file: config.toml next to the code (or the path in
MONITOR_CONFIG). Copy config.example.toml to start. Every default below is
the live, tested setup, so with no file at all nothing changes.

What is a setting: your account and preferences - capital, risk, leverage,
which coins, how many trades at once, your drawdown lines, the heartbeat hour.

What is NOT a setting: the strategy's tested rules (gates, the 10% fee cap,
2% strict sizing, the 8-hour reversal time stop, the exits). Those were
validated out of sample; changing them belongs in code, behind a test.

Where the journals and state live: MONITOR_DATA_DIR (default: next to the
code). Docker sets it to a volume so data survives container rebuilds.

TOML rather than YAML: Python reads it with the standard library (tomllib),
so there is no extra dependency, and it still allows comments.
"""
import os
import re
import tomllib
from pathlib import Path

HERE = Path(__file__).parent
CONFIG_PATH = Path(os.environ.get("MONITOR_CONFIG", HERE / "config.toml"))
DATA_DIR = Path(os.environ.get("MONITOR_DATA_DIR", HERE))

_SYMBOL = re.compile(r"^[A-Z0-9]{2,15}USDT$")


def _load(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, "rb") as f:
        return tomllib.load(f)


_CFG = _load(CONFIG_PATH)


def get(section: str, key: str, default):
    """A setting, falling back to the default. Wrong types fail at start-up,
    loudly, rather than as a strange trade later."""
    value = _CFG.get(section, {}).get(key, default)
    if isinstance(default, (int, float)) and not isinstance(default, bool):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"config [{section}] {key} must be a number, got {value!r}")
    elif not isinstance(value, type(default)):
        raise ValueError(f"config [{section}] {key} must be {type(default).__name__}, got {value!r}")
    return value


def _between(section, key, value, lo, hi):
    if not lo <= value <= hi:
        raise ValueError(f"config [{section}] {key} = {value} is outside {lo}..{hi}")
    return value


def _symbols(key, default):
    syms = get("coins", key, default)
    bad = [s for s in syms if not isinstance(s, str) or not _SYMBOL.match(s)]
    if bad or not syms:
        raise ValueError(f"config [coins] {key}: not USDT-M symbols: {bad or syms}")
    return list(syms)


# --- [account] -------------------------------------------------------------
CAPITAL = _between("account", "capital", get("account", "capital", 200), 10, 10_000_000)
# The plan's hard cap is 2% per trade; the config can lower it, never raise it.
RISK_PCT = _between("account", "risk_pct", get("account", "risk_pct", 2), 0.1, 2)
LEVERAGE = _between("account", "leverage", get("account", "leverage", 5), 1, 5)

# --- [coins] ---------------------------------------------------------------
REVERSAL_SYMBOLS = _symbols("reversal", ["BTCUSDT", "ETHUSDT", "BNBUSDT"])
CONTINUATION_SYMBOLS = _symbols("continuation",
                                ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"])

# --- [risk] ----------------------------------------------------------------
MAX_OPEN_POSITIONS = int(_between("risk", "max_open_positions",
                                  get("risk", "max_open_positions", 2), 1, 5))
DRAWDOWN_REVIEW_USD = float(get("risk", "drawdown_review_usd", 60.0))
DRAWDOWN_STOP_USD = float(get("risk", "drawdown_stop_usd", 100.0))
if not 0 < DRAWDOWN_REVIEW_USD < DRAWDOWN_STOP_USD:
    raise ValueError("config [risk]: need 0 < drawdown_review_usd < drawdown_stop_usd")

# --- [schedule] ------------------------------------------------------------
HEARTBEAT_HOUR_UTC = int(_between("schedule", "heartbeat_hour_utc",
                                  get("schedule", "heartbeat_hour_utc", 6), 0, 23))
