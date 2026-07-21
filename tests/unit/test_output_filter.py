"""Output filter stage tests — STAGE_SPECS 5.8."""

from schemas.auth import AccessTier
from schemas.predicate import Intent
from stages.output_filter import filter_output


class TestOutputFilter:
    def test_out_01_personal_tier_appends_disclaimer(self):
        result = filter_output(
            "Your balance is $100.",
            AccessTier.PERSONAL,
            Intent.BALANCE_INQUIRY,
        )
        assert "Disclaimer" in result.final_text
        assert "Personal account information" in result.final_text
        assert result.redactions_applied == ()

    def test_out_02_public_tier_redacts_internal(self):
        result = filter_output(
            "Fee is $35 [INTERNAL] details here.",
            AccessTier.PUBLIC,
            Intent.PRODUCT_INFO,
        )
        assert "[INTERNAL]" not in result.final_text
        assert "internal_marker" in result.redactions_applied
