from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from .domain import DocumentVersion, Evidence


@dataclass
class GateIssue:
    code: str
    severity: str
    message: str


@dataclass
class GateResult:
    publishable: bool
    evidence_state: str
    issues: list[GateIssue] = field(default_factory=list)


PLAN_TERMS = ("计划", "预计", "拟", "目标", "有望", "争取", "推进中")
MASS_PRODUCTION_TERMS = ("量产", "规模生产", "规模交付", "大批量")
RESULT_TERMS = (
    *MASS_PRODUCTION_TERMS,
    "已经开工",
    "已开工",
    "已投产",
    "实际产能",
    "已形成产能",
    "正式生产",
)
EARLY_STAGE_TERMS = ("送样", "验证", "小批量", "工程样品", "试产")
R_AND_D_TERMS = (
    "科研项目",
    "研发项目",
    "研究开发阶段",
    "应用拓展阶段",
    "项目验收",
    "通过国家级项目",
)
COMMERCIAL_RESULT_TERMS = (
    *MASS_PRODUCTION_TERMS,
    "批量供货",
    "持续供货",
    "形成收入",
    "规模收入",
    "商业化成功",
)
VALIDATION_TERMS = ("验证", "测试", "可靠性")
COMMERCIAL_COMMITMENT_TERMS = (
    "采购",
    "订单",
    "定点",
    "合格供应商",
    "形成收入",
    "规模收入",
    "持续采购",
)
ALLEGATION_TERMS = ("起诉", "指控", "allege", "alleged", "indictment", "indicted")
ADJUDICATION_TERMS = ("定罪", "判决", "已经判定", "裁定构成", "convicted", "found guilty")
TERMINATION_TERMS = ("决定终止", "项目终止", "不再具备先前的紧迫性")
ACTIVE_PROJECT_TERMS = (
    "正在建设",
    "仍在推进",
    "继续建设",
    "按期投产",
    "形成产能",
    "实现产能",
    "已经投产",
)
SPECIFIC_PRODUCT_TERMS = (
    "UNDERFILL",
    "DAF",
    "CDAF",
    "TIM1",
    "底部填充胶",
    "LID",
)


def _has_standalone_tim1(text: str) -> bool:
    """Distinguish TIM1 from adjacent, already-mature TIM1.5 products."""

    return "TIM1" in text.upper().replace("TIM1.5", "")


def _product_scope_mismatch(claim_text: str, quote: str) -> bool:
    claim_upper = claim_text.upper()
    quote_upper = quote.upper()
    commercial_claim = any(
        term in claim_text
        for term in (*MASS_PRODUCTION_TERMS, "稳定批量", "批量供货", "批量交付")
    )
    if not commercial_claim:
        return False

    if _has_standalone_tim1(claim_text) and not _has_standalone_tim1(quote):
        return True

    product_tokens = ("UNDERFILL", "DAF", "CDAF", "LID")
    if any(token in claim_upper for token in product_tokens) and not any(
        token in quote_upper for token in product_tokens
    ):
        return True

    return (
        "先进封装材料" in claim_text
        and "成熟产品" in quote
        and "先进封装材料" not in quote
    )


def _unspecified_purchase_as_product(claim_text: str, quote: str) -> bool:
    claim_upper = claim_text.upper()
    quote_upper = quote.upper()
    return (
        "采购材料" in quote
        and any(term in claim_upper for term in SPECIFIC_PRODUCT_TERMS)
        and not any(term in quote_upper for term in SPECIFIC_PRODUCT_TERMS)
    )


def _packaging_level_mismatch(claim_text: str, quote: str) -> bool:
    return (
        "芯片级底填" in claim_text
        and any(term in claim_text for term in ("批量", "已出货", "形成收入"))
        and "板级底填" in quote
        and "芯片级底填" in quote
        and "尚未出货" in quote
    )


def _model_scope_generalization(claim_text: str, quote: str) -> bool:
    return (
        "部分型号" in quote
        and any(term in claim_text for term in ("全部", "全系列", "整体"))
        and any(term in claim_text for term in ("量产", "批量", "规模收入"))
    )


