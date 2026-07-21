"""Route predicates to DSL rules and bind parameters."""

from __future__ import annotations

from schemas.auth import AccessTier, AuthContext
from schemas.predicate import Intent, Predicate
from schemas.query_plan import BoundParam, QueryPlan
from schemas.validation import ValidationResult
from rule_engine.dsl.parser import RuleDefinition, load_rules

_TIER_ORDER = {
    AccessTier.PUBLIC: 0,
    AccessTier.INTERNAL: 1,
    AccessTier.PERSONAL: 2,
}

_TIER_MAP = {
    "public": AccessTier.PUBLIC,
    "internal": AccessTier.INTERNAL,
    "personal": AccessTier.PERSONAL,
}


def _tier_satisfies(auth_tier: AccessTier, required: str) -> bool:
    required_tier = _TIER_MAP.get(required, AccessTier.PERSONAL)
    return _TIER_ORDER[auth_tier] >= _TIER_ORDER[required_tier]


def find_matching_rule(
    predicate: Predicate,
    rules: tuple[RuleDefinition, ...],
) -> RuleDefinition | None:
    intent_value = predicate.intent.value
    candidates = [r for r in rules if r.intent == intent_value]
    if not candidates:
        return None

    entities = predicate.entities
    if predicate.intent == Intent.BALANCE_INQUIRY:
        if entities.account_ref:
            return next((r for r in candidates if "account_ref" in r.params), None)
        return next((r for r in candidates if r.name == "balance_inquiry_all"), None)

    if predicate.intent == Intent.RATE_INQUIRY:
        if entities.account_ref:
            return next((r for r in candidates if "account_ref" in r.params), None)
        if entities.product_code:
            return next((r for r in candidates if "product_code" in r.params), None)
        return None

    if predicate.intent == Intent.TRANSACTION_HISTORY:
        return next((r for r in candidates if "account_ref" in r.params), None)

    if predicate.intent == Intent.PRODUCT_INFO:
        if entities.product_code:
            return next((r for r in candidates if "product_code" in r.params), None)
        return next((r for r in candidates if r.name == "product_info_all"), None)

    return None


def bind_template(
    predicate: Predicate,
    auth: AuthContext,
    rules: tuple[RuleDefinition, ...] | None = None,
) -> tuple[QueryPlan | None, ValidationResult]:
    if rules is None:
        rules = load_rules()

    if predicate.intent == Intent.OFF_TOPIC:
        return None, ValidationResult(
            valid=False,
            errors=("Intent is off_topic — no SQL template applies",),
        )

    rule = find_matching_rule(predicate, rules)
    if rule is None:
        return None, ValidationResult(
            valid=False,
            errors=(f"No matching rule for intent {predicate.intent.value}",),
        )

    if not _tier_satisfies(auth.tier, rule.tier_required):
        return None, ValidationResult(
            valid=False,
            errors=(f"Tier {auth.tier.value} insufficient for rule {rule.name}",),
        )

    bound: list[BoundParam] = []
    entities = predicate.entities

    for param in rule.params:
        if param == "user_id":
            if not auth.user_id:
                return None, ValidationResult(
                    valid=False,
                    errors=("user_id required for personal-tier query",),
                )
            bound.append(BoundParam(key="user_id", value=auth.user_id))
        elif param == "account_ref":
            if not entities.account_ref:
                return None, ValidationResult(
                    valid=False,
                    errors=("account_ref required for this intent",),
                )
            bound.append(BoundParam(key="account_ref", value=entities.account_ref))
        elif param == "product_code":
            if not entities.product_code:
                return None, ValidationResult(
                    valid=False,
                    errors=("product_code required for this intent",),
                )
            bound.append(BoundParam(key="product_code", value=entities.product_code))
        elif param == "limit":
            bound.append(BoundParam(key="limit", value=50))
        else:
            return None, ValidationResult(
                valid=False,
                errors=(f"Unknown param {param} in rule {rule.name}",),
            )

    plan = QueryPlan(rule_name=rule.name, bound_params=tuple(bound))
    return plan, ValidationResult(valid=True)


def get_rule_sql(rule_name: str, rules: tuple[RuleDefinition, ...] | None = None) -> str | None:
    if rules is None:
        rules = load_rules()
    for rule in rules:
        if rule.name == rule_name:
            return rule.sql
    return None
