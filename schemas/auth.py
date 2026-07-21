from enum import Enum

from pydantic import BaseModel, model_validator


class AccessTier(str, Enum):
    PUBLIC = "public"
    INTERNAL = "internal"
    PERSONAL = "personal"


class AuthContext(BaseModel, frozen=True):
    session_id: str
    tier: AccessTier
    user_id: str | None = None

    @model_validator(mode="after")
    def personal_requires_user_id(self) -> "AuthContext":
        if self.tier == AccessTier.PERSONAL and not self.user_id:
            raise ValueError("user_id is required when tier is PERSONAL")
        return self
