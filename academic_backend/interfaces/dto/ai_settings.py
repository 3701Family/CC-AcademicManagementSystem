"""管理员在应用内维护 AI 服务配置的 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class AiServiceConfigDTO(Dto):
    enabled: bool
    base_url: str
    model: str
    timeout_seconds: float
    max_output_tokens: int
    temperature: float
    api_key_configured: bool
    source: str
    updated_by: int | None = None
    updated_at: datetime | None = None


@dataclass(frozen=True)
class SetAiServiceConfigRequest(Dto):
    enabled: bool
    base_url: str
    model: str
    api_key: str | None = field(default=None, metadata={"sensitive": True})
    clear_api_key: bool = False
    timeout_seconds: float = 30.0
    max_output_tokens: int = 800
    temperature: float = 0.2


@dataclass(frozen=True)
class AiConnectionTestDTO(Dto):
    ok: bool
    message: str
    model: str | None = None
    audit_id: int | None = None
