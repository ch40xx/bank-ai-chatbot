from pydantic import BaseModel


class SqlField(BaseModel, frozen=True):
    key: str
    value: str | int | float | None


class SqlRow(BaseModel, frozen=True):
    fields: tuple[SqlField, ...]

    def as_dict(self) -> dict[str, str | int | float | None]:
        return {f.key: f.value for f in self.fields}


class RetrievedChunk(BaseModel, frozen=True):
    source_id: str
    text: str
    score: float


class ContextBundle(BaseModel, frozen=True):
    sql_rows: tuple[SqlRow, ...]
    retrieved_chunks: tuple[RetrievedChunk, ...]
    source_ids: tuple[str, ...]
