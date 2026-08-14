from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="SEMISCOPE_",
        extra="ignore",
    )

    data_root: Path = Path(r"E:\SemiScopeData")
    db_path: Path = Path(r"E:\SemiScopeData\semiscope.db")
    ai_enabled: bool = False
    scheduler_enabled: bool = True
    deepseek_api_key: str | None = Field(
        default=None, validation_alias="DEEPSEEK_API_KEY"
    )
    bailian_api_key: str | None = Field(
        default=None, validation_alias="BAILIAN_API_KEY"
    )
    pilot_budget_cny: float = 30.0
    monthly_budget_cny: float = 10.0
    api_port: int = 8765
    request_timeout_seconds: int = 45

    @property
    def raw_root(self) -> Path:
        return self.data_root / "raw"

    @property
    def reports_root(self) -> Path:
        return self.data_root / "reports"

    @property
    def snapshots_root(self) -> Path:
        return self.data_root / "snapshots"

    def ensure_directories(self) -> None:
        for path in (
            self.data_root,
            self.raw_root,
            self.reports_root,
            self.snapshots_root,
        ):
            path.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    return Settings()
