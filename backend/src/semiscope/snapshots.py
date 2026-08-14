from __future__ import annotations

import json
from pathlib import Path

import duckdb
from sqlalchemy import select
from sqlalchemy.orm import Session

from .domain import Event
from .repository import event_dict


def export_as_of_snapshot(
    session: Session, *, as_of: str, destination: Path
) -> Path:
    rows = [
        event_dict(event)
        for event in session.scalars(
            select(Event).where(
                Event.disclosed_at <= as_of,
                Event.retrospective_label.is_(False),
            )
        )
    ]
    destination.parent.mkdir(parents=True, exist_ok=True)
    json_path = destination.with_suffix(".json")
    json_path.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    connection = duckdb.connect()
    try:
        connection.execute(
            "CREATE TEMP TABLE snapshot AS SELECT * FROM read_json_auto(?)",
            [str(json_path)],
        )
        escaped_destination = str(destination).replace("'", "''")
        connection.execute(
            f"COPY snapshot TO '{escaped_destination}' (FORMAT PARQUET)"
        )
    finally:
        connection.close()
        json_path.unlink(missing_ok=True)
    return destination
