from pydantic import BaseModel


class BoundParam(BaseModel, frozen=True):
    key: str
    value: str | int


class QueryPlan(BaseModel, frozen=True):
    rule_name: str
    bound_params: tuple[BoundParam, ...]

    def params_dict(self) -> dict[str, str | int]:
        return {p.key: p.value for p in self.bound_params}
