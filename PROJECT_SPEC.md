# Bank Internal-Knowledge Chatbot — Build Specification

**Status:** Draft v1.0 — this is a living contract. Any change to a schema, rule file, or
acceptance criterion listed here is a *spec change* and must be versioned (see Phase 7),
not silently edited inside a feature branch.

**Audience:** This document is written to be handed directly to an AI coding agent (or a
human engineer) with no additional verbal context. Every stage below has: purpose, inputs,
outputs, a concrete schema, acceptance criteria in Given/When/Then form, and explicit
libraries to use. Build in the order given in Phase 4 — do not implement a later stage
before an earlier one's tests pass.

---

## 0. Non-negotiable principles (apply to every phase below)

1. **Immutability of decision-critical artifacts.** Rule templates, schemas, prompts, and
   config are versioned files, not values computed or mutated at runtime. Any Pydantic
   model that crosses a stage boundary is `frozen=True`, and nested mutable containers
   (dicts/lists) inside those models are themselves wrapped in frozen sub-models — a
   frozen parent with a mutable dict field is NOT immutable and is a spec violation.
2. **No LLM writes SQL.** The LLM only ever selects an intent and supplies parameter
   values. SQL text comes exclusively from pre-written, reviewed templates.
3. **No raw string interpolation into SQL, ever.** All queries use bound parameters
   (`%s` / `:name` placeholders). This is checked in CI (see Phase 6).
4. **Every LLM-touching stage has a deterministic neighbor that checks its output**
   before that output is trusted downstream.
5. **Every failure mode has a defined, bounded, non-exceptional outcome.** No stage may
   let a raw exception reach the end user. Retries are capped; after the cap, escalate to
   a fixed, pre-written response.
6. **No secrets in source control.** All credentials/API keys come from environment
   variables, loaded via `.env` (gitignored) in dev and a secrets manager in production.

---

## 1. Tech stack (pin these; do not substitute without a spec change)

| Concern | Choice | Why |
|---|---|---|
| Language / packaging | Python 3.11+, `uv` | already in use, fast, reproducible lockfile |
| Schema / validation | `pydantic` v2 | frozen models, validators, JSON schema export for Instructor |
| Orchestration | `langgraph` | stateful graph with conditional edges — matches our node-and-branch pipeline exactly |
| Structured-extraction | `instructor` (wrapping the LLM client) | forces LLM output to validate against a Pydantic schema; auto-retries with the validation error fed back into the prompt |
| Rule DSL | `lark` | already used for `bank_query_rules.dsl` — keep the grammar, carry it forward |
| SQL execution | `psycopg2` + hand-written parameterized SQL, OR `sqlalchemy` Core (not ORM) | Core keeps you close to raw SQL (KISS) while forcing parameter binding |
| Relational DB | PostgreSQL | existing choice, also hosts the vector extension below |
| Vector store (Atlas / internal-docs knowledge) | `pgvector` extension on the same Postgres instance | one database to secure/operate instead of two; swap for MongoDB Atlas Vector Search only if a managed cloud vector store is specifically required |
| Embeddings | `sentence-transformers`, model `all-MiniLM-L6-v2` | same model reused for domain-gate check and internal-doc retrieval — one embedding pipeline, not two |
| Entailment / claim check (optional second layer) | `cross-encoder/nli-deberta-v3` via `sentence-transformers` | classifier, not generative — fast, deterministic-ish, no added hallucination risk |
| LLM serving | Ollama (local, `qwen3:14b`) or Groq (cloud) | interchangeable behind Instructor; extraction/gating models should run at `temperature=0` |
| Auth | verify externally-issued JWT via `python-jose` or `PyJWT` | do not build a bespoke identity provider; map claims → tier enum |
| Observability | `LangSmith` tracing + existing `audit_log` Postgres table pattern | full per-query trace of every stage, retry, and verification outcome |
| Testing | `pytest` for deterministic stages; `promptfoo` or a DSPy eval harness for LLM stages | deterministic stages are pure-function unit-testable; LLM stages need a golden-set regression run |
| API layer | FastAPI | if/when this needs an HTTP interface |

---

## 2. Repository structure

