from pydantic import BaseModel


class DraftAnswer(BaseModel, frozen=True):
    text: str
    claims: tuple[str, ...]


class VerificationResult(BaseModel, frozen=True):
    all_supported: bool
    unsupported_claims: tuple[str, ...] = ()


class FilteredResponse(BaseModel, frozen=True):
    final_text: str
    redactions_applied: tuple[str, ...]
