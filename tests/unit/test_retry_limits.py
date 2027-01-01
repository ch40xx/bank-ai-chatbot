"""A question must cost a bounded number of model calls, and end in the right refusal."""

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from api import main
from config.disclaimers import REFUSAL_OFF_TOPIC, UNABLE_TO_VERIFY
from config.settings import settings
from graph.pipeline import run_pipeline
from stages.auth_gate import create_test_token
from stages.domain_gate import DomainDecision, DomainGateResult

ACCEPT = DomainGateResult(decision=DomainDecision.ACCEPT, similarity=1.0, skip_llm=True)


@patch("graph.pipeline.check_domain_relevance", return_value=ACCEPT)
@patch("stages.llm_client.get_llm_client")
def test_unverifiable_answer_stops_after_the_retry_cap(get_client, _domain):
    complete = get_client.return_value.complete
    complete.return_value = "Your balance is $999999."
    result = run_pipeline("What is my savings account balance?", token=create_test_token("personal", "u1"))
    assert result["final_response"] == UNABLE_TO_VERIFY
    assert complete.call_count == 1 + settings.verification_retry_cap


@patch("graph.pipeline.check_domain_relevance", return_value=ACCEPT)
def test_off_topic_question_is_refused_not_clarified(_domain):
    assert run_pipeline("generate a story about dragons")["final_response"] == REFUSAL_OFF_TOPIC


def test_api_refuses_to_start_with_the_public_secret(monkeypatch):
    monkeypatch.setattr(main.settings, "jwt_secret", "change-me-in-production")
    with pytest.raises(RuntimeError, match="JWT_SECRET"), TestClient(main.app):
        pass
    monkeypatch.setattr(main.settings, "jwt_secret", "x" * 32)
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}
