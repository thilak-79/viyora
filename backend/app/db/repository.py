import hashlib, json
from datetime import timezone
from time import perf_counter
from app.observability import event
from sqlalchemy import select, update
from app.db.models import ProfileRow, RunRow, utcnow
from app.schemas.models import AssessmentResponse, BusinessProfile, FinanceInput
from app.schemas.advanced_finance import AdvancedFinanceResponse

def hash_value(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()

def req_hash(data: dict) -> str:
    return hash_value(json.dumps(data, sort_keys=True, separators=(",",":")))

def find_profile(db, profile_id, owner):
    return db.scalar(select(ProfileRow).where(ProfileRow.profile_id == str(profile_id), ProfileRow.owner_hash==owner))

def find_run(db, run_id, owner):
    return db.scalar(select(RunRow).where(RunRow.run_id == str(run_id), RunRow.owner_hash==owner))

def find_idempotent(db, owner, key):
    return db.scalar(select(RunRow).where(RunRow.owner_hash==owner, RunRow.idempotency_key==key))

def profile_model(row):
    return BusinessProfile.model_validate({"profile_id":row.profile_id,**row.facts})

def aware(v):
    return v if v.tzinfo else v.replace(tzinfo=timezone.utc)

def response_model(row):
    return AssessmentResponse.model_validate({
        **{key: value for key, value in row.result.items() if key != "advanced_finance"},
        "run_id":row.run_id,"profile_id":row.profile_id,"state":row.state,
        "data_mode":row.data_mode,"created_at":aware(row.created_at),
        "updated_at":aware(row.updated_at)
    })

def saved_advanced_finance(row) -> AdvancedFinanceResponse | None:
    """Validate the stored calculation against the original loan inputs."""
    raw = row.result.get("advanced_finance")
    if raw is None:
        return None
    saved = AdvancedFinanceResponse.model_validate(raw)
    scenario = FinanceInput.model_validate(row.scenario)
    if saved.assumptions.scenario != scenario or saved.loan.assumptions != scenario:
        raise ValueError("Saved financial assumptions do not match the assessment")
    return saved


def process_run(run_id, factory, graph):
    """Runs after 202 response. New DB sessions; never reuse request transaction."""
    import logging
    from app.schemas.models import FinanceInput
    logger = logging.getLogger(__name__)
    with factory() as db:
        # Claim once using a conditional UPDATE, not a read-then-write race.
        claim = db.execute(
            update(RunRow)
            .where(RunRow.run_id == str(run_id), RunRow.state == "queued")
            .values(state="running", updated_at=utcnow())
            .execution_options(synchronize_session=False)
        )
        if claim.rowcount != 1:
            db.rollback()
            return
        row = db.get(RunRow, str(run_id))
        profile_snapshot = row.profile_snapshot
        scenario = row.scenario
        advanced_finance = row.result.get("advanced_finance")
        db.commit()
    started = perf_counter()
    event("assessment_started", run_id=str(run_id))
    try:
        init={"run_id":str(run_id), "profile":BusinessProfile.model_validate(profile_snapshot),
              "scenario":FinanceInput.model_validate(scenario) if scenario else None,
              "trace":[],"warnings":[],"failures":[]}
        final=graph.invoke(init)
        state=final["state"]
        result={}
        for key in ["results","opportunities","financial_scenarios","readiness","competitors"]:
            result[key]=[x.model_dump(mode="json") for x in final.get(key,[])]
        result.update({k:final.get(k) for k in ["warnings","trace","planner"]})
        result["node_timings_ms"] = final.get("node_timings_ms", {})
    except Exception:
        logger.error("Graph run failed: %s",run_id)
        state="failed"
        result={"warnings":["Assessment could not be completed. Start a new run."],"trace":[]}
    if advanced_finance is not None:
        result["advanced_finance"] = advanced_finance
    result["workflow_duration_ms"] = round((perf_counter() - started) * 1000, 2)
    with factory() as db:
        row=db.get(RunRow,str(run_id))
        if row is not None:
            row.state=state
            row.result=result
            row.updated_at=utcnow()
            db.commit()
            event("assessment_finished", run_id=str(run_id), outcome=state,
                  planner=result.get("planner"), duration_ms=result["workflow_duration_ms"])
