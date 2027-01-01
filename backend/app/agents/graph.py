"""Real LangGraph orchestration with bounded nodes and explicit failure states."""
from datetime import datetime, timezone
from typing import TypedDict
import logging
from langgraph.graph import StateGraph, START, END
from pydantic import TypeAdapter
from app.config import Settings
from app.agents.planner import plan_discovery
from app.agents.reliability import retry_read
from app.observability import observed_node
from app.integrations.contracts import Services
from app.schemas.models import (
    BusinessProfile, FinanceInput, DiscoveryPlan, Opportunity, EligibilityResult,
    FinanceResult, ContextResult, RuleCheck, ReadinessStep, Competitor,
)

logger = logging.getLogger(__name__)

class GraphState(TypedDict, total=False):
    profile: BusinessProfile
    scenario: FinanceInput | None
    plan: DiscoveryPlan
    planner: str
    opportunities: list[Opportunity]
    results: list[EligibilityResult]
    financial_scenarios: list[FinanceResult]
    readiness: list[ReadinessStep]
    competitors: list[Competitor]
    warnings: list[str]
    failures: list[str]
    trace: list[str]
    state: str
    run_id: str
    node_timings_ms: dict[str, float]

def update(previous, step, **kwargs):
    kwargs["trace"] = [*previous.get("trace", []), step]
    return kwargs

def failure(state, step, warning, **kwargs):
    return update(state, step, failures=[*state.get("failures", []), step],
                  warnings=[*state.get("warnings", []), warning], **kwargs)

def eligible_status(opportunity: Opportunity, checks: list[RuleCheck]):
    if opportunity.state == "closed":
        return "closed"
    by_id = {x.rule_id: x for x in checks}
    mandatory = [by_id[r.rule_id].status for r in opportunity.rules if r.mandatory]
    if "fail" in mandatory:
        return "potentially_ineligible"
    if not mandatory or any(x != "pass" for x in mandatory):
        return "insufficient_information"
    return "potentially_eligible"

def validated_result(opportunity: Opportunity, result: EligibilityResult) -> EligibilityResult:
    """LLM and adapters cannot override the deterministic aggregate."""
    if result.opportunity_id != opportunity.opportunity_id:
        raise ValueError("Mismatched candidate")
    rules = {r.rule_id: r for r in opportunity.rules}
    checks = {ch.rule_id: ch for ch in result.checks}
    if len(checks) != len(result.checks) or set(checks) != set(rules):
        raise ValueError("Missing or duplicate rule checks")
    for rule_id, ch in checks.items():
        if set(ch.evidence_ids) != set(rules[rule_id].evidence_ids):
            raise ValueError("Mismatched evidence reference")
        if rules[rule_id].operator == "review_required" and ch.status != "review_required":
            raise ValueError("Unsupported rule requires review")
    warnings=list(result.warnings)
    if opportunity.state == "unknown":
        warnings.append("Opportunity availability is unknown; verify with the issuer.")
    return result.model_copy(update={
        "status": eligible_status(opportunity, result.checks),
        "warnings": list(dict.fromkeys(warnings))
    })

