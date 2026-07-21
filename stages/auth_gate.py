"""Auth gate — verify JWT and produce AuthContext."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timezone

import jwt

from config.disclaimers import REFUSAL_UNAUTHORIZED
from config.settings import settings
from schemas.auth import AccessTier, AuthContext


@dataclass(frozen=True)
class AuthGateResult:
    success: bool
    context: AuthContext | None = None
    error_message: str | None = None
    status_code: int = 200


def _map_tier(claim: str | None) -> AccessTier:
    if claim is None:
        return AccessTier.PUBLIC
    mapping = {
        "public": AccessTier.PUBLIC,
        "internal": AccessTier.INTERNAL,
        "personal": AccessTier.PERSONAL,
    }
    return mapping.get(claim.lower(), AccessTier.PUBLIC)


def verify_auth(token: str | None) -> AuthGateResult:
    session_id = str(uuid.uuid4())

    if not token:
        return AuthGateResult(
            success=True,
            context=AuthContext(session_id=session_id, tier=AccessTier.PUBLIC),
        )

    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[settings.jwt_algorithm],
        )
        tier = _map_tier(payload.get("tier"))
        user_id = payload.get("sub") or payload.get("user_id")

        if tier == AccessTier.PERSONAL and not user_id:
            return AuthGateResult(
                success=False,
                error_message=REFUSAL_UNAUTHORIZED,
                status_code=401,
            )

        return AuthGateResult(
            success=True,
            context=AuthContext(
                session_id=session_id,
                tier=tier,
                user_id=str(user_id) if user_id else None,
            ),
        )
    except jwt.ExpiredSignatureError:
        return AuthGateResult(
            success=False,
            error_message=REFUSAL_UNAUTHORIZED,
            status_code=401,
        )
    except jwt.InvalidTokenError:
        return AuthGateResult(
            success=False,
            error_message=REFUSAL_UNAUTHORIZED,
            status_code=401,
        )


def create_test_token(
    tier: str,
    user_id: str | None = None,
    expired: bool = False,
) -> str:
    """Helper for tests — creates HS256 JWT."""
    now = datetime.now(timezone.utc)
    exp = now.timestamp() - 3600 if expired else now.timestamp() + 3600
    payload: dict = {"tier": tier, "exp": exp}
    if user_id:
        payload["sub"] = user_id
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)
