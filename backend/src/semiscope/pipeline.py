from __future__ import annotations

import time
import uuid
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import SessionLocal
from .domain import Claim, ResearchRun, RunLog
from .gates import evaluate_claim


def create_run(
    session: Session, *, entity_id: str | None, topic: str, as_of: str
) -> ResearchRun:
    run = ResearchRun(
        id=f"run-{uuid.uuid4().hex[:16]}",
        entity_id=entity_id,
        topic=topic,
        as_of=as_of,
        status="queued",
        current_step="等待本地证据检查",
        progress=0,
    )
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def _update(
    session: Session,
    run: ResearchRun,
    *,
    status: str,
    step: str,
    progress: int,
    log: str,
) -> None:
    run.status = status
    run.current_step = step
    run.progress = progress
    if status == "running" and run.started_at is None:
        run.started_at = datetime.utcnow()
    if status in {"completed", "failed", "paused"}:
        run.finished_at = datetime.utcnow()
    session.add(RunLog(run_id=run.id, message=log))
    session.commit()


def execute_run(run_id: str) -> None:
    session = SessionLocal()
    try:
        run = session.get(ResearchRun, run_id)
        if not run:
            return
        _update(
            session,
            run,
            status="running",
            step="冻结研究截止日",
            progress=10,
            log=f"研究截止日已固定为 {run.as_of}",
        )
        time.sleep(0.08)
        _update(
            session,
            run,
            status="running",
            step="检查同期证据与结果标签",
            progress=35,
            log="正在隔离截止日之后公开的资料",
        )
        claims_query = select(Claim).where(Claim.as_of <= run.as_of)
        if run.entity_id:
            claims_query = claims_query.where(Claim.entity_id == run.entity_id)
        claims = list(session.scalars(claims_query))
        time.sleep(0.08)
        _update(
            session,
            run,
            status="running",
            step="运行确定性发布门禁",
            progress=65,
            log=f"需要检查 {len(claims)} 条原子主张",
        )
        for claim in claims:
            import json

            result = evaluate_claim(
                session,
                claim_text=claim.text,
                entity_id=claim.entity_id,
                evidence_ids=json.loads(claim.evidence_ids_json or "[]"),
                as_of=run.as_of,
            )
            claim.status = (
                result.evidence_state if result.publishable else "blocked"
            )
        session.commit()
        time.sleep(0.08)
        _update(
            session,
            run,
            status="completed",
            step="研究快照已冻结",
            progress=100,
            log="确定性证据检查完成；AI未启用时不影响该结果",
        )
    except Exception as exc:  # pragma: no cover - defensive task boundary
        run = session.get(ResearchRun, run_id)
        if run:
            run.error = str(exc)
            _update(
                session,
                run,
                status="failed",
                step="任务失败",
                progress=run.progress,
                log=str(exc),
            )
    finally:
        session.close()
