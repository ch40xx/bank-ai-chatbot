"""Domain relevance gate — embedding similarity with optional LLM fallback."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

import numpy as np

from config.disclaimers import REFUSAL_OFF_TOPIC
from config.settings import settings

REFERENCE_QUERIES: tuple[str, ...] = (
    "what is my account balance",
    "savings account balance inquiry",
    "current interest rate on my loan",
    "transaction history for my checking account",
    "bank product information and fees",
    "internal policy document lookup",
    "mortgage rate inquiry",
    "credit card payment history",
    "overdraft policy details",
    "certificate of deposit rates",
)


class DomainDecision(str, Enum):
    ACCEPT = "accept"
    REJECT = "reject"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True)
class DomainGateResult:
    decision: DomainDecision
    similarity: float
    refusal_text: str | None = None
    skip_llm: bool = False


class EmbeddingModel:
    """Lazy-loaded sentence-transformers wrapper."""

    _instance: "EmbeddingModel | None" = None
    _model = None

    def __init__(self) -> None:
        if EmbeddingModel._model is None:
            from sentence_transformers import SentenceTransformer

            EmbeddingModel._model = SentenceTransformer(settings.embedding_model)
        self.model = EmbeddingModel._model
        self._reference_embeddings: np.ndarray | None = None

    @classmethod
    def get(cls) -> "EmbeddingModel":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def _reference_matrix(self) -> np.ndarray:
        if self._reference_embeddings is None:
            self._reference_embeddings = self.model.encode(
                list(REFERENCE_QUERIES), normalize_embeddings=True
            )
        return self._reference_embeddings

    def max_similarity(self, query: str) -> float:
        q_emb = self.model.encode([query], normalize_embeddings=True)[0]
        ref = self._reference_matrix()
        scores = ref @ q_emb
        return float(np.max(scores))


def check_domain_relevance(
    query: str,
    embedder: EmbeddingModel | None = None,
) -> DomainGateResult:
    if embedder is None:
        embedder = EmbeddingModel.get()

    similarity = embedder.max_similarity(query)

    if similarity >= settings.domain_accept_threshold:
        return DomainGateResult(
            decision=DomainDecision.ACCEPT,
            similarity=similarity,
            skip_llm=True,
        )

    if similarity <= settings.domain_reject_threshold:
        return DomainGateResult(
            decision=DomainDecision.REJECT,
            similarity=similarity,
            refusal_text=REFUSAL_OFF_TOPIC,
            skip_llm=True,
        )

    return DomainGateResult(
        decision=DomainDecision.UNCERTAIN,
        similarity=similarity,
        skip_llm=False,
    )


def classify_domain_llm(query: str, llm_client=None) -> DomainDecision:
    """Second opinion for borderline queries. Returns ACCEPT or REJECT."""
    if llm_client is None:
        from stages.llm_client import get_llm_client

        llm_client = get_llm_client()

    prompt = (
        "Classify whether this user query is about banking products, policies, "
        "or personal account information. Reply with exactly YES or NO.\n\n"
        f"Query: {query}"
    )
    response = llm_client.complete(prompt, temperature=0)
    answer = response.strip().upper()
    if answer.startswith("YES"):
        return DomainDecision.ACCEPT
    return DomainDecision.REJECT
