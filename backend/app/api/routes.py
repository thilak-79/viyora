from typing import Annotated
from uuid import UUID, uuid4
from app.reporting import render_report
from app.pdf_reporting import render_pdf
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, Response
from sqlalchemy import text, select, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import ValidationError
from app.api.deps import owner_hash, db_session, missing
from app.db import repository as repo
from app.api.advanced_finance import calculate_advanced_finance
from app.schemas.advanced_finance import AssessmentWithFinanceRequest
from app.eligibility.ranking import rank as rank_opportunities
from app.schemas.ranking import (
    OpportunityPreference, OpportunityRankingResponse,
    RankedOpportunityItem, ExcludedOpportunity,
)
from app.db.models import ProfileRow, RunRow, utcnow
from app.schemas.models import (
    ProfileInput, BusinessProfile, ProfilePatch,
    AssessmentResponse, Accepted, Opportunity,
)

router=APIRouter(prefix="/api/v1")
Owner=Annotated[str,Depends(owner_hash)]
DB=Annotated[Session,Depends(db_session)]

@router.get("/live")
def liveness():
    """Process liveness only, independent of external services."""
    return {"status": "ok"}

@router.get("/health")
def health(request:Request):
    try:
        engine=request.app.state.engine
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            if not {"profiles","assessment_runs"} <= set(inspect(conn).get_table_names()):
                raise RuntimeError("Missing database tables")
        return {"status":"ok","database":"ready","data_mode":request.app.state.settings.data_mode,
                "llm_planner_configured":request.app.state.settings.llm_enabled}
    except Exception:
        return JSONResponse(status_code=503, content={"status":"unavailable","database":"not_ready"})

@router.post("/profiles",response_model=BusinessProfile,status_code=201)
def create_profile(body:ProfileInput,owner:Owner,db:DB):
    row=ProfileRow(profile_id=str(uuid4()),owner_hash=owner,facts=body.model_dump(mode="json"))
    db.add(row); db.commit()
    return repo.profile_model(row)

@router.get("/profiles/{profile_id}",response_model=BusinessProfile)
def read_profile(profile_id:UUID,owner:Owner,db:DB):
    row=repo.find_profile(db,profile_id,owner)
    if not row: missing()
    return repo.profile_model(row)

@router.patch("/profiles/{profile_id}",response_model=BusinessProfile)
def patch_profile(profile_id:UUID,body:ProfilePatch,owner:Owner,db:DB):
    row=repo.find_profile(db,profile_id,owner)
    if not row: missing()
    try:
        combined=ProfileInput.model_validate({**row.facts,**body.model_dump(mode="json",exclude_unset=True)})
    except ValidationError:
        raise HTTPException(422,detail="Updated profile is invalid; required fields cannot be null")
    row.facts=combined.model_dump(mode="json")
    row.updated_at=utcnow()
    db.commit()
    return repo.profile_model(row)

@router.post("/assessments",response_model=Accepted,status_code=202)
def create_run(body:AssessmentWithFinanceRequest,request:Request,background_tasks:BackgroundTasks,owner:Owner,db:DB,
               idempotency_key:Annotated[str|None,Header(alias="Idempotency-Key",max_length=128)]=None):
    profile=repo.find_profile(db,body.profile_id,owner)
    if not profile: missing()
    # Keep old idempotency digests unchanged for requests without advanced inputs.
    payload = body.model_dump(mode="json")
    if body.advanced_finance is None:
        payload.pop("advanced_finance")
    digest=repo.req_hash(payload)
    if idempotency_key:
        existing=repo.find_idempotent(db,owner,idempotency_key)
        if existing:
            if existing.request_hash != digest:
                raise HTTPException(409,detail="Idempotency key reused for a different request")
            return Accepted(run_id=existing.run_id,state=existing.state)
    saved_result = {}
    if body.advanced_finance is not None:
        saved_result["advanced_finance"] = calculate_advanced_finance(
            body.advanced_finance
        ).model_dump(mode="json")
    row=RunRow(run_id=str(uuid4()),owner_hash=owner,profile_id=str(body.profile_id),
               profile_snapshot=repo.profile_model(profile).model_dump(mode="json"),
               scenario=body.scenario.model_dump(mode="json") if body.scenario else None,
               state="queued",data_mode=request.app.state.settings.data_mode,
               result=saved_result,idempotency_key=idempotency_key,request_hash=digest)
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing=repo.find_idempotent(db,owner,idempotency_key) if idempotency_key else None
        if not existing: raise HTTPException(409,detail="Could not create assessment")
        if existing.request_hash!=digest: raise HTTPException(409,detail="Idempotency key conflict")
        return Accepted(run_id=existing.run_id,state=existing.state)
    background_tasks.add_task(repo.process_run,row.run_id,request.app.state.session_factory,request.app.state.graph)
    return Accepted(run_id=row.run_id,state="queued")

