from __future__ import annotations

from sqlalchemy import func, select

from semiscope.domain import DocumentVersion, Event, Evidence
from semiscope.seed import seed_database


def test_seed_is_idempotent_and_adds_new_curation_round(session):
    before = {
        "documents": session.scalar(select(func.count(DocumentVersion.id))),
        "evidence": session.scalar(select(func.count(Evidence.id))),
        "events": session.scalar(select(func.count(Event.id))),
    }

    seed_database(session)

    after = {
        "documents": session.scalar(select(func.count(DocumentVersion.id))),
        "evidence": session.scalar(select(func.count(Evidence.id))),
        "events": session.scalar(select(func.count(Event.id))),
    }
    assert after == before
    assert session.get(DocumentVersion, "doc-cxmt-giga-supplement-2017")
    assert session.get(Evidence, "evi-cxmt-giga-rd-boundary-2017")
    assert (
        session.get(Evidence, "evi-cxmt-aet-tapeout").independence_group
        == "cxmt-506-2018-project-news-lineage"
    )


def test_cxmt_blind_dates_include_only_then_public_information(session):
    at_2017 = set(
        session.scalars(
            select(Event.id).where(
                Event.entity_id == "cxmt",
                Event.disclosed_at <= "2017-12-31",
                Event.retrospective_label.is_(False),
            )
        )
    )
    assert "ev-cxmt-2017-rd-boundary" in at_2017
    assert "ev-cxmt-2017-execution-risk" in at_2017
    assert "ev-cxmt-2018-project-terms-restated" not in at_2017
    assert "ev-cxmt-2019-production" not in at_2017

    at_2018 = set(
        session.scalars(
            select(Event.id).where(
                Event.entity_id == "cxmt",
                Event.disclosed_at <= "2018-12-31",
                Event.retrospective_label.is_(False),
            )
        )
    )
    assert "ev-cxmt-2018-project-terms-restated" in at_2018
    assert "ev-cxmt-2018-electric-wafer-lead" in at_2018
    assert "ev-cxmt-2018-management-transition-lead" in at_2018
    assert "ev-cxmt-2019-production" not in at_2018
    assert "ev-cxmt-2018-sample-label" not in at_2018
