from pydantic import BaseModel


class ValidationResult(BaseModel, frozen=True):
    valid: bool
    errors: tuple[str, ...] = ()
    retry_count: int = 0
