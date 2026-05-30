import json
import logging
from typing import Any

import anthropic

import config

logger = logging.getLogger(__name__)

_client: anthropic.Anthropic | None = None


def _get_client() -> anthropic.Anthropic:
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)
    return _client


_SYSTEM_PROMPT = """You are a DeFi risk analyst. When given pool data, assess its risk objectively.
Respond ONLY with a valid JSON object — no markdown fences, no extra text.
The JSON must have exactly these keys:
- "risk_score": integer 1–10 (1 = safest, 10 = riskiest)
- "risks": array of short risk strings (each ≤ 15 words)
- "summary": one sentence summarising the overall risk profile
"""

_USER_TEMPLATE = """Assess the risk of this DeFi yield pool:

Pool ID: {pool}
Project: {project}
Chain: {chain}
Symbol: {symbol}
TVL: ${tvlUsd:,.0f}
Current APY: {apy:.2f}%
30-day Mean APY: {apyMean30d}
7-day Volume: {volumeUsd7d}
IL Risk: {ilRisk}
Exposure: {exposure}

Consider:
1. Contract risk — larger TVL and stable 30d APY suggest more battle-tested code.
2. Impermanent loss risk — use the ilRisk field ("no", "low", "medium", "high").
3. Liquidity risk — low 7d volume means harder to exit positions.
4. Chain risk — newer or less-audited chains carry additional smart-contract risk.
5. Sustainability — extreme APY divergence from 30d mean may indicate temporary incentives.

Return only the JSON object.
"""


def assess_risk(pool_data: dict[str, Any]) -> dict[str, Any]:
    """
    Call Claude to assess the risk of a DeFi pool.

    Returns a dict with keys: risk_score (int 1-10), risks (list[str]), summary (str).
    Falls back to risk_score=5 on any error.
    """
    default_result: dict[str, Any] = {
        "risk_score": 5,
        "risks": ["Unable to assess — default risk score applied"],
        "summary": "Risk assessment unavailable; treat with caution.",
    }

    apy_mean = pool_data.get("apyMean30d")
    volume = pool_data.get("volumeUsd7d")
    tvl = pool_data.get("tvlUsd", 0)

    prompt = _USER_TEMPLATE.format(
        pool=pool_data.get("pool", "unknown"),
        project=pool_data.get("project", "unknown"),
        chain=pool_data.get("chain", "unknown"),
        symbol=pool_data.get("symbol", "unknown"),
        tvlUsd=tvl,
        apy=pool_data.get("apy", 0),
        apyMean30d=f"{apy_mean:.2f}%" if apy_mean is not None else "N/A",
        volumeUsd7d=f"${volume:,.0f}" if volume is not None else "N/A",
        ilRisk=pool_data.get("ilRisk") or "unknown",
        exposure=pool_data.get("exposure") or "unknown",
    )

    try:
        client = _get_client()
        message = client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": prompt}],
        )
        raw_text = message.content[0].text.strip()
    except anthropic.APIError as exc:
        logger.error("Claude API error during risk assessment: %s", exc)
        return default_result
    except Exception as exc:
        logger.error("Unexpected error during risk assessment: %s", exc)
        return default_result

    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        # Attempt to extract a JSON object if the model wrapped it in prose
        start = raw_text.find("{")
        end = raw_text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                parsed = json.loads(raw_text[start:end])
            except json.JSONDecodeError:
                logger.warning("Could not parse Claude risk response for pool %s", pool_data.get("pool"))
                return default_result
        else:
            logger.warning("No JSON object found in Claude response for pool %s", pool_data.get("pool"))
            return default_result

    risk_score = parsed.get("risk_score", 5)
    if not isinstance(risk_score, int) or not (1 <= risk_score <= 10):
        try:
            risk_score = max(1, min(10, int(risk_score)))
        except (TypeError, ValueError):
            risk_score = 5

    return {
        "risk_score": risk_score,
        "risks": parsed.get("risks", []),
        "summary": parsed.get("summary", ""),
    }
