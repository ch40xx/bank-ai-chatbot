import re
from enum import Enum

from pydantic import BaseModel, field_validator


class Intent(str, Enum):
    BALANCE_INQUIRY = "balance_inquiry"
    RATE_INQUIRY = "rate_inquiry"
    TRANSACTION_HISTORY = "transaction_history"
    PRODUCT_INFO = "product_info"
    OFF_TOPIC = "off_topic"


_ISO8601_RE = re.compile(
    r"^\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})?)?$"
)


class TimeContext(BaseModel, frozen=True):
    mode: str
    date: str | None = None
    date_end: str | None = None

    @field_validator("mode")
    @classmethod
    def validate_mode(cls, v: str) -> str:
        allowed = {"NOW", "AS_OF", "BEFORE", "RANGE"}
        if v not in allowed:
            raise ValueError(f"mode must be one of {allowed}")
        return v

    @field_validator("date", "date_end")
    @classmethod
    def validate_iso_date(cls, v: str | None) -> str | None:
        if v is not None and not _ISO8601_RE.match(v):
            raise ValueError("date must be ISO-8601 format")
        return v


class Entities(BaseModel, frozen=True):
    customer_slug: str | None = None
    account_ref: str | None = None
    product_code: str | None = None
    time_context: TimeContext | None = None


class Predicate(BaseModel, frozen=True):
    intent: Intent
    entities: Entities
    raw_query: str
