"""Schema immutability tests — Phase 1 acceptance."""

import pytest
from pydantic import ValidationError

from schemas.auth import AccessTier, AuthContext
from schemas.context import ContextBundle, RetrievedChunk, SqlField, SqlRow
from schemas.predicate import Entities, Intent, Predicate, TimeContext
from schemas.query_plan import BoundParam, QueryPlan
from schemas.response import DraftAnswer, FilteredResponse, VerificationResult
from schemas.validation import ValidationResult


class TestAuthContextFrozen:
    def test_frozen_raises_on_reassignment(self):
        ctx = AuthContext(session_id="s1", tier=AccessTier.PUBLIC)
        with pytest.raises(ValidationError):
            ctx.tier = AccessTier.PERSONAL  # type: ignore[misc]

    def test_personal_requires_user_id(self):
        with pytest.raises(ValidationError):
            AuthContext(session_id="s1", tier=AccessTier.PERSONAL)


class TestPredicateFrozen:
    def test_frozen_raises_on_reassignment(self):
        p = Predicate(
            intent=Intent.BALANCE_INQUIRY,
            entities=Entities(account_ref="savings"),
            raw_query="balance?",
        )
        with pytest.raises(ValidationError):
            p.intent = Intent.OFF_TOPIC  # type: ignore[misc]

    def test_time_context_iso_validation(self):
        tc = TimeContext(mode="AS_OF", date="2026-07-20")
        assert tc.date == "2026-07-20"
        with pytest.raises(ValidationError):
            TimeContext(mode="AS_OF", date="not-a-date")


class TestValidationResultFrozen:
    def test_frozen_raises(self):
        vr = ValidationResult(valid=True)
        with pytest.raises(ValidationError):
            vr.valid = False  # type: ignore[misc]


class TestQueryPlanFrozen:
    def test_bound_params_immutable(self):
        plan = QueryPlan(
            rule_name="balance_inquiry",
            bound_params=(BoundParam(key="user_id", value="u1"),),
        )
        with pytest.raises(ValidationError):
            plan.rule_name = "other"  # type: ignore[misc]


class TestContextBundleFrozen:
    def test_sql_row_fields_immutable(self):
        row = SqlRow(fields=(SqlField(key="balance", value=100.0),))
        bundle = ContextBundle(
            sql_rows=(row,),
            retrieved_chunks=(),
            source_ids=("sql:0",),
        )
        with pytest.raises(ValidationError):
            bundle.source_ids = ("hack",)  # type: ignore[misc]


class TestResponseFrozen:
    def test_draft_answer_frozen(self):
        d = DraftAnswer(text="hello", claims=("100",))
        with pytest.raises(ValidationError):
            d.text = "changed"  # type: ignore[misc]

    def test_verification_result_frozen(self):
        v = VerificationResult(all_supported=True)
        with pytest.raises(ValidationError):
            v.all_supported = False  # type: ignore[misc]

    def test_filtered_response_frozen(self):
        f = FilteredResponse(final_text="ok", redactions_applied=())
        with pytest.raises(ValidationError):
            f.final_text = "no"  # type: ignore[misc]
