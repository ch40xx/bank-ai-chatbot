"""Template binding stage tests — STAGE_SPECS 5.4."""

from schemas.auth import AccessTier, AuthContext
from schemas.predicate import Entities, Intent, Predicate
from rule_engine.dsl.parser import load_rules
from rule_engine.engine.query_router import bind_template, get_rule_sql


class TestTemplateBinding:
    def test_bind_01_valid_balance_inquiry(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.PERSONAL, user_id="user-123")
        predicate = Predicate(
            intent=Intent.BALANCE_INQUIRY,
            entities=Entities(account_ref="savings"),
            raw_query="what's my savings balance",
        )
        plan, result = bind_template(predicate, auth)
        assert result.valid
        assert plan is not None
        params = plan.params_dict()
        assert params["user_id"] == "user-123"
        assert params["account_ref"] == "savings"
        sql = get_rule_sql(plan.rule_name)
        assert sql is not None
        assert "%(user_id)s" in sql

    def test_bind_02_no_matching_rule_escalates(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.PUBLIC)
        predicate = Predicate(
            intent=Intent.RATE_INQUIRY,
            entities=Entities(),
            raw_query="what's my rate",
        )
        plan, result = bind_template(predicate, auth)
        assert plan is None
        assert not result.valid

    def test_dsl_parser_loads_rules(self):
        rules = load_rules()
        assert len(rules) >= 5
        names = {r.name for r in rules}
        assert "balance_inquiry" in names
