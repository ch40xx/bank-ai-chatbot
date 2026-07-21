# Bank Internal-Knowledge Chatbot — Product Spec

## In scope

- Answering questions about the bank's products, policies, and fee schedules (public tier).
- Answering questions from authenticated internal staff about internal policy documents (internal tier).
- Answering questions from authenticated customers about **their own** account data: balances, rates, transaction history (personal tier).
- Grounded responses: every factual claim must trace to SQL results or retrieved document chunks.
- Tier-aware access control enforced at the data layer, not only in prompts.

## Explicitly out of scope

- General-purpose assistant behavior (poems, coding help, trivia).
- Financial advice or investment recommendations.
- Any write action: transfers, payments, account setting changes.
- Answering about any customer other than the authenticated user.
- Building a bespoke identity provider (JWT verification only).

## Numeric success targets

| Metric | Target | Notes |
|---|---|---|
| Predicate-extraction failure rate reaching unhandled state | < 0.1% | After retry cap → clarifying question, never raw exception |
| Unsupported factual claims per 100 answers (golden set) | 0 | Deterministic claim checker against source_ids |
| Domain-gate false-accept rate (off-topic slip-through) | < 2% | Tune reject threshold against golden off-topic set |
| p95 end-to-end latency | < 8000 ms | Includes embedding + optional LLM calls; local Ollama baseline |

These numbers drive retry caps, similarity thresholds, and verifier strictness in implementation.

## Primary users

1. **Public visitors** — product info from Atlas knowledge base.
2. **Bank employees** — internal policy docs + product info.
3. **Authenticated customers** — personal account queries scoped to their user_id.

## Success criteria (product-level)

- User receives a clear answer, refusal, or clarifying question — never a stack trace.
- Personal data never leaks across user boundaries.
- Off-topic and adversarial prompts are refused with fixed canned responses.
