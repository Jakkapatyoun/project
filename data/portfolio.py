import json
import logging
from datetime import date
from typing import Any

import config

logger = logging.getLogger(__name__)


def load() -> list[dict[str, Any]]:
    """Load portfolio positions from the JSON file. Returns empty list if file absent."""
    try:
        with open(config.PORTFOLIO_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            if isinstance(data, list):
                return data
            logger.warning("Portfolio file has unexpected format; returning empty list")
            return []
    except FileNotFoundError:
        return []
    except (json.JSONDecodeError, OSError) as exc:
        logger.error("Failed to read portfolio file: %s", exc)
        return []


def save(positions: list[dict[str, Any]]) -> None:
    """Persist portfolio positions to the JSON file."""
    try:
        with open(config.PORTFOLIO_FILE, "w", encoding="utf-8") as fh:
            json.dump(positions, fh, indent=2, default=str)
    except OSError as exc:
        logger.error("Failed to save portfolio file: %s", exc)


def add_position(
    pool_id: str,
    project: str,
    chain: str,
    symbol: str,
    amount_usd: float,
    entry_apy: float,
    entry_date: str | None = None,
) -> dict[str, Any]:
    """Add a new position and persist. Returns the new position dict."""
    positions = load()

    new_pos: dict[str, Any] = {
        "pool_id": pool_id,
        "project": project,
        "chain": chain,
        "symbol": symbol,
        "amount_usd": amount_usd,
        "entry_apy": entry_apy,
        "entry_date": entry_date or str(date.today()),
    }
    positions.append(new_pos)
    save(positions)
    logger.info("Added position: %s / %s  $%,.0f @ %.2f%%", project, symbol, amount_usd, entry_apy)
    return new_pos


def remove_position(pool_id: str) -> bool:
    """Remove position by pool_id. Returns True if a position was removed."""
    positions = load()
    original_len = len(positions)
    positions = [p for p in positions if p.get("pool_id") != pool_id]

    if len(positions) == original_len:
        logger.warning("No position found with pool_id=%s", pool_id)
        return False

    save(positions)
    logger.info("Removed position with pool_id=%s", pool_id)
    return True


def get_all() -> list[dict[str, Any]]:
    """Return all current portfolio positions."""
    return load()
