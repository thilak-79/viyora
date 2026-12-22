from typing import Annotated
from uuid import UUID, uuid4
from html import escape
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse
from sqlalchemy import text, select, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from pydantic import ValidationError
from app.api.deps import owner_hash, db_session, missing
from app.db import repository as repo
from app.db.models import ProfileRow, RunRow, utcnow
from app.schemas.models import (
    ProfileInput, BusinessProfile, ProfilePatch, AssessmentRequest,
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
def create_run(body:AssessmentRequest,request:Request,background_tasks:BackgroundTasks,owner:Owner,db:DB,
               idempotency_key:Annotated[str|None,Header(alias="Idempotency-Key",max_length=128)]=None):
    profile=repo.find_profile(db,body.profile_id,owner)
    if not profile: missing()
    digest=repo.req_hash(body.model_dump(mode="json"))
    if idempotency_key:
        existing=repo.find_idempotent(db,owner,idempotency_key)
        if existing:
            if existing.request_hash != digest:
                raise HTTPException(409,detail="Idempotency key reused for a different request")
            return Accepted(run_id=existing.run_id,state=existing.state)
    row=RunRow(run_id=str(uuid4()),owner_hash=owner,profile_id=str(body.profile_id),
               profile_snapshot=repo.profile_model(profile).model_dump(mode="json"),
               scenario=body.scenario.model_dump(mode="json") if body.scenario else None,
               state="queued",data_mode=request.app.state.settings.data_mode,
               result={},idempotency_key=idempotency_key,request_hash=digest)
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

@router.get("/opportunities/{opportunity_id}",response_model=Opportunity)
def opportunity_detail(opportunity_id:str,owner:Owner,db:DB,run_id:UUID):
    # run_id required: same opportunity may change between snapshots.
    row=repo.find_run(db,run_id,owner)
    if not row: missing()
    for candidate in row.result.get("opportunities",[]):
        if candidate["opportunity_id"] == opportunity_id:
            return Opportunity.model_validate(candidate)
    missing()

@router.get("/assessments/{run_id}/report",response_class=HTMLResponse)
def report(run_id:UUID,owner:Owner,db:DB):
    row=repo.find_run(db,run_id,owner)
    if not row: missing()
    if row.state in ("queued","running"):
        raise HTTPException(409,detail="Assessment is not ready")
    result=repo.response_model(row)
    esc=lambda v:escape(str(v),quote=True)
    title=f"Viyora assessment {result.run_id}"
    blocks=[f"<h1>{esc(title)}</h1>",
            f"<p>State: {esc(result.state)} | Mode: {esc(result.data_mode)}</p>",
            f"<p>{esc(result.disclaimer)}</p>"]
    for warning in result.warnings: blocks.append(f"<p><strong>Warning:</strong> {esc(warning)}</p>")
    lookup={item.opportunity_id:item for item in result.opportunities}
    for r in result.results:
        opp=lookup.get(r.opportunity_id)
        blocks.append(f"<h2>{esc(opp.title if opp else r.opportunity_id)}</h2><p>{esc(r.status)}</p>")
        for ch in r.checks:
            blocks.append(f"<p>{esc(ch.rule_id)}: {esc(ch.status)} — {esc(ch.reason)}</p>")
        for ev in opp.evidence if opp else []:
            blocks.append(f'<p>Evidence {esc(ev.evidence_id)}: <a href="{esc(ev.source_url)}" rel="noreferrer">{esc(ev.source_url)}</a> | Page {esc(ev.page)} | {esc(ev.quote)}</p>')
        for warning in r.warnings: blocks.append(f"<p>{esc(warning)}</p>")
        if r.missing_documents: blocks.append(f"<p>Missing: {esc(', '.join(r.missing_documents))}</p>")
    for f in result.financial_scenarios:
        blocks.append(f"<h2>Illustrative financial scenario</h2><p>Principal: LKR {esc(f.assumptions.principal_lkr)}; annual rate: {esc(f.assumptions.annual_interest_rate_pct)}%; months: {esc(f.assumptions.months)}</p><p>Estimated monthly payment: LKR {esc(f.monthly_payment_lkr)}; estimated interest: LKR {esc(f.total_interest_lkr)}</p><p>{esc(f.disclaimer)}</p>")
    if result.readiness:
        blocks.append("<h2>Readiness</h2>")
        for step in result.readiness: blocks.append(f"<p>{esc(step.action)} — {esc(step.state)}</p>")
    if result.competitors:
        blocks.append("<h2>Observed competitor records</h2>")
        for item in result.competitors: blocks.append(f"<p>{esc(item.name)} ({esc(item.category)})</p>")
    return HTMLResponse("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>"+esc(title)+"</title></head><body>"+"".join(blocks)+"</body></html>",
        headers={"Content-Security-Policy":"default-src 'none'; style-src 'none'; base-uri 'none'; frame-ancestors 'none'","Cache-Control":"no-store"})
