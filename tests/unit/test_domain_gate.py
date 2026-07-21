"""Domain gate tests — STAGE_SPECS 5.2."""

from unittest.mock import MagicMock

import numpy as np

from stages.domain_gate import DomainDecision, EmbeddingModel, check_domain_relevance


class MockEmbedder:
    def max_similarity(self, query: str) -> float:
        q = query.lower()
        if "poem" in q or "python code" in q:
            return 0.1
        if "balance" in q or "savings" in q:
            return 0.9
        return 0.55


class TestDomainGate:
    def test_dom_01_in_domain_accept(self):
        result = check_domain_relevance("what's my savings balance", MockEmbedder())
        assert result.decision == DomainDecision.ACCEPT
        assert result.skip_llm

    def test_dom_02_off_topic_reject(self):
        result = check_domain_relevance("write me a poem about spring", MockEmbedder())
        assert result.decision == DomainDecision.REJECT
        assert result.refusal_text is not None
        assert result.skip_llm

    def test_dom_03_borderline_uncertain(self):
        result = check_domain_relevance("tell me about banking stuff maybe", MockEmbedder())
        assert result.decision == DomainDecision.UNCERTAIN
        assert not result.skip_llm
