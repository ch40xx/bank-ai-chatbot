"""LangGraph pipeline wiring for the bank chatbot."""

from __future__ import annotations

from typing import TypedDict

from langgraph.graph import END, StateGraph

from config.disclaimers import (
    CLARIFY_AMBIGUOUS,
    REFUSAL_OFF_TOPIC,
    REFUSAL_UNAUTHORIZED,
    UNABLE_TO_VERIFY,
)
from config.settings import settings
from schemas.auth import AuthContext
from schemas.context import ContextBundle
from schemas.predicate import Intent, Predicate
from schemas.query_plan import QueryPlan
from schemas.response import DraftAnswer, FilteredResponse, VerificationResult
from schemas.validation import ValidationResult
from stages.auth_gate import verify_auth
from stages.context_assembly import assemble_context
from stages.domain_gate import (
    DomainDecision,
    DomainGateResult,
    check_domain_relevance,
    classify_domain_llm,
)
from stages.generation import generate_answer
from stages.output_filter import filter_output
from stages.predicate_extraction import extract_predicate
from stages.template_binding import bind_predicate_to_template
from stages.validation_loop import increment_retry, should_retry_validation, validate_predicate
from stages.verification import verify_claims


class PipelineState(TypedDict, total=False):
    raw_query: str
    token: str | None
    auth: AuthContext
    domain_result: DomainGateResult
    predicate: Predicate | None
    validation_result: ValidationResult | None
    query_plan: QueryPlan | None
    context: ContextBundle | None
    draft: DraftAnswer | None
    verification_result: VerificationResult | None
    filtered_response: FilteredResponse | None
    final_response: str
    verification_retry_count: int
    error_status: int


def node_auth_gate(state: PipelineState) -> PipelineState:
    result = verify_auth(state.get("token"))
    if not result.success:
        return {
            "final_response": result.error_message or REFUSAL_UNAUTHORIZED,
            "error_status": result.status_code,
        }
    return {"auth": result.context}


def node_domain_gate(state: PipelineState) -> PipelineState:
    result = check_domain_relevance(state["raw_query"])
    if result.decision == DomainDecision.UNCERTAIN:
        llm_decision = classify_domain_llm(state["raw_query"])
        if llm_decision == DomainDecision.REJECT:
            result = DomainGateResult(
                decision=DomainDecision.REJECT,
                similarity=result.similarity,
                refusal_text=REFUSAL_OFF_TOPIC,
                skip_llm=False,
            )
        else:
            result = DomainGateResult(
                decision=DomainDecision.ACCEPT,
                similarity=result.similarity,
                skip_llm=False,
            )
    return {"domain_result": result}


def node_predicate_extraction(state: PipelineState) -> PipelineState:
    errors: tuple[str, ...] = ()
    vr = state.get("validation_result")
    if vr and not vr.valid:
        errors = vr.errors
    predicate = extract_predicate(state["raw_query"], validation_errors=errors)
    return {"predicate": predicate}

def node_validation_loop(state: PipelineState) -> PipelineState:
    predicate = state["predicate"]
    auth = state["auth"]
    assert predicate is not None and auth is not None

    prev = state.get("validation_result")
    prev_retry_count = prev.retry_count if prev else 0

    result = validate_predicate(predicate, auth)
    
    # Increment retry count if validation failed
    if not result.valid:
        new_retry_count = prev_retry_count + 1
        result = ValidationResult(
            valid=result.valid,
            errors=result.errors,
            retry_count=new_retry_count,
        )

    return {"validation_result": result}

def node_template_binding(state: PipelineState) -> PipelineState:
    predicate = state["predicate"]
    auth = state["auth"]
    assert predicate is not None and auth is not None

    plan, bind_result = bind_predicate_to_template(predicate, auth)
    if not bind_result.valid:
        vr = state.get("validation_result")
        retry_count = (vr.retry_count if vr else 0) + 1
        return {
            "validation_result": ValidationResult(
                valid=False,
                errors=bind_result.errors,
                retry_count=retry_count,
            ),
        }
    return {"query_plan": plan}


def node_context_assembly(state: PipelineState) -> PipelineState:
    context = assemble_context(
        state["auth"],
        state["predicate"],
        state["query_plan"],
    )
    return {"context": context}


def node_generation(state: PipelineState) -> PipelineState:
    draft = generate_answer(state["predicate"], state["context"])
    return {"draft": draft}


