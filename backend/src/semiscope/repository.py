from __future__ import annotations

import json
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .costs import budget_state
from .domain import (
    DocumentVersion,
    Entity,
    Event,
    Evidence,
    Review,
    ScheduledTask,
    Source,
)


def _loads(value: str) -> list:
    return json.loads(value or "[]")


def event_dict(row: Event) -> dict:
    return {
        "id": row.id,
        "entity_id": row.entity_id,
        "title": row.title,
        "detail": row.detail,
        "track": row.track,
        "stage": row.stage,
        "event_date": row.event_date,
        "disclosed_at": row.disclosed_at,
        "evidence_state": row.evidence_state,
        "evidence_grade": row.evidence_grade,
        "evidence_id": row.evidence_id,
        "retrospective_label": row.retrospective_label,
    }


def review_dict(row: Review) -> dict:
    return {
        "id": row.id,
        "entity_id": row.entity_id,
        "entity_name": row.entity_name,
        "claim": row.claim_text,
        "issue_type": row.issue_type,
        "explanation": row.explanation,
        "severity": row.severity,
        "decision": row.decision,
        "decision_note": row.decision_note,
        "evidence_ids": _loads(row.evidence_ids_json),
        "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
    }


def evidence_dict(session: Session, evidence_id: str) -> dict | None:
    row = session.execute(
        select(Evidence, DocumentVersion, Source)
        .join(DocumentVersion, Evidence.document_id == DocumentVersion.id)
        .join(Source, DocumentVersion.source_id == Source.id)
        .where(Evidence.id == evidence_id)
    ).first()
    if not row:
        return None
    evidence, document, source = row
    return {
        "id": evidence.id,
        "entity_id": evidence.entity_id,
        "title": document.title,
        "source_name": source.name,
        "source_url": document.source_url,
        "source_grade": evidence.source_grade,
        "event_date": document.event_date,
        "disclosed_at": document.disclosed_at,
        "collected_at": document.collected_at,
        "valid_from": document.valid_from,
        "location": evidence.location,
        "quote": evidence.quote,
        "independence_group": evidence.independence_group,
        "label_only": document.label_only,
        "local_path": document.local_path,
        "sha256": document.sha256,
    }


def entity_dict(session: Session, entity_id: str) -> dict | None:
    entity = session.get(Entity, entity_id)
    if not entity:
        return None
    evidence_count = int(
        session.scalar(
            select(func.count(Evidence.id)).where(Evidence.entity_id == entity.id)
        )
        or 0
    )
    contradiction_count = int(
        session.scalar(
            select(func.count(Event.id)).where(
                Event.entity_id == entity.id,
                Event.evidence_state == "contradicted",
            )
        )
        or 0
    )
    latest = session.scalar(
        select(Event)
        .where(Event.entity_id == entity.id, Event.retrospective_label.is_(False))
        .order_by(Event.disclosed_at.desc())
        .limit(1)
    )
    return {
        "id": f"opp-{entity.id}",
        "entity_id": entity.id,
        "name": entity.name,
        "subtitle": entity.subtitle,
        "queue": entity.queue,
        "role": entity.role,
        "description": entity.description,
        "aliases": _loads(entity.aliases_json),
        "dimensions": _loads(entity.dimensions_json),
        "next_action": entity.next_action,
        "latest_change": latest.detail if latest else "等待首条同期证据",
        "disclosed_at": latest.disclosed_at if latest else "",
        "evidence_grade": latest.evidence_grade if latest else "D",
        "evidence_count": evidence_count,
        "contradiction_count": contradiction_count,
    }


def radar_payload(session: Session, settings: Settings) -> dict:
    entities = list(session.scalars(select(Entity).order_by(Entity.id)))
    opportunities = [
        item for entity in entities if (item := entity_dict(session, entity.id))
    ]
    recent = list(
        session.scalars(
            select(Event)
            .where(Event.retrospective_label.is_(False))
            .order_by(Event.disclosed_at.desc())
            .limit(6)
        )
    )
    pending_reviews = int(
        session.scalar(
            select(func.count(Review.id)).where(Review.decision == "pending")
        )
        or 0
    )
    source_rows = list(session.scalars(select(Source).order_by(Source.grade)))
    source_health = []
    for source in source_rows:
        document_count = int(
            session.scalar(
                select(func.count(DocumentVersion.id)).where(
                    DocumentVersion.source_id == source.id
                )
            )
            or 0
        )
        source_health.append(
            {
                "name": source.name,
                "status": source.status,
                "last_success": (
                    source.last_success_at.strftime("%Y-%m-%d %H:%M")
                    if source.last_success_at
                    else "尚未成功"
                ),
                "documents": document_count,
            }
        )

    curve_cutoffs = [
        ("2017", "2017-12-31"),
        ("2018", "2018-12-31"),
        ("2019.09", "2019-09-30"),
        ("2019.12", "2019-12-31"),
        ("2024", "2024-12-31"),
        ("2025", "2025-12-31"),
    ]
    evidence_curve = []
    for label, cutoff in curve_cutoffs:
        point = {"date": label}
        for entity_id in ("cxmt", "jhicc", "debon"):
            point[entity_id] = int(
                session.scalar(
                    select(func.count(Event.id)).where(
                        Event.entity_id == entity_id,
                        Event.disclosed_at <= cutoff,
                        Event.retrospective_label.is_(False),
                    )
                )
                or 0
            )
        evidence_curve.append(point)

    budget = budget_state(session, settings)
    scheduled_tasks = [
        {
            "id": task.id,
            "name": task.name,
            "cron": task.cron,
            "status": task.status,
            "next_run_at": (
                task.next_run_at.isoformat() if task.next_run_at else None
            ),
            "last_finished_at": (
                task.last_finished_at.isoformat()
                if task.last_finished_at
                else None
            ),
            "last_error": task.last_error,
        }
        for task in session.scalars(select(ScheduledTask).order_by(ScheduledTask.id))
    ]
    return {
        "generated_at": datetime.now().astimezone().isoformat(),
        "metrics": {
            "entities": len(entities),
            "evidence": int(session.scalar(select(func.count(Evidence.id))) or 0),
            "events": int(session.scalar(select(func.count(Event.id))) or 0),
            "pending_reviews": pending_reviews,
        },
        "opportunities": opportunities,
        "recent_changes": [event_dict(item) for item in recent[:3]],
        "evidence_curve": evidence_curve,
        "cost": {
            "pilot_used": budget.pilot_used,
            "pilot_limit": budget.pilot_limit,
            "monthly_used": budget.monthly_used,
            "monthly_limit": budget.monthly_limit,
            "ai_enabled": settings.ai_enabled and budget.allowed,
            "reason": budget.reason,
        },
        "source_health": source_health,
        "scheduled_tasks": scheduled_tasks,
    }
