"""Context assembly — tier-enforced SQL + vector retrieval."""

from __future__ import annotations

from schemas.auth import AccessTier, AuthContext
from schemas.context import ContextBundle, RetrievedChunk, SqlField, SqlRow
from schemas.predicate import Intent, Predicate
from schemas.query_plan import QueryPlan
from rule_engine.engine.query_router import get_rule_sql


def assemble_context(
    auth: AuthContext,
    predicate: Predicate,
    plan: QueryPlan,
    db_connection=None,
    embedder=None,
) -> ContextBundle:
    sql_rows: list[SqlRow] = []
    chunks: list[RetrievedChunk] = []
    source_ids: list[str] = []

    if _requires_sql(predicate.intent):
        sql_rows = _fetch_sql_rows(auth, plan, db_connection)
        for i, row in enumerate(sql_rows):
            source_ids.append(f"sql:{plan.rule_name}:{i}")

    if _requires_retrieval(predicate.intent, auth.tier):
        chunks = _fetch_chunks(predicate.raw_query, auth.tier, embedder)
        for chunk in chunks:
            source_ids.append(chunk.source_id)

    return ContextBundle(
        sql_rows=tuple(sql_rows),
        retrieved_chunks=tuple(chunks),
        source_ids=tuple(source_ids),
    )


def _requires_sql(intent: Intent) -> bool:
    return intent in (
        Intent.BALANCE_INQUIRY,
        Intent.RATE_INQUIRY,
        Intent.TRANSACTION_HISTORY,
        Intent.PRODUCT_INFO,
    )


def _requires_retrieval(intent: Intent, tier: AccessTier) -> bool:
    if intent == Intent.PRODUCT_INFO:
        return True
    if tier in (AccessTier.INTERNAL, AccessTier.PERSONAL):
        return intent in (Intent.RATE_INQUIRY, Intent.PRODUCT_INFO)
    return False


def _fetch_sql_rows(
    auth: AuthContext,
    plan: QueryPlan,
    db_connection,
) -> list[SqlRow]:
    sql = get_rule_sql(plan.rule_name)
    if sql is None:
        return []

    params = plan.params_dict()

    if db_connection is None:
        return _mock_sql_rows(plan, auth)

    from db.executor import execute_query

    rows = execute_query(db_connection, sql, params, auth)
    return rows


def _mock_sql_rows(plan: QueryPlan, auth: AuthContext) -> list[SqlRow]:
    """Deterministic mock data for tests without Postgres."""
    if "balance" in plan.rule_name:
        return [
            SqlRow(
                fields=(
                    SqlField(key="account_ref", value="savings"),
                    SqlField(key="balance", value=12500.50),
                    SqlField(key="currency", value="USD"),
                    SqlField(key="as_of", value="2026-07-20T12:00:00Z"),
                )
            )
        ]
    if "rate" in plan.rule_name:
        return [
            SqlRow(
                fields=(
                    SqlField(key="account_ref", value="savings"),
                    SqlField(key="rate_type", value="APY"),
                    SqlField(key="rate_value", value=4.25),
                    SqlField(key="effective_date", value="2026-01-01"),
                )
            )
        ]
    if "transaction" in plan.rule_name:
        return [
            SqlRow(
                fields=(
                    SqlField(key="txn_id", value="TXN-001"),
                    SqlField(key="txn_date", value="2026-07-15"),
                    SqlField(key="amount", value=-45.99),
                    SqlField(key="description", value="Grocery Store"),
                )
            )
        ]
    if "product" in plan.rule_name:
        return [
            SqlRow(
                fields=(
                    SqlField(key="product_code", value="SAV-001"),
                    SqlField(key="name", value="Premium Savings"),
                    SqlField(key="description", value="High-yield savings account"),
                    SqlField(key="min_balance", value=100),
                )
            )
        ]
    return []


def _fetch_chunks(
    query: str,
    tier: AccessTier,
    embedder,
) -> list[RetrievedChunk]:
    # Mock chunks — real implementation queries pgvector with embedder
    tier_label = tier.value
    return [
        RetrievedChunk(
            source_id=f"doc:{tier_label}:policy-001",
            text=(
                f"[{tier_label.upper()}] Standard overdraft fee is $35 per occurrence. "
                "Savings APY rates are published monthly."
            ),
            score=0.82,
        )
    ]
