import os
from dotenv import load_dotenv

load_dotenv()


def _get_float(key: str, default: float) -> float:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return float(val)
    except ValueError:
        return default


def _get_int(key: str, default: int) -> int:
    val = os.getenv(key)
    if val is None:
        return default
    try:
        return int(val)
    except ValueError:
        return default


ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")
TELEGRAM_BOT_TOKEN: str = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID: str = os.getenv("TELEGRAM_CHAT_ID", "")
PORTFOLIO_FILE: str = os.getenv("PORTFOLIO_FILE", "portfolio.json")
CHECK_INTERVAL_MINUTES: int = _get_int("CHECK_INTERVAL_MINUTES", 60)
MIN_TVL_USD: float = _get_float("MIN_TVL_USD", 50_000_000)
MIN_APY_IMPROVEMENT: float = _get_float("MIN_APY_IMPROVEMENT", 2.0)
RISK_TOLERANCE: str = os.getenv("RISK_TOLERANCE", "medium")

SUPPORTED_CHAINS = {"ethereum", "arbitrum", "base", "polygon", "bsc"}

RISK_TOLERANCE_THRESHOLDS = {
    "low": 3,
    "medium": 6,
    "high": 9,
}
