"""Validation loop — validate predicates and manage retry state."""

from __future__ import annotations

from config.settings import settings
from schemas.auth import AccessTier, AuthContext
from schemas.predicate import Intent, Predicate
from schemas.validation import ValidationResult
from rule_engine.engine.query_router import bind_template


def validate_predicate(
    predicate: Predicate,
    auth: AuthContext,
) -> ValidationResult:
    errors: list[str] = []

    if predicate.intent == Intent.OFF_TOPIC:
        return ValidationResult(valid=False, errors=("Query classified as off_topic",))

    if predicate.intent in (
        Intent.BALANCE_INQUIRY,
        Intent.TRANSACTION_HISTORY,
    ):
        if auth.tier != AccessTier.PERSONAL:
            errors.append("Personal tier required for account-specific queries")
        if not predicate.entities.account_ref and predicate.intent != Intent.BALANCE_INQUIRY:
            errors.append("account_ref required")

    if predicate.intent == Intent.RATE_INQUIRY:
        if not predicate.entities.account_ref and not predicate.entities.product_code:
            errors.append("account_ref or product_code required for rate inquiry")

    if predicate.intent == Intent.PRODUCT_INFO:
        pass  # product_code optional — all-products rule exists

    _, bind_result = bind_template(predicate, auth)
    if not bind_result.valid:
        errors.extend(bind_result.errors)

    if errors:
        return ValidationResult(valid=False, errors=tuple(errors))
    return ValidationResult(valid=True)


def should_retry_validation(result: ValidationResult) -> bool:
    return not result.valid and result.retry_count < settings.predicate_retry_cap


def increment_retry(result: ValidationResult) -> ValidationResult:
    return ValidationResult(
        valid=result.valid,
        errors=result.errors,
        retry_count=result.retry_count + 1,
    )
