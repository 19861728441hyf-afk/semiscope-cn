from __future__ import annotations

from datetime import date
from pathlib import Path

import duckdb

from semiscope.config import Settings
from semiscope.costs import budget_state, record_cost
from semiscope.domain import ScheduledTask
from semiscope.snapshots import export_as_of_snapshot


def test_snapshot_excludes_future_and_retrospective_events(session, tmp_path: Path):
    path = export_as_of_snapshot(
        session,
        as_of="2018-12-31",
        destination=tmp_path / "events-2018-12-31.parquet",
    )
    rows = duckdb.connect().execute(
        "SELECT id, disclosed_at, retrospective_label FROM read_parquet(?)",
        [str(path)],
    ).fetchall()
    assert rows
    assert all(
        disclosed_at <= date(2018, 12, 31) for _, disclosed_at, _ in rows
    )
    assert all(retrospective_label is False for _, _, retrospective_label in rows)
    ids = {row[0] for row in rows}
    assert "ev-cxmt-2019-production" not in ids
    assert "ev-cxmt-2018-sample-label" not in ids


def test_budget_stops_at_95_percent(session, tmp_path: Path):
    settings = Settings(
        data_root=tmp_path,
        db_path=tmp_path / "db.sqlite",
        pilot_budget_cny=30,
        monthly_budget_cny=10,
    )
    record_cost(
        session,
        run_id=None,
        provider="test",
        model="unknown-expensive-model",
        input_tokens=0,
        output_tokens=950_000,
        cached=False,
    )
    state = budget_state(session, settings)
    assert state.monthly_used == 9.5
    assert state.allowed is False
    assert "95%" in state.reason


def test_scheduled_task_status_is_persistent(session):
    session.add(
        ScheduledTask(
            id="daily-evidence-snapshot",
            name="每日增量证据快照",
            cron="每日 06:30 Asia/Shanghai",
            status="completed",
        )
    )
    session.commit()
    session.expunge_all()
    restored = session.get(ScheduledTask, "daily-evidence-snapshot")
    assert restored is not None
    assert restored.status == "completed"