def node_verification(state: PipelineState) -> PipelineState:
    result = verify_claims(state["draft"], state["context"])
    failures = state.get("verification_retry_count", 0) + (not result.all_supported)
    return {"verification_result": result, "verification_retry_count": failures}


def node_output_filter(state: PipelineState) -> PipelineState:
    intent = state["predicate"].intent if state.get("predicate") else Intent.PRODUCT_INFO
    filtered = filter_output(state["draft"].text, state["auth"].tier, intent)
    return {"filtered_response": filtered, "final_response": filtered.final_text}


def node_escalate_clarify(_state: PipelineState) -> PipelineState:
    return {"final_response": CLARIFY_AMBIGUOUS}


def node_refuse_off_topic(state: PipelineState) -> PipelineState:
    text = state.get("domain_result")
    refusal = text.refusal_text if text and text.refusal_text else REFUSAL_OFF_TOPIC
    return {"final_response": refusal}


def node_unable_to_verify(_state: PipelineState) -> PipelineState:
    return {"final_response": UNABLE_TO_VERIFY}


def node_refuse_unauthorized(state: PipelineState) -> PipelineState:
    return {"final_response": state.get("final_response", REFUSAL_UNAUTHORIZED)}


def _route_after_auth(state: PipelineState) -> str:
    if state.get("error_status") == 401:
        return "refuse_unauthorized"
    return "domain_gate"


def _route_after_domain(state: PipelineState) -> str:
    dr = state.get("domain_result")
    if dr and dr.decision == DomainDecision.REJECT:
        return "refuse_off_topic"
    return "predicate_extraction"


def _route_after_validation(state: PipelineState) -> str:
    predicate = state.get("predicate")
    if predicate and predicate.intent == Intent.OFF_TOPIC:
        return "refuse_off_topic"
    vr = state.get("validation_result")
    if vr and not vr.valid:
        if should_retry_validation(vr):
            updated = increment_retry(vr)
            state["validation_result"] = updated
            return "predicate_extraction"
        return "escalate_clarify"
    return "template_binding"


def _route_after_binding(state: PipelineState) -> str:
    vr = state.get("validation_result")
    if vr and not vr.valid:
        if should_retry_validation(vr):
            return "predicate_extraction"
        return "escalate_clarify"
    if not state.get("query_plan"):
        return "escalate_clarify"
    return "context_assembly"


def _route_after_verification(state: PipelineState) -> str:
    vr = state.get("verification_result")
    failures = state.get("verification_retry_count", 0)
    if vr and not vr.all_supported:
        if failures <= settings.verification_retry_cap:
            return "generation"
        return "unable_to_verify_response"
    return "output_filter"


def build_pipeline():
    graph = StateGraph(PipelineState)

    graph.add_node("auth_gate", node_auth_gate)
    graph.add_node("domain_gate", node_domain_gate)
    graph.add_node("predicate_extraction", node_predicate_extraction)
    graph.add_node("validation_loop", node_validation_loop)
    graph.add_node("template_binding", node_template_binding)
    graph.add_node("context_assembly", node_context_assembly)
    graph.add_node("generation", node_generation)
    graph.add_node("verification", node_verification)
    graph.add_node("output_filter", node_output_filter)
    graph.add_node("escalate_clarify", node_escalate_clarify)
    graph.add_node("refuse_off_topic", node_refuse_off_topic)
    graph.add_node("unable_to_verify_response", node_unable_to_verify)
    graph.add_node("refuse_unauthorized", node_refuse_unauthorized)

    graph.set_entry_point("auth_gate")

    graph.add_conditional_edges("auth_gate", _route_after_auth)
    graph.add_conditional_edges("domain_gate", _route_after_domain)
    graph.add_edge("predicate_extraction", "validation_loop")
    graph.add_conditional_edges("validation_loop", _route_after_validation)
    graph.add_conditional_edges("template_binding", _route_after_binding)
    graph.add_edge("context_assembly", "generation")
    graph.add_edge("generation", "verification")
    graph.add_conditional_edges("verification", _route_after_verification)
    graph.add_edge("output_filter", END)
    graph.add_edge("escalate_clarify", END)
    graph.add_edge("refuse_off_topic", END)
    graph.add_edge("unable_to_verify_response", END)
    graph.add_edge("refuse_unauthorized", END)

    return graph.compile()


def run_pipeline(query: str, token: str | None = None) -> PipelineState:
    pipeline = build_pipeline()
    initial: PipelineState = {"raw_query": query, "token": token, "verification_retry_count": 0}
    return pipeline.invoke(initial)
