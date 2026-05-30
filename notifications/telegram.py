import logging
from typing import Any

import requests

import config

logger = logging.getLogger(__name__)

_BASE_URL = "https://api.telegram.org/bot{token}/sendMessage"


def send_message(text: str) -> bool:
    """
    Send a plain-text (HTML-formatted) message to the configured Telegram chat.
    Returns True on success.
    """
    if not config.TELEGRAM_BOT_TOKEN or not config.TELEGRAM_CHAT_ID:
        logger.warning("Telegram credentials not configured; skipping notification")
        return False

    url = _BASE_URL.format(token=config.TELEGRAM_BOT_TOKEN)
    payload = {
        "chat_id": config.TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }

    try:
        response = requests.post(url, json=payload, timeout=15)
        response.raise_for_status()
        return True
    except requests.RequestException as exc:
        logger.error("Failed to send Telegram message: %s", exc)
        return False


def send_opportunity_alert(
    opportunity: dict[str, Any],
    current_position: dict[str, Any],
) -> bool:
    """
    Alert the user that a better yield opportunity exists compared to a held position.
    """
    current_apy: float = current_position.get("entry_apy", 0)
    new_apy: float = opportunity.get("apy", 0)
    apy_gain: float = new_apy - current_apy

    amount_usd: float = current_position.get("amount_usd", 10_000)
    monthly_gain_current = amount_usd * (current_apy / 100) / 12
    monthly_gain_new = amount_usd * (new_apy / 100) / 12
    monthly_delta = monthly_gain_new - monthly_gain_current

    # Also show monthly gain for a hypothetical $10k position when the user
    # hasn't specified a position size
    monthly_10k = 10_000 * (new_apy / 100) / 12

    chain = opportunity.get("chain", "?").upper()
    project = opportunity.get("project", "?")
    symbol = opportunity.get("symbol", "?")
    risk_score = opportunity.get("risk_score", "?")
    risk_summary = opportunity.get("risk_summary", "")

    current_project = current_position.get("project", "?")
    current_symbol = current_position.get("symbol", "?")
    current_risk = opportunity.get("risk_score", "?")

    lines = [
        "🚀 <b>Yield Opportunity Alert</b>",
        "",
        "<b>Current Position</b>",
        f"  Protocol: {current_project}  |  Pool: {current_symbol}",
        f"  APY: <b>{current_apy:.2f}%</b>",
        f"  Chain: {current_position.get('chain', '?').upper()}",
        "",
        "<b>Better Opportunity Found</b>",
        f"  Protocol: {project}  |  Pool: {symbol}",
        f"  Chain: {chain}",
        f"  APY: <b>{new_apy:.2f}%</b>  (+{apy_gain:.2f}% vs current)",
        f"  TVL: ${opportunity.get('tvlUsd', 0):,.0f}",
        f"  Risk Score: {risk_score}/10",
        f"  Risk Note: {risk_summary}",
        "",
        "<b>Estimated Monthly Gains</b>",
        f"  On ${amount_usd:,.0f} position:",
        f"    Current: ${monthly_gain_current:,.2f}/mo → New: ${monthly_gain_new:,.2f}/mo",
        f"    Delta: +${monthly_delta:,.2f}/mo",
        f"  On $10,000 reference: ${monthly_10k:,.2f}/mo",
    ]

    return send_message("\n".join(lines))


def send_daily_summary(report: dict[str, Any]) -> bool:
    """
    Send a portfolio & scan overview to the Telegram channel.
    """
    positions: list[dict[str, Any]] = report.get("portfolio", [])
    top_opps: list[dict[str, Any]] = report.get("top_opportunities", [])
    pools_scanned: int = report.get("pools_scanned", 0)
    candidates: int = report.get("candidates_assessed", 0)
    alerts: int = report.get("alerts_sent", 0)

    lines = [
        "📊 <b>DeFi Yield Monitor — Summary</b>",
        "",
        f"  Pools scanned: {pools_scanned:,}",
        f"  Candidates assessed: {candidates}",
        f"  Alerts sent: {alerts}",
        "",
    ]

    if positions:
        lines.append("<b>Current Portfolio</b>")
        total_usd = 0.0
        for pos in positions:
            amount = pos.get("amount_usd", 0)
            total_usd += amount
            lines.append(
                f"  • {pos.get('project', '?')} / {pos.get('symbol', '?')}"
                f"  [{pos.get('chain', '?').upper()}]"
                f"  ${amount:,.0f}  @  {pos.get('entry_apy', 0):.2f}% APY"
            )
        lines.append(f"  Total deployed: <b>${total_usd:,.0f}</b>")
    else:
        lines.append("<i>No portfolio positions tracked.</i>")

    if top_opps:
        lines += ["", "<b>Top Opportunities (risk-adjusted)</b>"]
        for i, opp in enumerate(top_opps[:5], 1):
            lines.append(
                f"  {i}. {opp.get('project', '?')} / {opp.get('symbol', '?')}"
                f"  [{opp.get('chain', '?').upper()}]"
                f"  APY {opp.get('apy', 0):.2f}%"
                f"  Risk {opp.get('risk_score', '?')}/10"
            )

    return send_message("\n".join(lines))
