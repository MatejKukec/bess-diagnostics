"""Grounds POST /api/ask answers in live telemetry — never a pre-trained model.

Two paths, matching dev-plan §Day 3 AM:
- MVP (always available): `pattern_match_answer` keys off whichever method is
  currently flagged, using the same plain-language message/action text the
  Details drill-down already shows — no jargon, no method codes, per FINAL
  spec §5.2.
- Stretch (only if `ANTHROPIC_API_KEY` is set): `_ask_claude` forwards the
  question + a telemetry snapshot to the Claude API, constrained to that
  snapshot by the system prompt. Any failure (missing key, network, bad
  JSON) falls straight back to the pattern-matched path — POST /api/ask
  always returns 200 with a grounded answer, never a 500 from the LLM leg.
"""

import json

import httpx

from .config import settings
from .models import HealthScore, Method

ANTHROPIC_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_MODEL = "claude-sonnet-5"
ANTHROPIC_VERSION = "2023-06-01"
LLM_TIMEOUT_S = 8.0
LLM_MAX_TOKENS = 400

# Ordered most-specific-first per method so a multi-word phrase wins over a
# generic one before a later method's generic word gets a chance to match.
_KEYWORDS: dict[str, tuple[str, ...]] = {
    "m1": ("cell health", "state of health", "soh", "battery health"),
    "m2": ("capacity", "fade"),
    "m3": ("thermal aging", "calendar aging", "heat aging"),
    "m4": ("pack temperature", "overheat", "running hot", "temperature", "temp"),
    "m5": ("internal resistance", "resistance"),
    "m6": ("cycle life", "cycling", "depth of discharge", "dod", "cycles"),
    "m7": ("remaining life", "remaining useful life", "rul", "replace"),
    "m8": ("cell balance", "imbalance", "out of balance", "voltage spread", "cell"),
    "m9": ("solar", "pv", "panel", "soiling", "performance ratio"),
}


def _band(score: int) -> str:
    """Mirrors mobile's format.ts bandFor() — thresholds are FINAL spec §3.2, public."""
    if score >= 90:
        return "Excellent"
    if score >= 70:
        return "Good"
    if score >= 50:
        return "Watch"
    return "Fault"


def _keyword_match(question: str) -> str | None:
    q = question.lower()
    for method_id, phrases in _KEYWORDS.items():
        if any(p in q for p in phrases):
            return method_id
    return None


def pattern_match_answer(question: str, methods: list[Method], health: HealthScore) -> tuple[str, list[str]]:
    by_id = {m.id: m for m in methods}
    flagged = [m for m in methods if m.watch]

    method = by_id.get(_keyword_match(question) or "")
    if method is None:
        method = flagged[0] if flagged else None

    if method is not None:
        answer = f"{method.message} Current reading: {method.value} ({method.range_label}). {method.action}"
        return answer, [method.short]

    answer = (
        f"Overall health score is {health.score}/100 ({_band(health.score)}) — "
        "no methods are currently flagged. Everything's tracking normally."
    )
    return answer, ["Health Score"]


def _snapshot(methods: list[Method], health: HealthScore) -> str:
    lines = [f"Health score: {health.score}/100 ({_band(health.score)})."]
    for m in methods:
        state = "WATCH" if m.watch else "ok"
        lines.append(f"- {m.short} [{state}]: {m.value}, {m.range_label}. {m.message}")
    return "\n".join(lines)


_SYSTEM_PROMPT_TEMPLATE = (
    "You are the diagnostics assistant inside a home battery storage (BESS) app. "
    "Answer the homeowner's question using ONLY the telemetry snapshot below — never "
    "invent numbers or methods that aren't listed. Keep the answer to 2-3 plain-language "
    'sentences, no jargon, no method codes (say "cell balance", never "M8"). '
    "Respond with JSON only, no markdown fences, no prose outside the JSON: "
    '{{"answer": "...", "citations": ["<short name>", ...]}}. '
    'Citations must be exact short names from the snapshot below, or "Health Score" if '
    "referencing the overall score.\n\nTelemetry snapshot:\n{snapshot}"
)


async def _ask_claude(question: str, methods: list[Method], health: HealthScore) -> tuple[str, list[str]] | None:
    if not settings.anthropic_api_key:
        return None
    system = _SYSTEM_PROMPT_TEMPLATE.format(snapshot=_snapshot(methods, health))
    try:
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT_S) as client:
            r = await client.post(
                ANTHROPIC_URL,
                headers={
                    "x-api-key": settings.anthropic_api_key,
                    "anthropic-version": ANTHROPIC_VERSION,
                    "content-type": "application/json",
                },
                json={
                    "model": ANTHROPIC_MODEL,
                    "max_tokens": LLM_MAX_TOKENS,
                    "system": system,
                    "messages": [{"role": "user", "content": question}],
                },
            )
            r.raise_for_status()
            body = r.json()
        text = next(block["text"] for block in body["content"] if block["type"] == "text")
        parsed = json.loads(text)
        return str(parsed["answer"]), [str(c) for c in parsed["citations"]]
    except Exception:
        # lean: network error, bad key, timeout, or malformed JSON all fall back
        # to the pattern-matched answer — never a 500 from the LLM leg.
        return None


async def answer_question(question: str, methods: list[Method], health: HealthScore) -> tuple[str, list[str]]:
    llm_result = await _ask_claude(question, methods, health)
    if llm_result is not None:
        return llm_result
    return pattern_match_answer(question, methods, health)
