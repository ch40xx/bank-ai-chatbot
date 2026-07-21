"""Generation and verification tests — STAGE_SPECS 5.6, 5.7."""

from schemas.context import ContextBundle, RetrievedChunk, SqlField, SqlRow
from schemas.predicate import Entities, Intent, Predicate
from schemas.response import DraftAnswer
from stages.generation import generate_answer
from stages.verification import verify_claims


class TestGeneration:
    def test_gen_01_deterministic_fallback(self):
        predicate = Predicate(
            intent=Intent.BALANCE_INQUIRY,
            entities=Entities(account_ref="savings"),
            raw_query="balance",
        )
        context = ContextBundle(
            sql_rows=(
                SqlRow(
                    fields=(
                        SqlField(key="account_ref", value="savings"),
                        SqlField(key="balance", value=12500.50),
                    )
                ),
            ),
            retrieved_chunks=(),
            source_ids=("sql:0",),
        )
        draft = generate_answer(predicate, context, llm_client=_FailingLLM())
        assert "12500.5" in draft.text or "12500.50" in draft.text


class _FailingLLM:
    def complete(self, prompt: str, temperature: float = 0) -> str:
        raise RuntimeError("LLM unavailable")


class TestVerification:
    def test_ver_01_all_supported(self):
        context = ContextBundle(
            sql_rows=(
                SqlRow(fields=(SqlField(key="balance", value=12500.50),)),
            ),
            retrieved_chunks=(),
            source_ids=("sql:0",),
        )
        draft = DraftAnswer(text="Balance is 12500.50", claims=("12500.50",))
        result = verify_claims(draft, context)
        assert result.all_supported

    def test_ver_02_unsupported_claim(self):
        context = ContextBundle(
            sql_rows=(
                SqlRow(fields=(SqlField(key="balance", value=100.0),)),
            ),
            retrieved_chunks=(),
            source_ids=("sql:0",),
        )
        draft = DraftAnswer(text="Balance is 99999", claims=("99999",))
        result = verify_claims(draft, context)
        assert not result.all_supported
        assert "99999" in result.unsupported_claims
