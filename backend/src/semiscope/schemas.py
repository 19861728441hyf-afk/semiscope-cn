from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


DecisionState = Literal["pending", "confirmed", "rejected", "held"]


class ReviewDecision(BaseModel):
    decision: DecisionState
    note: str = Field(default="", max_length=1000)


class ResearchRunCreate(BaseModel):
    entity_id: str | None = None
    topic: str = Field(min_length=2, max_length=500)
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")


class ManualEvidenceCreate(BaseModel):
    entity_id: str
    source_name: str
    source_url: HttpUrl
    title: str
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    disclosed_at: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    source_grade: Literal["S", "A", "B", "C", "D"]
    quote: str = ""
    location: str = ""
    label_only: bool = False


class CostRecordCreate(BaseModel):
    run_id: str | None = None
    provider: str
    model: str
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)
    cached: bool = False
