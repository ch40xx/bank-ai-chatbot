"""Parameterized SQL execution with tier enforcement."""

from __future__ import annotations

from schemas.auth import AccessTier, AuthContext
from schemas.context import SqlField, SqlRow


def execute_query(
    connection,
    sql: str,
    params: dict[str, str | int],
    auth: AuthContext,
) -> list[SqlRow]:
    """Execute parameterized SQL. Never interpolate values into SQL text."""
    if auth.tier == AccessTier.PUBLIC and "user_id" in params:
        raise PermissionError("PUBLIC tier cannot access user-specific data")

    if auth.tier == AccessTier.PERSONAL:
        token_user = auth.user_id
        param_user = params.get("user_id")
        if token_user and param_user and str(token_user) != str(param_user):
            raise PermissionError("user_id mismatch — tier boundary violation")

    pg_params = {k: v for k, v in params.items()}
    cursor = connection.cursor()
    try:
        cursor.execute(sql, pg_params)
        columns = [desc[0] for desc in cursor.description] if cursor.description else []
        rows: list[SqlRow] = []
        for record in cursor.fetchall():
            fields = tuple(
                SqlField(key=col, value=record[i]) for i, col in enumerate(columns)
            )
            rows.append(SqlRow(fields=fields))
        return rows
    finally:
        cursor.close()