def evaluate_claim(
    session: Session,
    *,
    claim_text: str,
    entity_id: str,
    evidence_ids: list[str],
    as_of: str,
) -> GateResult:
    issues: list[GateIssue] = []
    rows = list(
        session.execute(
            select(Evidence, DocumentVersion)
            .join(DocumentVersion, Evidence.document_id == DocumentVersion.id)
            .where(Evidence.id.in_(evidence_ids))
        ).all()
    )
    if not rows:
        return GateResult(
            publishable=False,
            evidence_state="unknown",
            issues=[
                GateIssue("NO_EVIDENCE", "critical", "关键结论没有关联原始证据")
            ],
        )

    independence_groups: set[str] = set()
    highest_grade = "D"
    grade_rank = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}
    contradictory = False

    for evidence, document in rows:
        if evidence.entity_id != entity_id:
            issues.append(
                GateIssue("ENTITY_MISMATCH", "critical", "证据归属实体与主张不一致")
            )
        if not evidence.quote.strip() or not evidence.location.strip():
            issues.append(
                GateIssue("MISSING_CITATION", "critical", "证据缺少原文或精确位置")
            )
        if document.valid_from > as_of:
            issues.append(
                GateIssue(
                    "TIME_TRAVEL",
                    "critical",
                    f"资料在研究截止日之后才公开：{document.valid_from}",
                )
            )
        if document.label_only:
            issues.append(
                GateIssue(
                    "RETROSPECTIVE_LABEL",
                    "critical",
                    "事后结果标签禁止进入早期推理",
                )
            )
        if evidence.source_grade in {"C", "D"}:
            issues.append(
                GateIssue(
                    "LOW_GRADE_SOURCE",
                    "high",
                    "C/D级来源只能生成核查任务，不能确认关键事实",
                )
            )
        if any(term in evidence.quote for term in PLAN_TERMS) and any(
            term in claim_text for term in RESULT_TERMS
        ):
            issues.append(
                GateIssue(
                    "PLAN_AS_RESULT",
                    "critical",
                    "计划性表述不能支持已完成或量产结论",
                )
            )
        if any(term in evidence.quote for term in TERMINATION_TERMS) and any(
            term in claim_text for term in ACTIVE_PROJECT_TERMS
        ):
            issues.append(
                GateIssue(
                    "TERMINATED_PROJECT_AS_ACTIVE",
                    "critical",
                    "已终止或被替换的项目不能继续作为在建、投产或形成产能的依据",
                )
            )
        if any(term in evidence.quote for term in EARLY_STAGE_TERMS) and any(
            term in claim_text for term in MASS_PRODUCTION_TERMS
        ):
            issues.append(
                GateIssue(
                    "STAGE_JUMP",
                    "critical",
                    "送样、验证、小批量或试产不能升级为规模量产",
                )
            )
        if any(term in evidence.quote for term in R_AND_D_TERMS) and any(
            term in claim_text for term in COMMERCIAL_RESULT_TERMS
        ):
            issues.append(
                GateIssue(
                    "R_AND_D_AS_COMMERCIALIZATION",
                    "critical",
                    "科研立项、技术验收或研发阶段不能单独证明批量供货、收入或商业化成功",
                )
            )
        if any(term in evidence.quote for term in VALIDATION_TERMS) and any(
            term in claim_text for term in COMMERCIAL_COMMITMENT_TERMS
        ):
            issues.append(
                GateIssue(
                    "VALIDATION_AS_PURCHASE",
                    "critical",
                    "通过测试或可靠性验证不能证明已经定点、采购或形成收入",
                )
            )
        if _product_scope_mismatch(claim_text, evidence.quote):
            issues.append(
                GateIssue(
                    "PRODUCT_SCOPE_MISMATCH",
                    "critical",
                    "相邻成熟产品的批量供货不能证明目标先进产品达到同一阶段",
                )
            )
        if _unspecified_purchase_as_product(claim_text, evidence.quote):
            issues.append(
                GateIssue(
                    "UNSPECIFIED_PURCHASE_AS_PRODUCT",
                    "critical",
                    "对手方仅披露采购材料时，不能归因到某个具体产品或商业化阶段",
                )
            )
        if _packaging_level_mismatch(claim_text, evidence.quote):
            issues.append(
                GateIssue(
                    "PACKAGING_LEVEL_MISMATCH",
                    "critical",
                    "板级底填的批量状态不能转移到仍未出货的芯片级底填",
                )
            )
        if _model_scope_generalization(claim_text, evidence.quote):
            issues.append(
                GateIssue(
                    "MODEL_SCOPE_GENERALIZATION",
                    "critical",
                    "部分型号的验证或进展不能推广为全系列产品已经量产或形成规模收入",
                )
            )
        if any(term.lower() in evidence.quote.lower() for term in ALLEGATION_TERMS) and any(
            term.lower() in claim_text.lower() for term in ADJUDICATION_TERMS
        ):
            issues.append(
                GateIssue(
                    "ALLEGATION_AS_JUDGMENT",
                    "critical",
                    "起诉或指控材料不能写成已经定罪或形成终局判决",
                )
            )
        if not evidence.supports:
            contradictory = True
        independence_groups.add(evidence.independence_group)
        if grade_rank[evidence.source_grade] > grade_rank[highest_grade]:
            highest_grade = evidence.source_grade

    if len(rows) > 1 and len(independence_groups) == 1:
        issues.append(
            GateIssue(
                "SOURCE_BLOODLINE",
                "high",
                "多份材料来自同一原始血缘，不能算作交叉验证",
            )
        )

    critical = any(issue.severity == "critical" for issue in issues)
    if contradictory:
        evidence_state = "contradicted"
    elif critical:
        evidence_state = "single_source"
    elif len(independence_groups) >= 2 and highest_grade in {"S", "A", "B"}:
        evidence_state = "corroborated"
    elif highest_grade in {"S", "A", "B"}:
        evidence_state = "single_source"
    else:
        evidence_state = "lead"

    publishable = not critical and not contradictory and highest_grade in {
        "S",
        "A",
        "B",
    }
    return GateResult(
        publishable=publishable,
        evidence_state=evidence_state,
        issues=issues,
    )