@router.get("/assessments/{run_id}",response_model=AssessmentResponse)
def get_run(run_id:UUID,owner:Owner,db:DB):
    row=repo.find_run(db,run_id,owner)
    if not row: missing()
    return repo.response_model(row)

@router.get("/assessments/{run_id}/ranking", response_model=OpportunityRankingResponse)
def get_opportunity_ranking(
    run_id: UUID,
    owner: Owner,
    db: DB,
    response: Response,
    preferred_type: OpportunityPreference | None = None,
):
    """Rank only the caller's saved, internally consistent assessment snapshot."""
    row = repo.find_run(db, run_id, owner)
    if not row:
        missing()
    if row.state not in ("completed", "partial"):
        raise HTTPException(409, detail="Ranking requires a completed or partial assessment")

    as_of = utcnow()
    try:
        result = repo.response_model(row)
        ranked = rank_opportunities(
            result.results,
            result.opportunities,
            preferred_type=preferred_type,
            as_of=as_of,
        )
        items = [
            RankedOpportunityItem.model_validate(item, from_attributes=True)
            for item in ranked
        ]
        results_by_id = {item.opportunity_id: item for item in result.results}
        excluded = []
        for opportunity in result.opportunities:
            checked = results_by_id[opportunity.opportunity_id]
            if opportunity.state == "closed" or checked.status == "closed":
                reason = "closed"
            elif opportunity.deadline_at is not None and opportunity.deadline_at <= as_of:
                reason = "expired"
            else:
                continue
            excluded.append(ExcludedOpportunity(
                opportunity_id=opportunity.opportunity_id,
                reason=reason,
            ))
    except ValueError:
        # Do not soften missing rule checks into a misleading ranking.
        raise HTTPException(
            409,
            detail="Ranking unavailable: saved results are incomplete or inconsistent. "
                   "Review the assessment or start a new run.",
        ) from None

    warnings = []
    if result.data_mode == "demo":
        warnings.append("DEMO MODE: synthetic opportunities and preliminary eligibility only.")
    if result.state == "partial":
        warnings.append("Partial assessment: ranking covers only the consistent saved opportunities.")
    if any(item.availability == "unknown" for item in items):
        warnings.append("Some opportunity availability is unknown; verify with the issuer.")
    if not items:
        warnings.append("No rankable entries in this assessment; this does not establish that no real opportunities exist.")

    response.headers["Cache-Control"] = "no-store"
    return OpportunityRankingResponse(
        run_id=result.run_id,
        state=result.state,
        data_mode=result.data_mode,
        assessment_updated_at=result.updated_at,
        as_of=as_of,
        preferred_type=preferred_type,
        ranked_opportunities=items,
        excluded_opportunities=excluded,
        warnings=warnings,
    )


@router.get("/opportunities/{opportunity_id}",response_model=Opportunity)
def opportunity_detail(opportunity_id:str,owner:Owner,db:DB,run_id:UUID):
    # run_id required: same opportunity may change between snapshots.
    row=repo.find_run(db,run_id,owner)
    if not row: missing()
    for candidate in row.result.get("opportunities",[]):
        if candidate["opportunity_id"] == opportunity_id:
            return Opportunity.model_validate(candidate)
    missing()

def _report_finance(row):
    try:
        return repo.saved_advanced_finance(row)
    except ValueError:
        raise HTTPException(
            409, detail="Saved advanced financial analysis is inconsistent. Create a new assessment."
        ) from None


@router.get("/assessments/{run_id}/report", response_class=HTMLResponse)
def report(run_id: UUID, owner: Owner, db: DB):
    row = repo.find_run(db, run_id, owner)
    if not row:
        missing()
    if row.state in ("queued", "running"):
        raise HTTPException(409, detail="Assessment is not ready")
    result = repo.response_model(row)
    snapshot = BusinessProfile.model_validate(row.profile_snapshot)
    return HTMLResponse(
        render_report(snapshot, result, _report_finance(row)),
        headers={
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            "Cache-Control": "no-store",
        },
    )

@router.get(
    "/assessments/{run_id}/report/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}, "description": "PDF report attachment"}},
)
def report_pdf(run_id: UUID, owner: Owner, db: DB):
    row = repo.find_run(db, run_id, owner)
    if not row:
        missing()
    if row.state in ("queued", "running"):
        raise HTTPException(409, detail="Assessment is not ready")
    snapshot = BusinessProfile.model_validate(row.profile_snapshot)
    result = repo.response_model(row)
    return Response(
        content=render_pdf(snapshot, result, _report_finance(row)),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="viyora-report-{run_id}.pdf"',
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