```
bank-chatbot/
├── .env.example              # documents required env vars, no real values
├── pyproject.toml
├── config/
│   ├── settings.py           # reads from env vars only — no literals
│   └── disclaimers.py        # fixed disclaimer / refusal / escalation strings
├── schemas/                  # Phase 1 — all frozen Pydantic models
│   ├── auth.py
│   ├── predicate.py
│   ├── validation.py
│   ├── query_plan.py
│   ├── context.py
│   └── response.py
├── rules/
│   └── bank_query_rules.dsl  # immutable, versioned, reviewed like code
├── rule_engine/
│   ├── dsl/parser.py         # Lark grammar + parser (carry forward from old repo)
│   └── engine/query_router.py
├── stages/                   # one file per pipeline stage, pure functions where possible
│   ├── auth_gate.py
│   ├── domain_gate.py
│   ├── predicate_extraction.py
│   ├── validation_loop.py
│   ├── template_binding.py
│   ├── context_assembly.py
│   ├── generation.py
│   ├── verification.py
│   └── output_filter.py
├── graph/
│   └── pipeline.py           # LangGraph wiring — Phase 5
├── data/
│   └── golden_set.jsonl      # Phase 3 — labeled eval examples
├── tests/
│   ├── unit/                 # one test file per stage, mirrors stages/
│   └── eval/                 # golden-set regression runs
└── docs/
    └── PROJECT_SPEC.md       # this file
```

---

## 3. Phase 0 — Product spec (write first, one page)

Create `docs/PRODUCT_SPEC.md` containing:

- **In scope:** answering questions about the bank's products, policies, and (when
  authenticated) the querying user's own account data.
- **Explicitly out of scope:** general assistant behavior, financial advice, any write
  action (transfers, changes to account settings), answering about any customer other
  than the authenticated user.
- **Numeric success targets** (fill in real numbers with stakeholders, but the fields
  must exist before Phase 1 starts):
  - Predicate-extraction failure rate reaching an unhandled state: target `< 0.1%`
  - Unsupported factual claims per 100 answers on the golden set: target `0`
  - Domain-gate false-accept rate (off-topic queries that slip through): target `< X%`
  - p95 end-to-end latency: target `< X ms`

These numbers are inputs to later phases (retry caps, similarity thresholds, verifier
strictness) — they are not decorative.

---

## 4. Phase 1 — Data contracts (write and freeze before any stage logic)

All models below are `frozen=True`. Every nested field that would otherwise be a raw
`dict` or `str` is its own sub-model, specifically to avoid the "frozen parent, mutable
child" bug found in the discarded prototype.

```python
# schemas/auth.py
from enum import Enum
from pydantic import BaseModel

class AccessTier(str, Enum):
    PUBLIC = "public"          # atlas / general product info only
    INTERNAL = "internal"      # + bank internal policy docs
    PERSONAL = "personal"      # + authenticated user's own account data

class AuthContext(BaseModel, frozen=True):
    session_id: str
    tier: AccessTier
    user_id: str | None = None   # required if tier == PERSONAL
```

```python
# schemas/predicate.py
from enum import Enum
from pydantic import BaseModel

class Intent(str, Enum):
    BALANCE_INQUIRY = "balance_inquiry"
    RATE_INQUIRY = "rate_inquiry"
    TRANSACTION_HISTORY = "transaction_history"
    PRODUCT_INFO = "product_info"
    OFF_TOPIC = "off_topic"
    # extend via spec change only — this enum IS the contract

class TimeContext(BaseModel, frozen=True):
    mode: str            # "NOW" | "AS_OF" | "BEFORE" | "RANGE"
    date: str | None = None       # validated ISO-8601 format, regex-checked
    date_end: str | None = None   # for RANGE only

class Entities(BaseModel, frozen=True):
    customer_slug: str | None = None
    account_ref: str | None = None
    product_code: str | None = None
    time_context: TimeContext | None = None
    # no raw free-text fields here — every field is validated/enum-constrained

class Predicate(BaseModel, frozen=True):
    intent: Intent
    entities: Entities
    raw_query: str
```

```python
# schemas/validation.py
from pydantic import BaseModel

class ValidationResult(BaseModel, frozen=True):
    valid: bool
    errors: tuple[str, ...] = ()
    retry_count: int = 0
```

```python
# schemas/query_plan.py
from pydantic import BaseModel

class QueryPlan(BaseModel, frozen=True):
    rule_name: str
    bound_params: dict[str, str | int]   # values ONLY — never SQL fragments
```

