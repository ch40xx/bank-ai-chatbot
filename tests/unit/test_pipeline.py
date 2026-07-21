"""Pipeline integration tests."""

from unittest.mock import patch

from stages.auth_gate import create_test_token
from stages.domain_gate import DomainDecision, DomainGateResult
from graph.pipeline import run_pipeline


class MockEmbedder:
    def max_similarity(self, query: str) -> float:
        q = query.lower()
        if "poem" in q or "python code" in q:
            return 0.1
        if "balance" in q or "savings" in q or "product" in q:
            return 0.9
        return 0.55


def _mock_domain(query: str, embedder=None):
    from stages.domain_gate import check_domain_relevance

    return check_domain_relevance(query, MockEmbedder())


class TestPipeline:
    @patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
    @patch("graph.pipeline.classify_domain_llm")
    def test_public_product_query(self, _llm, _domain):
        result = run_pipeline("what bank products do you offer")
        assert result.get("final_response")
        assert result.get("error_status") != 401

    @patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
    @patch("graph.pipeline.classify_domain_llm")
    def test_off_topic_refused(self, _llm, _domain):
        result = run_pipeline("write me a poem about spring")
        assert "bank knowledge assistant" in result.get("final_response", "").lower()

    @patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
    @patch("graph.pipeline.classify_domain_llm")
    def test_personal_balance_with_token(self, _llm, _domain):
        token = create_test_token("personal", user_id="user-123")
        result = run_pipeline("what's my savings account balance", token=token)
        response = result.get("final_response", "")
        assert response
        assert result.get("error_status") != 401

    def test_expired_token_rejected(self):
        token = create_test_token("personal", user_id="u1", expired=True)
        result = run_pipeline("balance", token=token)
        assert result.get("error_status") == 401
