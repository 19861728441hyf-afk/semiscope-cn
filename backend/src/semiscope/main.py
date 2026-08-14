from __future__ import annotations

import asyncio
import json
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_settings
from .costs import budget_state, record_cost
from .db import SessionLocal, get_session, init_db
from .domain import (
    DocumentVersion,
    Entity,
    Event,
    ResearchRun,
    Review,
    RunLog,
    ScheduledTask,
)
from .gates import evaluate_claim
from .ingest import ingest_manual_url
from .pipeline import create_run, execute_run
from .reports import generate_research_brief
from .repository import (
    entity_dict,
    event_dict,
    evidence_dict,
    radar_payload,
    review_dict,
)
from .scheduler import start_scheduler
from .schemas import (
    CostRecordCreate,
    ManualEvidenceCreate,
    ResearchRunCreate,
    ReviewDecision,
)
from .seed import seed_database
from .snapshots import export_as_of_snapshot


settings = get_settings()
scheduler = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global scheduler
    settings.ensure_directories()
    init_db()
    with SessionLocal() as session:
        seed_database(session)
    scheduler = start_scheduler(settings)
    yield
    if scheduler:
        scheduler.shutdown(wait=False)


app = FastAPI(
    title="SemiScope CN API",
    version="0.1.0",
    description="本地优先的半导体证据雷达与研究质控服务",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:3000",
        "http://localhost:3000",
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict:
    return {
        "name": "SemiScope CN",
        "status": "online",
        "docs": "/docs",
        "ai_enabled": settings.ai_enabled,
    }


@app.get("/api/health")
def health(session: Session = Depends(get_session)) -> dict:
    budget = budget_state(session, settings)
    return {
        "status": "healthy",
        "database": str(settings.db_path),
        "data_root": str(settings.data_root),
        "ai_enabled": settings.ai_enabled and budget.allowed,
        "budget": budget.__dict__,
        "scheduler_enabled": settings.scheduler_enabled,
    }


@app.get("/api/radar")
def radar(session: Session = Depends(get_session)) -> dict:
    return radar_payload(session, settings)


@app.get("/api/scheduled-tasks")
def scheduled_tasks(session: Session = Depends(get_session)) -> list[dict]:
    return [
        {
            "id": row.id,
            "name": row.name,
            "cron": row.cron,
            "status": row.status,
            "next_run_at": row.next_run_at.isoformat() if row.next_run_at else None,
            "last_finished_at": (
                row.last_finished_at.isoformat() if row.last_finished_at else None
            ),
            "last_error": row.last_error,
        }
        for row in session.scalars(select(ScheduledTask).order_by(ScheduledTask.id))
    ]


@app.get("/api/entities")
def list_entities(session: Session = Depends(get_session)) -> list[dict]:
    return [
        item
        for entity in session.scalars(select(Entity).order_by(Entity.id))
        if (item := entity_dict(session, entity.id))
    ]


@app.get("/api/entities/{entity_id}")
def get_entity(entity_id: str, session: Session = Depends(get_session)) -> dict:
    item = entity_dict(session, entity_id)
    if not item:
        raise HTTPException(status_code=404, detail="企业实体不存在")
    return item


@app.get("/api/entities/{entity_id}/timeline")
def entity_timeline(
    entity_id: str,
    as_of: str | None = None,
    include_labels: bool = False,
    session: Session = Depends(get_session),
) -> list[dict]:
    query = select(Event).where(Event.entity_id == entity_id)
    if as_of:
        query = query.where(Event.disclosed_at <= as_of)
    if not include_labels:
        query = query.where(Event.retrospective_label.is_(False))
    rows = session.scalars(query.order_by(Event.event_date))
    return [event_dict(item) for item in rows]


@app.get("/api/events")
def list_events(
    as_of: str | None = None,
    include_labels: bool = True,
    session: Session = Depends(get_session),
) -> list[dict]:
    query = select(Event)
    if as_of:
        query = query.where(Event.disclosed_at <= as_of)
    if not include_labels:
        query = query.where(Event.retrospective_label.is_(False))
    return [
        event_dict(item)
        for item in session.scalars(query.order_by(Event.disclosed_at.desc()))
    ]


@app.get("/api/evidence/{evidence_id}")
def get_evidence(
    evidence_id: str, session: Session = Depends(get_session)
) -> dict:
    item = evidence_dict(session, evidence_id)
    if not item:
        raise HTTPException(status_code=404, detail="证据不存在")
    return item


@app.get("/api/reviews")
def list_reviews(
    decision: str | None = Query(default=None),
    session: Session = Depends(get_session),
) -> list[dict]:
    query = select(Review)
    if decision:
        query = query.where(Review.decision == decision)
    rows = session.scalars(query.order_by(Review.created_at.desc()))
    return [review_dict(item) for item in rows]


@app.post("/api/reviews/{review_id}/decision")
def decide_review(
    review_id: str,
    payload: ReviewDecision,
    session: Session = Depends(get_session),
) -> dict:
    review = session.get(Review, review_id)
    if not review:
        raise HTTPException(status_code=404, detail="复核事项不存在")
    review.decision = payload.decision
    review.decision_note = payload.note
    review.reviewed_at = datetime.utcnow()
    session.commit()
    return review_dict(review)


@app.post("/api/manual-evidence")
def add_manual_evidence(
    payload: ManualEvidenceCreate,
    session: Session = Depends(get_session),
) -> dict:
    if not session.get(Entity, payload.entity_id):
        raise HTTPException(status_code=404, detail="企业实体不存在")
    try:
        return ingest_manual_url(session, settings, payload)
    except Exception as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/claims/check")
def check_claim(
    claim_text: str,
    entity_id: str,
    evidence_ids: list[str],
    as_of: str,
    session: Session = Depends(get_session),
) -> dict:
    result = evaluate_claim(
        session,
        claim_text=claim_text,
        entity_id=entity_id,
        evidence_ids=evidence_ids,
        as_of=as_of,
    )
    return {
        "publishable": result.publishable,
        "evidence_state": result.evidence_state,
        "issues": [issue.__dict__ for issue in result.issues],
    }


@app.post("/api/research-runs")
def start_research_run(
    payload: ResearchRunCreate,
    background_tasks: BackgroundTasks,
    session: Session = Depends(get_session),
) -> dict:
    if payload.entity_id and not session.get(Entity, payload.entity_id):
        raise HTTPException(status_code=404, detail="企业实体不存在")
    run = create_run(
        session,
        entity_id=payload.entity_id,
        topic=payload.topic,
        as_of=payload.as_of,
    )
    background_tasks.add_task(execute_run, run.id)
    return {
        "id": run.id,
        "status": run.status,
        "progress": run.progress,
        "current_step": run.current_step,
    }


@app.get("/api/research-runs/{run_id}")
def get_research_run(
    run_id: str, session: Session = Depends(get_session)
) -> dict:
    run = session.get(ResearchRun, run_id)
    if not run:
        raise HTTPException(status_code=404, detail="研究任务不存在")
    return {
        "id": run.id,
        "entity_id": run.entity_id,
        "topic": run.topic,
        "as_of": run.as_of,
        "status": run.status,
        "current_step": run.current_step,
        "progress": run.progress,
        "error": run.error,
    }


@app.get("/api/runs/{run_id}/stream")
async def run_stream(run_id: str) -> StreamingResponse:
    async def generate():
        last_progress = -1
        while True:
            with SessionLocal() as session:
                run = session.get(ResearchRun, run_id)
                if not run:
                    yield "event: error\ndata: {\"detail\":\"任务不存在\"}\n\n"
                    return
                if run.progress != last_progress:
                    payload = {
                        "id": run.id,
                        "status": run.status,
                        "progress": run.progress,
                        "current_step": run.current_step,
                        "error": run.error,
                    }
                    yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                    last_progress = run.progress
                if run.status in {"completed", "failed", "paused"}:
                    return
            await asyncio.sleep(0.4)

    return StreamingResponse(generate(), media_type="text/event-stream")


@app.get("/api/runs/{run_id}/logs")
def run_logs(run_id: str, session: Session = Depends(get_session)) -> list[dict]:
    rows = session.scalars(
        select(RunLog)
        .where(RunLog.run_id == run_id)
        .order_by(RunLog.created_at)
    )
    return [
        {
            "level": row.level,
            "message": row.message,
            "created_at": row.created_at.isoformat(),
        }
        for row in rows
    ]


@app.post("/api/cost-usage")
def add_cost_usage(
    payload: CostRecordCreate,
    session: Session = Depends(get_session),
) -> dict:
    state = budget_state(session, settings)
    if not state.allowed:
        raise HTTPException(status_code=402, detail=state.reason)
    row = record_cost(
        session,
        run_id=payload.run_id,
        provider=payload.provider,
        model=payload.model,
        input_tokens=payload.input_tokens,
        output_tokens=payload.output_tokens,
        cached=payload.cached,
    )
    return {
        "id": row.id,
        "estimated_cny": row.estimated_cny,
        "budget": budget_state(session, settings).__dict__,
    }


@app.post("/api/snapshots/{as_of}")
def create_snapshot(
    as_of: str, session: Session = Depends(get_session)
) -> dict:
    destination = settings.snapshots_root / f"events-{as_of}.parquet"
    export_as_of_snapshot(session, as_of=as_of, destination=destination)
    return {"as_of": as_of, "path": str(destination)}


@app.get("/api/reports/research-brief", response_class=HTMLResponse)
def research_brief(session: Session = Depends(get_session)) -> HTMLResponse:
    html = generate_research_brief(session)
    report_id = f"research-brief-{datetime.now().strftime('%Y%m%d')}"
    path = settings.reports_root / f"{report_id}.html"
    path.write_text(html, encoding="utf-8")
    return HTMLResponse(html)


@app.exception_handler(Exception)
async def unhandled_error(_request, exc: Exception):
    error_id = uuid.uuid4().hex[:8]
    return JSONResponse(
        status_code=500,
        content={
            "detail": "本地服务发生未处理错误",
            "error_id": error_id,
            "type": type(exc).__name__,
        },
    )
