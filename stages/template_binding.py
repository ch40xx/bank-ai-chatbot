"""Template binding stage — thin wrapper over query_router."""

from __future__ import annotations

from schemas.auth import AuthContext
from schemas.predicate import Predicate
from schemas.query_plan import QueryPlan
from schemas.validation import ValidationResult
from rule_engine.engine.query_router import bind_template


def bind_predicate_to_template(
    predicate: Predicate,
    auth: AuthContext,
) -> tuple[QueryPlan | None, ValidationResult]:
    return bind_template(predicate, auth)
