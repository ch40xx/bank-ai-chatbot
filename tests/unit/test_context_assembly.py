"""Context assembly tests — STAGE_SPECS 5.5."""

from schemas.auth import AccessTier, AuthContext
from schemas.predicate import Entities, Intent, Predicate
from schemas.query_plan import BoundParam, QueryPlan
from stages.context_assembly import assemble_context


class TestContextAssembly:
    def test_ctx_01_personal_balance(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.PERSONAL, user_id="u1")
        predicate = Predicate(
            intent=Intent.BALANCE_INQUIRY,
            entities=Entities(account_ref="savings"),
            raw_query="balance",
        )
        plan = QueryPlan(
            rule_name="balance_inquiry",
            bound_params=(
                BoundParam(key="user_id", value="u1"),
                BoundParam(key="account_ref", value="savings"),
            ),
        )
        bundle = assemble_context(auth, predicate, plan)
        assert len(bundle.sql_rows) == 1
        assert bundle.sql_rows[0].as_dict()["balance"] == 12500.50

    def test_ctx_03_retrieval_chunks(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.INTERNAL, user_id="staff-1")
        predicate = Predicate(
            intent=Intent.PRODUCT_INFO,
            entities=Entities(product_code="SAV-001"),
            raw_query="product info",
        )
        plan = QueryPlan(
            rule_name="product_info",
            bound_params=(BoundParam(key="product_code", value="SAV-001"),),
        )
        bundle = assemble_context(auth, predicate, plan)
        assert len(bundle.retrieved_chunks) >= 1
