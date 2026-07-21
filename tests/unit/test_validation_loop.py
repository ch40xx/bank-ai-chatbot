"""Validation loop tests — STAGE_SPECS 5.3."""

from schemas.auth import AccessTier, AuthContext
from schemas.predicate import Entities, Intent, Predicate
from schemas.validation import ValidationResult
from stages.validation_loop import (
    increment_retry,
    should_retry_validation,
    validate_predicate,
)


class TestValidationLoop:
    def test_valid_balance_inquiry(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.PERSONAL, user_id="u1")
        predicate = Predicate(
            intent=Intent.BALANCE_INQUIRY,
            entities=Entities(account_ref="savings"),
            raw_query="balance",
        )
        result = validate_predicate(predicate, auth)
        assert result.valid

    def test_missing_account_ref_rate_inquiry(self):
        auth = AuthContext(session_id="s1", tier=AccessTier.PERSONAL, user_id="u1")
        predicate = Predicate(
            intent=Intent.RATE_INQUIRY,
            entities=Entities(),
            raw_query="my rate",
        )
        result = validate_predicate(predicate, auth)
        assert not result.valid

    def test_pred_03_retry_cap(self):
        result = ValidationResult(valid=False, errors=("missing entity",), retry_count=3)
        assert not should_retry_validation(result)

    def test_retry_increment(self):
        result = ValidationResult(valid=False, errors=("err",), retry_count=1)
        updated = increment_retry(result)
        assert updated.retry_count == 2
