"""Turn a PageSnapshot into a conversion (CRO) audit via the LLM."""

from __future__ import annotations

from typing import Any

from .llm import complete_json
from .scraper import PageSnapshot

# Categories the audit always reports on, so the UI is predictable.
CATEGORIES = [
    "Headline & Value Proposition",
    "Call-to-Action (CTA)",
    "Trust & Social Proof",
    "Clarity & Messaging",
    "Visual & Structure",
]

_SYSTEM = (
    "You are a senior conversion-rate-optimization (CRO) expert who has audited "
    "thousands of landing pages. You are sharp, specific, and brutally honest, but "
    "every criticism comes with a concrete fix. You never give vague advice like "
    "'improve your headline' — you rewrite it. You only judge what the data shows; "
    "if something is missing, you say so. You ALWAYS respond with valid JSON only, "
    "no prose outside the JSON."
)

# The exact JSON contract. Keeping severity/category enumerated makes the
# frontend rendering trivial and stops the small model from improvising shapes.
_INSTRUCTIONS = f"""\
Analyze the landing page below and return a conversion audit as JSON with EXACTLY this shape:

{{
  "score": <integer 0-100, overall conversion readiness>,
  "verdict": "<one punchy sentence summarizing the page's biggest problem>",
  "findings": [
    {{
      "category": "<one of: {', '.join(CATEGORIES)}>",
      "severity": "<critical | warning | good>",
      "issue": "<what is wrong or right, specific to THIS page>",
      "fix": "<a concrete action they can take today>"
    }}
  ],
  "rewrites": {{
    "headline": "<a stronger headline rewrite, or empty string if you can't tell>",
    "cta": "<a stronger primary CTA button text>",
    "subheadline": "<a supporting subheadline that clarifies the value>"
  }},
  "quick_wins": ["<short actionable bullet>", "<another>", "<another>"]
}}

Rules:
- Return 4 to 6 findings, covering the most important categories first.
- Use "good" severity to acknowledge what works — don't only criticize.
- Be concrete and reference the actual page content (its real headline, CTA text, etc.).
- The score should reflect real conversion readiness, not be generous.
- Output ONLY the JSON object. No markdown, no commentary.
"""


def _coerce(raw: dict[str, Any], snapshot: PageSnapshot) -> dict[str, Any]:
    """Defensive normalization so the frontend always gets a clean shape,
    even if a small local model is sloppy."""
    valid_sev = {"critical", "warning", "good"}

    try:
        score = int(raw.get("score", 0))
    except (TypeError, ValueError):
        score = 0
    score = max(0, min(100, score))

    findings = []
    for f in raw.get("findings", []) or []:
        if not isinstance(f, dict):
            continue
        sev = str(f.get("severity", "warning")).lower().strip()
        findings.append(
            {
                "category": str(f.get("category", "Clarity & Messaging")).strip(),
                "severity": sev if sev in valid_sev else "warning",
                "issue": str(f.get("issue", "")).strip(),
                "fix": str(f.get("fix", "")).strip(),
            }
        )

    rewrites_in = raw.get("rewrites", {}) or {}
    rewrites = {
        "headline": str(rewrites_in.get("headline", "")).strip(),
        "cta": str(rewrites_in.get("cta", "")).strip(),
        "subheadline": str(rewrites_in.get("subheadline", "")).strip(),
    }

    quick_wins = [str(q).strip() for q in (raw.get("quick_wins") or []) if str(q).strip()]

    return {
        "url": snapshot.url,
        "title": snapshot.title,
        "score": score,
        "verdict": str(raw.get("verdict", "")).strip() or "Audit complete.",
        "findings": findings,
        "rewrites": rewrites,
        "quick_wins": quick_wins[:6],
        "stats": {
            "word_count": snapshot.word_count,
            "ctas_found": len(snapshot.ctas),
            "forms": snapshot.forms,
            "trust_signals": len(snapshot.trust_signals),
        },
    }


async def analyze(snapshot: PageSnapshot) -> dict[str, Any]:
    user_prompt = f"{_INSTRUCTIONS}\n\n--- PAGE DATA ---\n{snapshot.to_prompt_block()}"
    raw = await complete_json(_SYSTEM, user_prompt)
    return _coerce(raw, snapshot)
