from __future__ import annotations

from semiscope.gates import evaluate_claim


def issue_codes(result) -> set[str]:
    return {item.code for item in result.issues}


def test_future_and_retrospective_evidence_cannot_enter_blind_test(session):
    result = evaluate_claim(
        session,
        claim_text="2018年已经获得首笔订单",
        entity_id="cxmt",
        evidence_ids=["evi-cxmt-timeline-order"],
        as_of="2018-12-31",
    )
    assert result.publishable is False
    assert {"TIME_TRAVEL", "RETROSPECTIVE_LABEL"} <= issue_codes(result)


def test_small_batch_cannot_be_upgraded_to_mass_production(session):
    result = evaluate_claim(
        session,
        claim_text="先进封装材料已经实现规模量产",
        entity_id="debon",
        evidence_ids=["evi-debon-h1-small-batch"],
        as_of="2025-12-31",
    )
    assert result.publishable is False
    assert "STAGE_JUMP" in issue_codes(result)


def test_planned_capacity_cannot_be_treated_as_actual_output(session):
    result = evaluate_claim(
        session,
        claim_text="福建晋华已经实现规模生产",
        entity_id="jhicc",
        evidence_ids=["evi-jhicc-plan-capacity"],
        as_of="2017-12-31",
    )
    assert result.publishable is False
    assert "PLAN_AS_RESULT" in issue_codes(result)


def test_counterevidence_forces_contradicted_state(session):
    result = evaluate_claim(
        session,
        claim_text="福建晋华商业化持续推进",
        entity_id="jhicc",
        evidence_ids=["evi-jhicc-fab-top", "evi-jhicc-bis"],
        as_of="2018-12-31",
    )
    assert result.publishable is False
    assert result.evidence_state == "contradicted"


def test_c_grade_source_only_creates_a_lead(session):
    result = evaluate_claim(
        session,
        claim_text="506项目进入投片阶段",
        entity_id="cxmt",
        evidence_ids=["evi-cxmt-aet-tapeout"],
        as_of="2018-12-31",
    )
    assert result.publishable is False
    assert result.evidence_state == "lead"
    assert "LOW_GRADE_SOURCE" in issue_codes(result)


def test_duplicate_reports_do_not_become_cross_validation(session):
    result = evaluate_claim(
        session,
        claim_text="506项目进入电性片投片阶段",
        entity_id="cxmt",
        evidence_ids=[
            "evi-cxmt-aet-tapeout",
            "evi-cxmt-trendforce-electric-wafer",
        ],
        as_of="2018-12-31",
    )
    assert result.publishable is False
    assert result.evidence_state == "lead"
    assert {"LOW_GRADE_SOURCE", "SOURCE_BLOODLINE"} <= issue_codes(result)


def test_indictment_cannot_be_rewritten_as_conviction(session):
    result = evaluate_claim(
        session,
        claim_text="美国司法部已经判定晋华构成商业秘密犯罪",
        entity_id="jhicc",
        evidence_ids=["evi-jhicc-doj-indictment"],
        as_of="2018-12-31",
    )
    assert result.publishable is False
    assert "ALLEGATION_AS_JUDGMENT" in issue_codes(result)


def test_adjacent_mature_product_cannot_upgrade_tim1(session):
    result = evaluate_claim(
        session,
        claim_text="TIM1已经实现稳定批量供货",
        entity_id="debon",
        evidence_ids=["evi-debon-h1-2026-mature-bulk"],
        as_of="2026-08-14",
    )
    assert result.publishable is False
    assert "PRODUCT_SCOPE_MISMATCH" in issue_codes(result)


def test_reliability_validation_cannot_be_rewritten_as_purchase(session):
    result = evaluate_claim(
        session,
        claim_text="TIM1已经获得采购订单并形成规模收入",
        entity_id="debon",
        evidence_ids=["evi-debon-h1-2026-tim1-reliability"],
        as_of="2026-08-14",
    )
    assert result.publishable is False
    assert "VALIDATION_AS_PURCHASE" in issue_codes(result)


def test_company_progress_updates_are_not_independent_confirmation(session):
    result = evaluate_claim(
        session,
        claim_text="先进封装材料处于小批量交付阶段",
        entity_id="debon",
        evidence_ids=[
            "evi-debon-h1-small-batch",
            "evi-debon-ar-2025-advanced-small-batch",
            "evi-debon-h1-2026-advanced-small-batch",
        ],
        as_of="2026-08-14",
    )
    assert result.evidence_state == "single_source"
    assert "SOURCE_BLOODLINE" in issue_codes(result)


def test_terminated_project_cannot_remain_active_capacity(session):
    result = evaluate_claim(
        session,
        claim_text="35吨半导体电子封装材料项目仍在推进并将形成产能",
        entity_id="debon",
        evidence_ids=["evi-debon-project-termination-2026"],
        as_of="2026-08-14",
    )
    assert result.publishable is False
    assert result.evidence_state == "contradicted"
    assert "TERMINATED_PROJECT_AS_ACTIVE" in issue_codes(result)


def test_new_project_planned_capacity_is_not_actual_capacity(session):
    result = evaluate_claim(
        session,
        claim_text="华南基地已经开工并已形成产能",
        entity_id="debon",
        evidence_ids=["evi-debon-project-replacement-scope-2026"],
        as_of="2026-08-14",
    )
    assert result.publishable is False
    assert "PLAN_AS_RESULT" in issue_codes(result)


def test_generic_counterparty_purchase_cannot_confirm_specific_product(session):
    result = evaluate_claim(
        session,
        claim_text="通富微电已经采购德邦TIM1并形成规模收入",
        entity_id="debon",
        evidence_ids=["evi-debon-tfme-subsidiary-purchase-2025"],
        as_of="2026-08-14",
    )
    assert result.publishable is False
    assert "UNSPECIFIED_PURCHASE_AS_PRODUCT" in issue_codes(result)


def test_board_level_underfill_cannot_upgrade_chip_level_underfill(session):
    result = evaluate_claim(
        session,
        claim_text="芯片级底填已经批量出货并形成收入",
        entity_id="debon",
        evidence_ids=["evi-debon-ir-2024-underfill-levels"],
        as_of="2024-12-31",
    )
    assert result.publishable is False
    assert "PACKAGING_LEVEL_MISMATCH" in issue_codes(result)


def test_partial_models_cannot_upgrade_entire_product_series(session):
    result = evaluate_claim(
        session,
        claim_text="DAF全系列产品已经批量出货并形成规模收入",
        entity_id="debon",
        evidence_ids=["evi-debon-ar-2023-advanced-model-validation"],
        as_of="2024-12-31",
    )
    assert result.publishable is False
    assert "MODEL_SCOPE_GENERALIZATION" in issue_codes(result)


def test_research_project_acceptance_cannot_prove_commercialization(session):
    result = evaluate_claim(
        session,
        claim_text="芯片级底部填充胶已经实现批量供货并商业化成功",
        entity_id="debon",
        evidence_ids=["evi-debon-ar-2022-underfill-application-stage"],
        as_of="2023-04-15",
    )
    assert result.publishable is False
    assert "R_AND_D_AS_COMMERCIALIZATION" in issue_codes(result)
