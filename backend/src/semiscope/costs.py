from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .config import Settings
from .domain import CostUsage


PRICE_PER_MILLION = {
    "deepseek-v4-flash": (1.0, 2.0),
    "deepseek-v4-pro": (3.0, 6.0),
    "qwen3-vl-flash": (2.0, 8.0),
}


@dataclass(frozen=True)
class BudgetState:
    pilot_used: float
    pilot_limit: float
    monthly_used: float
    monthly_limit: float
    allowed: bool
    reason: str


def estimate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    input_price, output_price = PRICE_PER_MILLION.get(model, (3.0, 10.0))
    return round(
        (input_tokens / 1_000_000) * input_price
        + (output_tokens / 1_000_000) * output_price,
        6,
    )


def budget_state(session: Session, settings: Settings) -> BudgetState:
    pilot_used = float(
        session.scalar(select(func.coalesce(func.sum(CostUsage.estimated_cny), 0.0)))
        or 0.0
    )
    month_prefix = datetime.now().strftime("%Y-%m")
    monthly_used = float(
        session.scalar(
            select(func.coalesce(func.sum(CostUsage.estimated_cny), 0.0)).where(
                func.strftime("%Y-%m", CostUsage.created_at) == month_prefix
            )
        )
        or 0.0
    )

    pilot_stop = settings.pilot_budget_cny * 0.95
    monthly_stop = settings.monthly_budget_cny * 0.95
    allowed = pilot_used < pilot_stop and monthly_used < monthly_stop
    if pilot_used >= pilot_stop:
        reason = "六周试点费用已达到95%安全停止线"
    elif monthly_used >= monthly_stop:
        reason = "本月费用已达到95%安全停止线"
    else:
        reason = "预算允许"
    return BudgetState(
        pilot_used=round(pilot_used, 4),
        pilot_limit=settings.pilot_budget_cny,
        monthly_used=round(monthly_used, 4),
        monthly_limit=settings.monthly_budget_cny,
        allowed=allowed,
        reason=reason,
    )


def record_cost(
    session: Session,
    *,
    run_id: str | None,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached: bool,
) -> CostUsage:
    amount = 0.0 if cached else estimate_cost(model, input_tokens, output_tokens)
    row = CostUsage(
        run_id=run_id,
        provider=provider,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        estimated_cny=amount,
        cached=cached,
    )
    session.add(row)
    session.commit()
    session.refresh(row)
    return row
