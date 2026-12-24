"""AI 总结运行期配置：应用内保存的配置覆盖启动环境变量默认值。"""

from __future__ import annotations

from dataclasses import dataclass, replace
from datetime import datetime

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_datetime,
    to_int,
)
from academic_backend.infrastructure.repositories.system import SystemRepository
from academic_backend.infrastructure.unit_of_work import UnitOfWork


@dataclass(frozen=True)
class ResolvedAiConfig:
    config: AppConfig
    source: str
    api_key_configured: bool
    updated_by: int | None = None
    updated_at: datetime | None = None


def resolve_ai_config(uow: UnitOfWork, base_config: AppConfig) -> ResolvedAiConfig:
    """读取数据库中的 AI 服务配置；无记录时沿用环境变量/默认值。

    调用方只需在数据库读事务内获取快照，后续网络调用发生在事务之外。
    """

    row = SystemRepository(uow).get_ai_config()
    if row is None:
        return ResolvedAiConfig(
            config=base_config,
            source="environment",
            api_key_configured=bool(base_config.ai_api_key),
        )
    api_key = str(row.get("api_key") or "")
    config = replace(
        base_config,
        ai_enabled=to_bool(row.get("enabled")),
        ai_base_url=str(row["base_url"]),
        ai_api_key=api_key,
        ai_model=str(row["model"]),
        ai_timeout_seconds=float(row["timeout_seconds"]),
        ai_max_output_tokens=int(row["max_output_tokens"]),
        ai_temperature=float(row["temperature"]),
    )
    return ResolvedAiConfig(
        config=config,
        source="database",
        api_key_configured=bool(api_key),
        updated_by=to_int(row.get("updated_by")),
        updated_at=to_datetime(row.get("updated_at")),
    )