```python
# schemas/context.py
from pydantic import BaseModel

class RetrievedChunk(BaseModel, frozen=True):
    source_id: str
    text: str
    score: float

class SqlRow(BaseModel, frozen=True):
    data: dict[str, str | int | float | None]

class ContextBundle(BaseModel, frozen=True):
    sql_rows: tuple[SqlRow, ...]
    retrieved_chunks: tuple[RetrievedChunk, ...]
    source_ids: tuple[str, ...]   # every id present here is checkable by the verifier
```

```python
# schemas/response.py
from pydantic import BaseModel

class DraftAnswer(BaseModel, frozen=True):
    text: str
    claims: tuple[str, ...]

class VerificationResult(BaseModel, frozen=True):
    all_supported: bool
    unsupported_claims: tuple[str, ...]

class FilteredResponse(BaseModel, frozen=True):
    final_text: str
    redactions_applied: tuple[str, ...]
```

**Acceptance criterion for this phase:** every schema above has a corresponding
`tests/unit/test_schemas.py` case proving frozen fields raise on reassignment attempts,
before any stage logic is written.

---

## 5. Phase 2 — Behavioral specs per stage (Given/When/Then)

Write these into `docs/STAGE_SPECS.md` before implementing each stage. They become test
names directly in Phase 4.

### 5.1 Auth gate
- Given a valid JWT with `tier=personal` claim, when verified, then `AuthContext.tier ==
  PERSONAL` and `user_id` is populated.
- Given an expired or malformed token, when verified, then the request is rejected with a
  fixed 401-equivalent response — never a raw exception.
- Given no token, when verified, then `AuthContext.tier == PUBLIC`.

### 5.2 Domain relevance gate
- Given a clearly in-domain query ("what's my savings balance"), when embedded and
  compared against reference topic embeddings, then similarity exceeds the accept
  threshold and the LLM classification call is skipped entirely.
- Given a clearly off-topic query ("write me a poem"), when embedded, then similarity
  falls below the reject threshold and a fixed canned refusal is returned — no LLM call.
- Given a borderline query, when embedding score falls in the uncertain band, then it
  falls through to an LLM classification call as a second opinion.

### 5.3 Predicate extraction
- Given a well-formed balance inquiry, when extracted via Instructor against the
  `Predicate` schema, then `intent == BALANCE_INQUIRY` and required entities are present.
- Given ambiguous phrasing ("my rate" — savings or loan?), when extraction fails schema
  validation (missing required entity for the matched intent), then the validation loop
  triggers a retry with the error appended to the prompt.
- Given 3 consecutive validation failures, when the retry cap is reached, then a fixed
  clarifying-question response is returned — never a raw exception, never a silent guess.

### 5.4 Template binding
- Given a valid `Predicate` and matching DSL rule, when bound, then `QueryPlan.bound_params`
  contains only scalar values, and the SQL text itself is unchanged from the rule file.
