"""Grounded answer generation from ContextBundle."""

from __future__ import annotations

from schemas.context import ContextBundle
from schemas.predicate import Predicate
from schemas.response import DraftAnswer


def generate_answer(
    predicate: Predicate,
    context: ContextBundle,
    llm_client=None,
) -> DraftAnswer:
    if llm_client is None:
        from stages.llm_client import get_llm_client

        llm_client = get_llm_client()

    prompt = _build_prompt(predicate.raw_query, context)

    try:
        text = llm_client.complete(prompt, temperature=0)
        claims = _extract_claims(text, context)
        return DraftAnswer(text=text.strip(), claims=tuple(claims))
    except Exception:
        return _deterministic_answer(predicate, context)


def _build_prompt(query: str, context: ContextBundle) -> str:
    sql_section = ""
    for i, row in enumerate(context.sql_rows):
        sql_section += f"SQL row {i}: {row.as_dict()}\n"

    doc_section = ""
    for chunk in context.retrieved_chunks:
        doc_section += f"[{chunk.source_id}] {chunk.text}\n"

    return (
        "Answer the user's banking question using ONLY the provided context. "
        "Do not invent facts. Be concise.\n\n"
        f"User question: {query}\n\n"
        f"SQL data:\n{sql_section}\n"
        f"Documents:\n{doc_section}"
    )


def _extract_claims(text: str, context: ContextBundle) -> list[str]:
    """Extract verifiable numeric and key entity claims."""
    import re

    claims: list[str] = []
    for match in re.finditer(r"\$?\d[\d,]*\.?\d*", text):
        claims.append(match.group().replace(",", ""))
    for row in context.sql_rows:
        for field in row.fields:
            if field.value is not None and str(field.value) in text:
                claims.append(str(field.value))
    return list(dict.fromkeys(claims))


def _deterministic_answer(predicate: Predicate, context: ContextBundle) -> DraftAnswer:
    """Fallback when LLM unavailable."""
    parts: list[str] = []
    claims: list[str] = []

    for row in context.sql_rows:
        d = row.as_dict()
        if "balance" in d:
            bal = d["balance"]
            parts.append(f"Your {d.get('account_ref', 'account')} balance is ${bal}.")
            claims.append(str(bal))
        elif "rate_value" in d:
            rv = d["rate_value"]
            parts.append(f"The current rate is {rv}%.")
            claims.append(str(rv))
        elif "txn_id" in d:
            parts.append(
                f"Transaction {d['txn_id']}: {d['description']} for ${abs(float(d['amount']))}."
            )
            claims.append(str(d["amount"]))
        elif "product_code" in d:
            parts.append(f"{d['name']}: {d['description']}. Minimum balance: ${d['min_balance']}.")
            claims.append(str(d["min_balance"]))

    for chunk in context.retrieved_chunks:
        parts.append(chunk.text)

    text = " ".join(parts) if parts else "I could not find relevant information."
    return DraftAnswer(text=text, claims=tuple(claims))