def build_graph(settings: Settings, services: Services):
    def plan(state: GraphState):
        planner, model, warnings = plan_discovery(state["profile"], settings)
        return update(state, "plan_discovery", plan=planner, planner=model,
            warnings=[*state.get("warnings", []), *warnings])

    def discover(state: GraphState):
        try:
            raw = retry_read(
                lambda: services.discover(state["profile"], state["plan"]),
                attempts=settings.discovery_max_attempts,
            )
            candidates = TypeAdapter(list[Opportunity]).validate_python(raw)
            if len(candidates) > 50:
                raise ValueError("Too many opportunities; max 50")
            if len({x.opportunity_id for x in candidates}) != len(candidates):
                raise ValueError("Duplicate opportunity ID")
            if not candidates:
                return update(state, "discover", opportunities=[], warnings=[*state.get("warnings", []),
                    "Discovery finished but found no matching opportunities in the indexed sources. "
                    "This does not mean that none exist."])
            return update(state, "discover", opportunities=candidates)
        except Exception as exc:
            logger.warning("Discovery failed: %s", type(exc).__name__)
            explain = getattr(services, "explain_discovery_failure", lambda error: None)
            reason = explain(exc)
            message = f"Discovery unavailable: {reason}" if reason else "Discovery unavailable."
            return failure(state, "discover", f"{message} No opportunities invented.", opportunities=[])

    def evidence_gate(state: GraphState):
        warnings = list(state.get("warnings", []))
        failures = list(state.get("failures", []))
        good=[]
        for item in state.get("opportunities", []):
            if settings.data_mode == "live" and (
                item.is_demo or any((ev.source_url.host or "").endswith(".invalid") for ev in item.evidence)
            ):
                failures.append("evidence_gate")
                warnings.append("Synthetic or invalid fixture rejected in live mode.")
                continue
            if settings.data_mode == "demo" and not item.is_demo:
                item = item.model_copy(update={"is_demo":True})
            if item.deadline_at and item.deadline_at <= datetime.now(timezone.utc):
                item = item.model_copy(update={"state":"closed"})
            good.append(item)
        # Referential validation occurs in the Pydantic Opportunity schema.
        # Semantic correctness of excerpts remains Option 3/5's audited responsibility.
        return update(state, "validate_evidence", opportunities=good, warnings=warnings, failures=failures)

    def assess(state: GraphState):
        results=[]; failed=False
        for opp in state.get("opportunities", []):
            if opp.state == "closed":
                results.append(EligibilityResult(opportunity_id=opp.opportunity_id, status="closed",
                    warnings=["Opportunity is closed; no active recommendation."]))
                continue
            try:
                checked = EligibilityResult.model_validate(services.evaluate(state["profile"], opp))
                results.append(validated_result(opp, checked))
            except Exception:
                failed=True
                results.append(EligibilityResult(opportunity_id=opp.opportunity_id,
                    status="insufficient_information", warnings=["Rule evaluation unavailable; manual review required."]))
        if failed:
            return failure(state,"verify_eligibility","Some eligibility checks could not be completed.",results=results)
        return update(state,"verify_eligibility",results=results)

    def finance(state: GraphState):
        if state.get("scenario") is None:
            return update(state, "financial_scenario", financial_scenarios=[])
        try:
            result = FinanceResult.model_validate(services.calculate(state["scenario"]))
            if result.assumptions != state["scenario"]:
                raise ValueError("Financial assumptions changed")
            return update(state,"financial_scenario",financial_scenarios=[result])
        except Exception:
            return failure(state,"financial_scenario","Financial scenario unavailable; no values invented.",
                           financial_scenarios=[])

    def enrich(state: GraphState):
        try:
            value = ContextResult.model_validate(services.enrich(state["profile"]))
            return update(state,"business_context",readiness=value.readiness,competitors=value.competitors,
                          warnings=[*state.get("warnings",[]),*value.warnings])
        except Exception:
            return failure(state,"business_context","Optional business readiness/competitor service unavailable.",
                           readiness=[],competitors=[])

    def compose(state: GraphState):
        warnings = list(state.get("warnings",[]))
        if settings.data_mode == "demo":
            warnings.insert(0,"DEMO MODE: synthetic opportunities and rules; not real financing or tender advice.")
        final = "partial" if state.get("failures") else "completed"
        if "discover" in state.get("failures",[]) and not any(
            state.get(k) for k in ["results","financial_scenarios","readiness","competitors"]
        ):
            final="failed"
        return update(state,"compose_report", state=final, warnings=list(dict.fromkeys(warnings)))

    builder=StateGraph(GraphState)
    nodes=[("plan",plan),("discover",discover),("evidence_gate",evidence_gate),
           ("assess",assess),("finance",finance),("enrich",enrich),("compose",compose)]
    for name, fn in nodes:
        builder.add_node(name,observed_node(name,fn))
    builder.add_edge(START,nodes[0][0])
    for (a,_),(b,_) in zip(nodes,nodes[1:]):
        builder.add_edge(a,b)
    builder.add_edge(nodes[-1][0],END)
    return builder.compile()
