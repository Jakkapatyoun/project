import logging
import time
from typing import Any

import schedule

import config
from agents import risk_agent
from data import defi_llama, portfolio
from notifications import telegram

logger = logging.getLogger(__name__)

_CHAIN_ALIASES = {
    "ethereum": "ethereum",
    "eth": "ethereum",
    "arbitrum": "arbitrum",
    "base": "base",
    "polygon": "polygon",
    "matic": "polygon",
    "bsc": "bsc",
    "binance": "bsc",
}

TOP_POOLS_PER_CHAIN = 5


def _normalise_chain(chain: str) -> str | None:
    """Map raw chain name to one of the supported canonical names, or None."""
    return _CHAIN_ALIASES.get(chain.lower())


def _risk_adjusted_score(apy: float, risk_score: int) -> float:
    """Higher is better. Avoids division by zero."""
    return apy / max(risk_score, 1)


class MonitorAgent:
    def run_once(self) -> dict[str, Any]:
        """
        Full scan cycle:
        1. Fetch pools from DefiLlama
        2. Filter by supported chains
        3. Select top-5 per chain by APY
        4. Assess risk via Claude
        5. Compare against portfolio positions
        6. Send Telegram alerts for superior opportunities
        7. Return summary report
        """
        logger.info("Starting monitor cycle")

        all_pools = defi_llama.fetch_pools()
        if not all_pools:
            logger.warning("No pools returned from DefiLlama; aborting cycle")
            return {"status": "no_data", "opportunities": [], "portfolio": []}

        # Group by canonical chain
        by_chain: dict[str, list[dict[str, Any]]] = {}
        for pool in all_pools:
            canon = _normalise_chain(pool["chain"])
            if canon is None:
                continue
            by_chain.setdefault(canon, []).append(pool)

        # Select top-N per chain, sorted by APY descending
        candidates: list[dict[str, Any]] = []
        for chain, pools in by_chain.items():
            top = sorted(pools, key=lambda p: p["apy"], reverse=True)[:TOP_POOLS_PER_CHAIN]
            candidates.extend(top)

        logger.info("Assessing risk for %d candidate pools", len(candidates))

        assessed: list[dict[str, Any]] = []
        for pool in candidates:
            risk_result = risk_agent.assess_risk(pool)
            enriched = {
                **pool,
                "risk_score": risk_result["risk_score"],
                "risks": risk_result["risks"],
                "risk_summary": risk_result["summary"],
                "risk_adjusted_score": _risk_adjusted_score(pool["apy"], risk_result["risk_score"]),
            }
            assessed.append(enriched)
            logger.debug(
                "Pool %s | APY %.2f%% | risk %d | RA-score %.2f",
                pool["pool"],
                pool["apy"],
                risk_result["risk_score"],
                enriched["risk_adjusted_score"],
            )

        # Sort by risk-adjusted score descending
        assessed.sort(key=lambda p: p["risk_adjusted_score"], reverse=True)

        positions = portfolio.get_all()
        max_risk = config.RISK_TOLERANCE_THRESHOLDS.get(config.RISK_TOLERANCE, 6)

        alerts_sent = 0
        for opportunity in assessed:
            if opportunity["risk_score"] > max_risk:
                continue

            for position in positions:
                apy_gain = opportunity["apy"] - position["entry_apy"]
                if apy_gain < config.MIN_APY_IMPROVEMENT:
                    continue

                # Only suggest if the new pool is on the same chain or the improvement justifies switching
                if (
                    opportunity["chain"] == position.get("chain")
                    or apy_gain >= config.MIN_APY_IMPROVEMENT * 2
                ):
                    telegram.send_opportunity_alert(opportunity, position)
                    alerts_sent += 1

        # Build report
        report: dict[str, Any] = {
            "status": "ok",
            "pools_scanned": len(all_pools),
            "candidates_assessed": len(assessed),
            "top_opportunities": assessed[:10],
            "portfolio": positions,
            "alerts_sent": alerts_sent,
        }

        telegram.send_daily_summary(report)
        logger.info(
            "Cycle complete — %d pools scanned, %d assessed, %d alerts sent",
            len(all_pools),
            len(assessed),
            alerts_sent,
        )
        return report

    def run_loop(self) -> None:
        """Block forever, running run_once() on the configured interval."""
        logger.info(
            "Starting monitor loop — interval %d minutes", config.CHECK_INTERVAL_MINUTES
        )

        # Run immediately on startup
        self.run_once()

        schedule.every(config.CHECK_INTERVAL_MINUTES).minutes.do(self.run_once)

        while True:
            schedule.run_pending()
            time.sleep(30)
