"""Audit log — parameterized insert per query."""

from __future__ import annotations

import json
from datetime import datetime, timezone


def log_query(
    connection,
    session_id: str,
    raw_query: str,
    final_response: str,
    metadata: dict | None = None,
) -> None:
    sql = (
        "INSERT INTO audit_log (session_id, query_text, response_text, metadata, created_at) "
        "VALUES (%(session_id)s, %(query_text)s, %(response_text)s, %(metadata)s, %(created_at)s)"
    )
    params = {
        "session_id": session_id,
        "query_text": raw_query,
        "response_text": final_response,
        "metadata": json.dumps(metadata or {}),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    cursor = connection.cursor()
    try:
        cursor.execute(sql, params)
        connection.commit()
    finally:
        cursor.close()
