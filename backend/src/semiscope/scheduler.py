from __future__ import annotations

from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger

from .config import Settings
from .db import SessionLocal
from .domain import ScheduledTask
from .snapshots import export_as_of_snapshot


TASKS = (
    {
        "id": "daily-evidence-snapshot",
        "name": "每日增量证据快照",
        "cron": "每日 06:30 Asia/Shanghai",
    },
    {
        "id": "weekly-frozen-snapshot",
        "name": "每周冻结研究快照",
        "cron": "每周日 20:00 Asia/Shanghai",
    },
)


def _snapshot_job(settings: Settings, task_id: str) -> None:
    session = SessionLocal()
    try:
        task = session.get(ScheduledTask, task_id)
        if task:
            task.status = "running"
            task.last_started_at = datetime.now()
            task.last_error = ""
            session.commit()
        as_of = datetime.now().date().isoformat()
        destination = settings.snapshots_root / f"events-{as_of}.parquet"
        export_as_of_snapshot(session, as_of=as_of, destination=destination)
        if task:
            task.status = "completed"
            task.last_finished_at = datetime.now()
            task.updated_at = datetime.now()
            session.commit()
    except Exception as exc:
        session.rollback()
        task = session.get(ScheduledTask, task_id)
        if task:
            task.status = "failed"
            task.last_error = f"{type(exc).__name__}: {exc}"[:1000]
            task.last_finished_at = datetime.now()
            task.updated_at = datetime.now()
            session.commit()
        raise
    finally:
        session.close()


def _persist_definitions(scheduler: BackgroundScheduler) -> None:
    with SessionLocal() as session:
        for definition in TASKS:
            row = session.get(ScheduledTask, definition["id"])
            if not row:
                row = ScheduledTask(**definition)
                session.add(row)
            else:
                row.name = definition["name"]
                row.cron = definition["cron"]
                row.enabled = True
            job = scheduler.get_job(definition["id"])
            row.next_run_at = job.next_run_time if job else None
            row.updated_at = datetime.now()
        session.commit()


def start_scheduler(settings: Settings) -> BackgroundScheduler | None:
    if not settings.scheduler_enabled:
        return None
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(
        _snapshot_job,
        CronTrigger(hour=6, minute=30),
        args=[settings, "daily-evidence-snapshot"],
        id="daily-evidence-snapshot",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=3600,
    )
    scheduler.add_job(
        _snapshot_job,
        CronTrigger(day_of_week="sun", hour=20, minute=0),
        args=[settings, "weekly-frozen-snapshot"],
        id="weekly-frozen-snapshot",
        replace_existing=True,
        coalesce=True,
        misfire_grace_time=7200,
    )
    scheduler.start()
    _persist_definitions(scheduler)
    return scheduler
