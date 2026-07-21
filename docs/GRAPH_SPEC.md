# LangGraph Pipeline Specification

## State object

The graph threads a single `PipelineState` TypedDict containing accumulated artifacts from each stage:

| Field | Type | Set by |
|---|---|---|
| `raw_query` | `str` | Input |
| `token` | `str \| None` | Input |
| `auth` | `AuthContext` | `auth_gate` |
| `domain_result` | `DomainGateResult` | `domain_gate` |
| `predicate` | `Predicate \| None` | `predicate_extraction` |
| `validation_result` | `ValidationResult \| None` | `validation_loop` |
| `query_plan` | `QueryPlan \| None` | `template_binding` |
| `context` | `ContextBundle \| None` | `context_assembly` |
| `draft` | `DraftAnswer \| None` | `generation` |
| `verification_result` | `VerificationResult \| None` | `verification` |
| `filtered_response` | `FilteredResponse \| None` | `output_filter` |
| `final_response` | `str` | Terminal nodes |
| `verification_retry_count` | `int` | `verification` retry tracking |
| `error_status` | `int` | `auth_gate` on failure |

## Nodes

1. **auth_gate** — verify JWT → `AuthContext` or 401
2. **domain_gate** — embedding similarity ± LLM fallback
3. **predicate_extraction** — Instructor → `Predicate`
4. **validation_loop** — validate predicate + binding feasibility
5. **template_binding** — DSL rule → `QueryPlan`
6. **context_assembly** — SQL + vector retrieval → `ContextBundle`
7. **generation** — grounded answer → `DraftAnswer`
8. **verification** — claim check → `VerificationResult`
9. **output_filter** — redact + disclaimers → `FilteredResponse`
10. **escalate_clarify** — fixed clarifying question (terminal)
11. **refuse_off_topic** — fixed refusal (terminal)
12. **unable_to_verify_response** — fixed unable-to-verify (terminal)

## Conditional edges

```
START → auth_gate
auth_gate → refuse_unauthorized (if auth failed) | domain_gate (if success)
domain_gate → refuse_off_topic (REJECT) | predicate_extraction (ACCEPT)
domain_gate → domain_llm_check (UNCERTAIN) → refuse_off_topic | predicate_extraction
predicate_extraction → validation_loop
validation_loop → predicate_extraction (valid=False AND retry_count < 3)
validation_loop → escalate_clarify (valid=False AND retry_count >= 3)
validation_loop → template_binding (valid=True)
template_binding → escalate_clarify (binding failed)
template_binding → context_assembly (binding success)
context_assembly → generation
generation → verification
verification → generation (all_supported=False AND verification_retry_count < 1)
verification → unable_to_verify_response (all_supported=False AND already retried)
verification → output_filter (all_supported=True)
output_filter → END
escalate_clarify → END
refuse_off_topic → END
unable_to_verify_response → END
refuse_unauthorized → END
```

## Terminal responses

| Node | Response source |
|---|---|
| `refuse_unauthorized` | `REFUSAL_UNAUTHORIZED` |
| `refuse_off_topic` | `REFUSAL_OFF_TOPIC` |
| `escalate_clarify` | `CLARIFY_AMBIGUOUS` |
| `unable_to_verify_response` | `UNABLE_TO_VERIFY` |
| `output_filter` | `FilteredResponse.final_text` |
