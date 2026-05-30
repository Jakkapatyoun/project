import logging
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)

YIELDS_URL = "https://yields.llama.fi/pools"
PROTOCOL_URL = "https://api.llama.fi/protocol/{slug}"

_SESSION = requests.Session()
_SESSION.headers.update({"Accept": "application/json"})


def fetch_pools() -> list[dict[str, Any]]:
    """Fetch all yield pools from DefiLlama and return filtered, normalized records."""
    try:
        response = _SESSION.get(YIELDS_URL, timeout=30)
        response.raise_for_status()
    except requests.RequestException as exc:
        logger.error("Failed to fetch DefiLlama pools: %s", exc)
        return []

    raw = response.json()
    pools: list[dict[str, Any]] = raw.get("data", [])

    result: list[dict[str, Any]] = []
    for p in pools:
        tvl = p.get("tvlUsd") or 0
        apy = p.get("apy") or 0

        if tvl < config.MIN_TVL_USD or apy <= 0:
            continue

        result.append({
            "pool": p.get("pool", ""),
            "project": p.get("project", ""),
            "chain": (p.get("chain") or "").lower(),
            "symbol": p.get("symbol", ""),
            "tvlUsd": tvl,
            "apy": apy,
            "apyMean30d": p.get("apyMean30d"),
            "volumeUsd7d": p.get("volumeUsd7d"),
            "ilRisk": p.get("ilRisk"),
            "exposure": p.get("exposure"),
        })

    logger.info("Fetched %d qualifying pools from DefiLlama", len(result))
    return result


def fetch_protocol_info(protocol_slug: str) -> dict[str, Any]:
    """Fetch protocol metadata (audits, age) from DefiLlama."""
    url = PROTOCOL_URL.format(slug=protocol_slug)
    try:
        response = _SESSION.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()
    except requests.RequestException as exc:
        logger.warning("Failed to fetch protocol info for %s: %s", protocol_slug, exc)
        return {}

    return {
        "name": data.get("name", ""),
        "audits": data.get("audits"),
        "audit_links": data.get("audit_links", []),
        "category": data.get("category", ""),
        "chains": data.get("chains", []),
        "twitter": data.get("twitter"),
        "slug": protocol_slug,
    }
