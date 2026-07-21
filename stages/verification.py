"""Claim verification — deterministic substring/entity checker."""

from __future__ import annotations

from schemas.context import ContextBundle
from schemas.response import DraftAnswer, VerificationResult


def verify_claims(
    draft: DraftAnswer,
    context: ContextBundle,
) -> VerificationResult:
    if not draft.claims:
        return VerificationResult(all_supported=True, unsupported_claims=())

    corpus = _build_corpus(context)
    unsupported: list[str] = []

    for claim in draft.claims:
        if not _claim_supported(claim, corpus):
            unsupported.append(claim)

    return VerificationResult(
        all_supported=len(unsupported) == 0,
        unsupported_claims=tuple(unsupported),
    )


def _build_corpus(context: ContextBundle) -> str:
    parts: list[str] = []
    for row in context.sql_rows:
        for field in row.fields:
            if field.value is not None:
                parts.append(str(field.value))
    for chunk in context.retrieved_chunks:
        parts.append(chunk.text)
    return " ".join(parts).lower()


def _claim_supported(claim: str, corpus: str) -> bool:
    normalized = claim.replace(",", "").replace("$", "").strip().lower()
    if not normalized:
        return True
    if normalized in corpus:
        return True
    # Allow float formatting variants
    try:
        num = float(normalized)
        if f"{num:.2f}" in corpus or str(int(num)) in corpus:
            return True
    except ValueError:
        pass
    return normalized in corpus.replace(",", "")
