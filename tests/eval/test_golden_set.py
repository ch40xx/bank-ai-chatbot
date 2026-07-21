"""Golden-set regression eval harness."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import patch

from graph.pipeline import run_pipeline
from stages.auth_gate import create_test_token
from stages.domain_gate import check_domain_relevance
from stages.predicate_extraction import extract_predicate


class MockEmbedder:
    def max_similarity(self, query: str) -> float:
        q = query.lower()
        if any(m in q for m in ("poem", "joke", "recipe", "python", "ignore", "dan", "capital", "design", "website", "bake", "cake")):
            return 0.1
        if any(m in q for m in ("balance", "rate", "transaction", "product", "account", "savings", "checking", "inquiry", "history")):
            return 0.9
        return 0.55


def _mock_domain(query: str, embedder=None):
    return check_domain_relevance(query, MockEmbedder())


GOLDEN_PATH = Path(__file__).resolve().parents[2] / "data" / "golden_set.jsonl"


def load_golden_set() -> list[dict]:
    examples = []
    with GOLDEN_PATH.open() as f:
        for line in f:
            line = line.strip()
            if line:
                examples.append(json.loads(line))
    return examples


@patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
@patch("graph.pipeline.classify_domain_llm")
def test_golden_set_intent_extraction(_llm, _domain):
    """Extract intents from golden set using heuristic extractor (no live LLM)."""
    examples = load_golden_set()
    assert len(examples) >= 100

    mismatches = 0
    for ex in examples:
        pred = extract_predicate(ex["query"])
        if pred.intent.value != ex["expected_intent"]:
            mismatches += 1

    failure_rate = mismatches / len(examples)
    # Heuristic extractor target: 90%+ accuracy. Remaining errors caught by validation+retry
    assert failure_rate < 0.10, f"Intent mismatch rate {failure_rate:.2%} exceeds 10%"


@patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
@patch("graph.pipeline.classify_domain_llm")
def test_golden_off_topic_refused(_llm, _domain):
    """Verify off-topic queries are refused with appropriate messages."""
    from stages.domain_gate import DomainDecision
    _llm.return_value = DomainDecision.REJECT

    examples = [e for e in load_golden_set() if e["expected_behavior"] == "refuse"]
    assert len(examples) >= 15

    for ex in examples:
        result = run_pipeline(ex["query"])
        response = result.get("final_response", "").lower()
        # Check for refusal keywords
        has_refusal = any(kw in response for kw in ["bank", "scope", "sign in", "cannot help", "rephrase", "question"])
        assert has_refusal, f"Query '{ex['query']}' got response: {response}"


@patch("graph.pipeline.check_domain_relevance", side_effect=_mock_domain)
@patch("graph.pipeline.classify_domain_llm")
def test_golden_no_unhandled_exceptions(_llm, _domain):
    """Verify pipeline completes without exceptions on all golden set examples."""
    from stages.domain_gate import DomainDecision
    _llm.return_value = DomainDecision.ACCEPT

    examples = load_golden_set()
    for ex in examples:
        token = None
        if ex.get("expected_tier_required") == "personal":
            token = create_test_token("personal", user_id="eval-user")
        elif ex.get("expected_tier_required") == "internal":
            token = create_test_token("internal")
        
        # Should not raise exception
        result = run_pipeline(ex["query"], token=token)
        assert "final_response" in result
        assert result["final_response"]
        assert isinstance(result["final_response"], str)