"""Auth gate tests — STAGE_SPECS 5.1."""

from schemas.auth import AccessTier
from stages.auth_gate import create_test_token, verify_auth


class TestAuthGate:
    def test_auth_01_valid_personal_jwt(self):
        token = create_test_token("personal", user_id="user-123")
        result = verify_auth(token)
        assert result.success
        assert result.context is not None
        assert result.context.tier == AccessTier.PERSONAL
        assert result.context.user_id == "user-123"

    def test_auth_02_expired_token(self):
        token = create_test_token("personal", user_id="u1", expired=True)
        result = verify_auth(token)
        assert not result.success
        assert result.status_code == 401

    def test_auth_03_malformed_token(self):
        result = verify_auth("not.a.valid.jwt")
        assert not result.success
        assert result.status_code == 401

    def test_auth_04_no_token_public(self):
        result = verify_auth(None)
        assert result.success
        assert result.context is not None
        assert result.context.tier == AccessTier.PUBLIC
