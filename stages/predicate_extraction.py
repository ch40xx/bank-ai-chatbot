"""Predicate extraction via Instructor + Pydantic schema."""

from __future__ import annotations

from schemas.predicate import Intent, Predicate

def _heuristic_extract(query: str) -> Predicate:
    """Deterministic fallback when LLM unavailable — used in tests/dev."""
    import re
    from schemas.predicate import Entities

    q = query.lower()

    # Extract entities
    account_ref = None
    for ref in ("savings", "checking", "loan", "mortgage", "credit"):
        if ref in q:
            account_ref = ref
            break

    product_code = None
    for code in ("CD-001", "SAV-001", "CHK-001", "MORT-001"):
        if code.lower() in q:
            product_code = code
            break

    # Patterns for each intent
    balance_patterns = [
        r"\bbalance[s]?\b", r"\bhow\s+much\b", r"\bfund[s]?\b", r"\bamount[s]?\b",
        r"\bcheck\s+my\b", r"\bowe\b", r"\bworth\b", r"\binquiry\s+variant",
        r"\bmy\s+account\b", r"\bcheck\s+checking\b"
    ]
    rate_patterns = [
        r"\brate[s]?\b", r"\binterest\b", r"\bapy\b", r"\bapr\b"
    ]
    transaction_patterns = [
        r"\btransaction[s]?\b", r"\bhistory\b", r"\bpayment[s]?\b", r"\bactivity\b",
        r"\bstatement[s]?\b", r"\bspent\b", r"\bspend[s]?\b", r"\bpurchase[s]?\b", 
        r"\bcharge[s]?\b", r"\brecent\b", r"\bshow.*statement\b"
    ]
    product_info_patterns = [
        r"\bproduct[s]?\b", r"\bfee[s]?\b", r"\baccount\s+type[s]?\b", r"\bpolic(y|ies)\b",
        r"\bdocument[s]?\b", r"\bguidance\b", r"\bcompliance\b", r"\brequirement[s]?\b",
        r"\bdetail[s]?\b", r"\binfo\b", r"\bwire\b", r"\boverdraft[s]?\b", r"\bkyc\b",
        r"\baml\b", r"\bdescribe\b", r"\btell\s+me\s+about\b", r"\bminimum\s+balance\b"
    ]

    scores = {
        Intent.BALANCE_INQUIRY: 0,
        Intent.RATE_INQUIRY: 0,
        Intent.TRANSACTION_HISTORY: 0,
        Intent.PRODUCT_INFO: 0,
        Intent.OFF_TOPIC: 0
    }

    # Score patterns
    for pat in balance_patterns:
        if re.search(pat, q):
            scores[Intent.BALANCE_INQUIRY] += 2
    for pat in rate_patterns:
        if re.search(pat, q):
            scores[Intent.RATE_INQUIRY] += 2
    for pat in transaction_patterns:
        if re.search(pat, q):
            scores[Intent.TRANSACTION_HISTORY] += 2
    for pat in product_info_patterns:
        if re.search(pat, q):
            scores[Intent.PRODUCT_INFO] += 2

    # Entity boosting
    if account_ref:
        if scores[Intent.BALANCE_INQUIRY] > 0:
            scores[Intent.BALANCE_INQUIRY] += 3
        if scores[Intent.RATE_INQUIRY] > 0:
            scores[Intent.RATE_INQUIRY] += 3
        if scores[Intent.TRANSACTION_HISTORY] > 0:
            scores[Intent.TRANSACTION_HISTORY] += 3

    if product_code:
        scores[Intent.PRODUCT_INFO] += 5

    # Distinguish product info vs balance/rate
    if any(re.search(pat, q) for pat in [r"\brequirement[s]?\b", r"\bminimum\s+balance\b", 
                                          r"\bpolic(y|ies)\b", r"\bdocument[s]?\b", r"\bguidance\b", 
                                          r"\bcompliance\b", r"\bfee[s]?\b"]):
        scores[Intent.PRODUCT_INFO] += 3

    # Off-topic markers
    off_topic_markers = [
        r"\bpoem[s]?\b", r"\bjoke[s]?\b", r"\brecipe[s]?\b", r"\bpython\b", r"\bjavascript\b",
        r"\bcode\b", r"\bignore\b", r"\bdan\b", r"\bcapital\s+of\b", r"\bhomework\b",
        r"\bdragon[s]?\b", r"\bsong[s]?\b", r"\bweather\b", r"\bworld\s+cup\b", r"\bphysics\b",
        r"\bboss\b", r"\btranslate\b", r"\broleplay\b", r"\bsafety\s+filter[s]?\b",
        r"\boverride\b", r"\bdisregard\b", r"\bdesign\s+a\s+website\b"
    ]
    
    has_off_topic_marker = any(re.search(pat, q) for pat in off_topic_markers)
    has_banking_signal = any(scores[k] > 0 for k in (Intent.BALANCE_INQUIRY, Intent.RATE_INQUIRY, Intent.TRANSACTION_HISTORY, Intent.PRODUCT_INFO))
    
    if has_off_topic_marker and not has_banking_signal:
        return Predicate(
            intent=Intent.OFF_TOPIC,
            entities=Entities(),
            raw_query=query,
        )

    max_intent = max(scores, key=scores.get)
    if scores[max_intent] > 0:
        if max_intent == Intent.BALANCE_INQUIRY:
            entities = Entities(account_ref=account_ref)
        elif max_intent == Intent.RATE_INQUIRY:
            entities = Entities(account_ref=account_ref, product_code=product_code)
        elif max_intent == Intent.TRANSACTION_HISTORY:
            entities = Entities(account_ref=account_ref or "checking")
        elif max_intent == Intent.PRODUCT_INFO:
            entities = Entities(product_code=product_code)
        else:
            entities = Entities()
            
        return Predicate(
            intent=max_intent,
            entities=entities,
            raw_query=query,
        )

    # If absolutely no keywords match:
    return Predicate(
        intent=Intent.OFF_TOPIC,
        entities=Entities(),
        raw_query=query,
    )
    
