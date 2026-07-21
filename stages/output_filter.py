"""Output filter — redact tier-inappropriate content and append disclaimers."""

from __future__ import annotations

from config.disclaimers import INTENT_DISCLAIMERS, INTERNAL_MARKER, TIER_DISCLAIMERS
from schemas.auth import AccessTier
from schemas.predicate import Intent
from schemas.response import FilteredResponse


def filter_output(
    text: str,
    tier: AccessTier,
    intent: Intent,
) -> FilteredResponse:
    redactions: list[str] = []
    filtered = text

    if tier == AccessTier.PUBLIC and INTERNAL_MARKER in filtered:
        filtered = filtered.replace(INTERNAL_MARKER, "")
        redactions.append("internal_marker")

    if tier == AccessTier.PUBLIC and "[INTERNAL ONLY]" in filtered:
        filtered = filtered.replace("[INTERNAL ONLY]", "[redacted]")
        redactions.append("internal_only_tag")

    disclaimer = INTENT_DISCLAIMERS.get(intent, "")
    tier_disclaimer = TIER_DISCLAIMERS.get(tier, "")
    final_text = filtered.strip() + disclaimer + tier_disclaimer

    return FilteredResponse(
        final_text=final_text,
        redactions_applied=tuple(redactions),
    )