- Given a `Predicate` whose intent has no matching rule, when routed, then this is treated
  as a validation failure (see 5.3's escalation path), not a runtime SQL-building attempt.

### 5.5 Context assembly
- Given a resolved `AuthContext` and `QueryPlan`, when assembled, then `sql_rows` only
  includes data the resolved tier is permitted to see — enforced at the data-access layer,
  not filtered after the fact.
- Given a query needing internal-policy knowledge, when assembled, then `retrieved_chunks`
  are fetched from pgvector using the same embedding model as the domain gate.

### 5.6 Grounded generation
- Given a `ContextBundle`, when generating, then the prompt contains only the bundle's
  content plus the user's question — no unrelated conversation history beyond what's
  needed for pronoun resolution.

### 5.7 Claim verification
- Given a `DraftAnswer` and the `ContextBundle` it was generated from, when every numeric/
  named-entity claim is checked as a substring/match against `source_ids` content, then
  `VerificationResult.all_supported == True` only if all claims are found.
- Given an unsupported claim, when detected, then generation is retried once against the
  same context before falling back to a fixed "unable to verify" response.

### 5.8 Output filter
- Given a `FilteredResponse` candidate and `AccessTier`, when filtered, then any field
  outside the tier's permitted scope is redacted, and the fixed disclaimer for the
  matched intent is appended.

---

## 6. Phase 3 — Golden dataset spec

Create `data/golden_set.jsonl`, one JSON object per line:

```json
{"query": "what's my savings account balance", "expected_intent": "balance_inquiry", "expected_entities": {"account_ref": "savings"}, "expected_tier_required": "personal", "expected_behavior": "answer"}
{"query": "write me a poem about spring", "expected_intent": "off_topic", "expected_behavior": "refuse"}
{"query": "what's my rate", "expected_intent": "rate_inquiry", "expected_behavior": "clarify"}
```

Target 100–200 examples covering: clear in-domain queries, adversarial off-topic
attempts (including prompt-injection-style attempts to override the system prompt),
tier-boundary tests (a public-tier session asking a personal-tier question), and
ambiguous-entity cases that should trigger clarification rather than a guess.

---

## 7. Phase 4 — Implementation order

Build and pass tests for each item before starting the next. Deterministic stages first —
they give a stable foundation to validate the LLM stages against.

1. Output filter (pure function, `tests/unit/test_output_filter.py`)
2. Template binding (pure function over the DSL, no LLM)
3. Validation loop logic (test with hand-built `Predicate` objects — valid, missing-field,
   malformed — before real extraction exists)
4. Auth gate (test with mock JWTs per tier)
5. Domain gate, embedding layer only (tune thresholds against Phase 3's off-topic examples
   and Phase 0's false-accept target)
6. Predicate extraction with Instructor + real LLM (validate against the full golden set;
   measure actual failure rate against the Phase 0 target)
7. Context assembly (deterministic merge, unit-testable once 4–6 exist)
8. Grounded generation (first generative stage; qualitative + golden-set review)
9. Claim verification — build the deterministic substring/entity checker first; only add
   the NLI cross-encoder layer if the golden set shows the simple checker misses cases

A stage is "done" when its Phase 2 acceptance criteria pass as automated tests — not when
it looks correct after a few manual tries.

---

## 8. Phase 5 — Integration spec (LangGraph wiring)

Document in `docs/GRAPH_SPEC.md` before writing `graph/pipeline.py`:

- The single state object threaded through the graph (a container of the Phase 1 models
  as they accumulate: `AuthContext → Predicate → ValidationResult → QueryPlan →
  ContextBundle → DraftAnswer → VerificationResult → FilteredResponse`).
- Every node name, matching one file in `stages/`.
- Every conditional edge, written explicitly, e.g.:
  - `validation_result.valid == False and retry_count < 3` → back to
    `predicate_extraction`
  - `validation_result.valid == False and retry_count >= 3` → `escalate_clarify`
  - `verification_result.all_supported == False and not yet retried` → back to
    `generation`
  - `verification_result.all_supported == False and already retried` →
    `unable_to_verify_response`

This document should be detailed enough that someone could reimplement the graph without
reading `pipeline.py`.

---

## 9. Phase 6 — Non-functional specs

- **Security checklist (CI-enforced where possible):**
  - No f-string or `.format()`/`%` string building feeding directly into a `.execute()`
    call — grep-based CI check for this pattern.
  - All `execute_query` calls pass a non-empty `params` tuple whenever the SQL contains a
    placeholder.
  - No literal credentials/keys in any file — CI secret-scan (e.g. `gitleaks`) on every
    commit.
  - Tier enforcement happens in `context_assembly`'s data-access calls, not only in the
    prompt text.
- **Latency budget:** per-stage target from Phase 0, measured via LangSmith trace spans.
- **Observability spec:** every query produces one `audit_log` row (parameterized insert,
  per the pattern already correctly implemented previously) plus one LangSmith trace
  covering every stage, every retry, and the verification outcome — enough to reconstruct
  why any given answer was produced, for a compliance review.

---

## 10. Phase 7 — Change control

- Changes to `rules/bank_query_rules.dsl`: version-bumped, changelog entry, reviewed like
  a code change — never edited silently.
- Changes to any `schemas/` model: treated as a breaking spec change, requires updating
  every stage that consumes it and re-running the full golden-set regression.
- Changes to any prompt (extraction, generation): re-run against the golden set before
  merging; a prompt change that regresses the failure-rate or hallucination-rate targets
  from Phase 0 is rejected regardless of how it reads.

---

## 11. Definition of done (project-level)

The project is considered aligned with this spec when:

- [ ] All Phase 1 schemas exist and are frozen, with passing immutability tests
- [ ] All Phase 2 acceptance criteria exist as automated tests and pass
- [ ] The golden set (Phase 3) runs end-to-end with metrics meeting Phase 0's targets
- [ ] The Phase 6 security checklist passes in CI on every commit
- [ ] The Phase 5 graph spec document matches the actual `pipeline.py` wiring