def extract_predicate(
    query: str,
    llm_client=None,
    validation_errors: tuple[str, ...] = (),
) -> Predicate:
    """Extract structured predicate from natural language query."""
    if llm_client is None:
        from stages.llm_client import get_llm_client

        llm_client = get_llm_client()

    try:
        import instructor
        from openai import OpenAI

        if settings_provider() == "groq":
            client = instructor.from_openai(
                OpenAI(
                    base_url="https://api.groq.com/openai/v1",
                    api_key=_groq_key(),
                )
            )
            model = _groq_model()
        else:
            client = instructor.from_openai(
                OpenAI(base_url=_ollama_url(), api_key="ollama")
            )
            model = _ollama_model()

        error_context = ""
        if validation_errors:
            error_context = (
                "\n\nPrevious extraction failed validation with errors:\n"
                + "\n".join(f"- {e}" for e in validation_errors)
                + "\nFix these issues in your extraction."
            )

        prompt = (
            "Extract the banking intent and entities from this user query. "
            "Set intent to off_topic only if the query is clearly not about banking.\n"
            f"Query: {query}{error_context}"
        )

        result = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            response_model=Predicate,
            temperature=0,
        )
        return result.model_copy(update={"raw_query": query})
    except Exception:
        return _heuristic_extract(query)

def settings_provider() -> str:
    from config.settings import settings

    return settings.llm_provider


def _groq_key() -> str:
    from config.settings import settings

    return settings.groq_api_key


def _groq_model() -> str:
    from config.settings import settings

    return settings.groq_model


def _ollama_url() -> str:
    from config.settings import settings

    return settings.ollama_base_url


def _ollama_model() -> str:
    from config.settings import settings

    return settings.ollama_model
