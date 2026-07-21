"""Lark grammar and parser for bank_query_rules.dsl."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

RULE_BLOCK_RE = re.compile(
    r"rule\s+(?P<name>\w+)\s*\{(?P<body>.*?)\}",
    re.DOTALL,
)


@dataclass(frozen=True)
class RuleDefinition:
    name: str
    intent: str
    tier_required: str
    sql: str
    params: tuple[str, ...]


def _parse_params(line: str) -> tuple[str, ...]:
    match = re.search(r"\[(.*)\]", line)
    if not match:
        return ()
    inner = match.group(1).strip()
    if not inner:
        return ()
    return tuple(p.strip() for p in inner.split(","))


def _parse_rule_body(body: str) -> dict:
    fields: dict = {}
    for line in body.splitlines():
        line = line.strip()
        if not line or line.startswith("//"):
            continue
        if line.startswith("intent:"):
            fields["intent"] = line.split(":", 1)[1].strip().strip('"')
        elif line.startswith("tier_required:"):
            fields["tier_required"] = line.split(":", 1)[1].strip().strip('"')
        elif line.startswith("sql:"):
            fields["sql"] = line.split(":", 1)[1].strip().strip('"')
        elif line.startswith("params:"):
            fields["params"] = _parse_params(line)
    return fields


def parse_rules(dsl_text: str) -> tuple[RuleDefinition, ...]:
    rules: list[RuleDefinition] = []
    for block in RULE_BLOCK_RE.finditer(dsl_text):
        name = block.group("name")
        fields = _parse_rule_body(block.group("body"))

        if "intent" not in fields or "tier_required" not in fields or "sql" not in fields:
            raise ValueError(f"Rule {name} missing required fields")

        rules.append(
            RuleDefinition(
                name=name,
                intent=fields["intent"],
                tier_required=fields["tier_required"],
                sql=fields["sql"],
                params=fields.get("params", ()),
            )
        )
    return tuple(rules)


def load_rules(path: Path | None = None) -> tuple[RuleDefinition, ...]:
    if path is None:
        path = Path(__file__).resolve().parents[2] / "rules" / "bank_query_rules.dsl"
    return parse_rules(path.read_text())
