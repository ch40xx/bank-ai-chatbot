"""CI security checks — no string interpolation into SQL execute calls."""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DANGEROUS_PATTERNS = [
    re.compile(r'\.execute\s*\(\s*f["\']'),
    re.compile(r'\.execute\s*\(\s*["\'].*%s.*["\']\s*%'),
    re.compile(r'\.execute\s*\(\s*["\'].*\{.*\}.*["\']\.format'),
]

SECRET_PATTERNS = [
    re.compile(r"sk-[a-zA-Z0-9]{20,}"),
    re.compile(r"password\s*=\s*['\"][^'\"]+['\"]", re.IGNORECASE),
]


def scan_sql_injection(root: Path) -> list[str]:
    violations: list[str] = []
    for py_file in root.rglob("*.py"):
        if ".venv" in str(py_file) or "tests" in str(py_file):
            continue
        text = py_file.read_text()
        for i, line in enumerate(text.splitlines(), 1):
            for pattern in DANGEROUS_PATTERNS:
                if pattern.search(line):
                    violations.append(f"{py_file}:{i}: {line.strip()}")
    return violations


def scan_secrets(root: Path) -> list[str]:
    violations: list[str] = []
    skip = {".env", ".venv", "__pycache__"}
    for path in root.rglob("*"):
        if not path.is_file() or any(s in str(path) for s in skip):
            continue
        if path.suffix not in (".py", ".toml", ".md", ".dsl", ".jsonl", ".yml", ".yaml"):
            continue
        try:
            text = path.read_text()
        except UnicodeDecodeError:
            continue
        for pattern in SECRET_PATTERNS:
            if pattern.search(text) and path.name != "check_security.py":
                violations.append(f"{path}: potential secret pattern")
    return violations


def main() -> int:
    sql_v = scan_sql_injection(ROOT)
    secret_v = scan_secrets(ROOT)

    if sql_v:
        print("SQL injection pattern violations:")
        for v in sql_v:
            print(f"  {v}")

    if secret_v:
        print("Secret scan violations:")
        for v in secret_v:
            print(f"  {v}")

    if sql_v or secret_v:
        return 1
    print("Security checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
