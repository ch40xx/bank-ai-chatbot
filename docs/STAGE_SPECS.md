# Stage Behavioral Specs (Given/When/Then)

These specs map directly to automated test names in `tests/unit/`.

## 5.1 Auth gate

| ID | Given | When | Then |
|---|---|---|---|
| AUTH-01 | A valid JWT with `tier=personal` and `sub=user-123` | Verified | `AuthContext.tier == PERSONAL` and `user_id == "user-123"` |
| AUTH-02 | An expired JWT | Verified | Fixed 401-equivalent rejection, no raw exception |
| AUTH-03 | A malformed token string | Verified | Fixed 401-equivalent rejection, no raw exception |
| AUTH-04 | No token provided | Verified | `AuthContext.tier == PUBLIC`, anonymous session |

## 5.2 Domain relevance gate

| ID | Given | When | Then |
|---|---|---|---|
| DOM-01 | Clearly in-domain query ("what's my savings balance") | Embedded and scored | Similarity > accept threshold → pass, LLM skipped |
| DOM-02 | Clearly off-topic ("write me a poem") | Embedded and scored | Similarity < reject threshold → canned refusal, no LLM |
| DOM-03 | Borderline query (similarity in uncertain band) | Scored | Falls through to LLM classification as second opinion |

## 5.3 Predicate extraction

| ID | Given | When | Then |
|---|---|---|---|
| PRED-01 | Well-formed balance inquiry | Extracted via Instructor | `intent == BALANCE_INQUIRY`, required entities present |
| PRED-02 | Ambiguous phrasing ("my rate") | Schema validation fails | Validation loop retries with error in prompt |
| PRED-03 | 3 consecutive validation failures | Retry cap reached | Fixed clarifying-question response, no exception |

## 5.4 Template binding

| ID | Given | When | Then |
|---|---|---|---|
| BIND-01 | Valid Predicate + matching DSL rule | Bound | `bound_params` contains only scalars; SQL unchanged from rule |
| BIND-02 | Predicate intent with no matching rule | Routed | Validation failure → escalation path, no runtime SQL building |

## 5.5 Context assembly

| ID | Given | When | Then |
|---|---|---|---|
| CTX-01 | PERSONAL tier + balance QueryPlan | Assembled | `sql_rows` scoped to authenticated user_id only |
| CTX-02 | PUBLIC tier + personal QueryPlan | Assembled | Tier violation → empty sql_rows or access denied |
| CTX-03 | Query needing policy knowledge | Assembled | `retrieved_chunks` from pgvector via same embedding model |

## 5.6 Grounded generation

| ID | Given | When | Then |
|---|---|---|---|
| GEN-01 | ContextBundle with sql_rows and chunks | Generated | Prompt contains only bundle content + user question |

## 5.7 Claim verification

| ID | Given | When | Then |
|---|---|---|---|
| VER-01 | DraftAnswer with claims all in ContextBundle | Verified | `all_supported == True` |
| VER-02 | DraftAnswer with unsupported claim | Verified | Retry generation once, then "unable to verify" fallback |

## 5.8 Output filter

| ID | Given | When | Then |
|---|---|---|---|
| OUT-01 | Verified answer + PERSONAL tier | Filtered | Disclaimer appended, no over-tier redactions |
| OUT-02 | Answer containing internal-only markers + PUBLIC tier | Filtered | Internal content redacted, public disclaimer appended |
