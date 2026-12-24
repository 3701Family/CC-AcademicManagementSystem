"""OpenAI Chat Completions 兼容客户端。

只依赖标准库；通过 ``ACADEMIC_AI_BASE_URL`` 切换 OpenAI、DeepSeek、通义千问
兼容模式、智谱等任何实现 ``POST {base_url}/chat/completions`` 协议的服务商。
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Mapping, Protocol, Sequence

from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.errors import ServiceUnavailableError

_MAX_RESPONSE_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class AiChatResult:
    content: str
    model: str


class ChatCompletionClient(Protocol):
    """AI 总结用例依赖的最小接口，测试可注入假实现。"""

    def complete(self, messages: Sequence[Mapping[str, str]]) -> AiChatResult:
        ...


class OpenAICompatibleChatClient:
    """按 OpenAI Chat Completions（CC）协议调用可配置的模型服务。"""

    def __init__(
        self,
        config: AppConfig,
        *,
        opener: urllib.request.OpenerDirector | None = None,
    ) -> None:
        self._config = config
        # 外部模型 API 可能需要系统代理；测试可注入不带代理的 opener。
        self._opener = opener or urllib.request.build_opener()

    def _endpoint(self) -> str:
        base = self._config.ai_base_url.strip().rstrip("/")
        if base.endswith("/chat/completions"):
            return base
        return base + "/chat/completions"

    def complete(self, messages: Sequence[Mapping[str, str]]) -> AiChatResult:
        if not self._config.ai_enabled:
            raise ServiceUnavailableError(
                "AI 总结功能未启用",
                {"hint": "设置 ACADEMIC_AI_ENABLED=true 并配置 AI 服务后再试"},
            )
        payload: dict[str, Any] = {
            "model": self._config.ai_model,
            "messages": [dict(message) for message in messages],
            "temperature": self._config.ai_temperature,
        }
        if self._config.ai_max_output_tokens > 0:
            payload["max_tokens"] = self._config.ai_max_output_tokens
        headers = {
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": "AcademicManagementSystem/0.1",
        }
        if self._config.ai_api_key:
            headers["Authorization"] = f"Bearer {self._config.ai_api_key}"
        request = urllib.request.Request(
            self._endpoint(),
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with self._opener.open(
                request, timeout=self._config.ai_timeout_seconds
            ) as response:
                raw = response.read(_MAX_RESPONSE_BYTES + 1)
        except urllib.error.HTTPError as error:
            try:
                error.read(4096)
            except Exception:
                pass
            raise ServiceUnavailableError(
                "AI 服务调用失败",
                {"status": int(error.code)},
            ) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise ServiceUnavailableError(
                "无法连接 AI 服务",
                {"reason": type(error).__name__},
            ) from None
        if len(raw) > _MAX_RESPONSE_BYTES:
            raise ServiceUnavailableError("AI 服务响应过大")
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ServiceUnavailableError("AI 服务响应不是合法的 JSON") from None
        if not isinstance(body, dict):
            raise ServiceUnavailableError("AI 服务响应格式不合法")
        choices = body.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ServiceUnavailableError("AI 服务响应缺少 choices")
        first = choices[0] if isinstance(choices[0], dict) else {}
        message = first.get("message") if isinstance(first, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            parts: list[str] = []
            for part in content:
                if isinstance(part, str):
                    parts.append(part)
                elif isinstance(part, dict) and isinstance(part.get("text"), str):
                    parts.append(part["text"])
            content = "".join(parts)
        if not isinstance(content, str) or not content.strip():
            raise ServiceUnavailableError("AI 服务响应没有可用文本")
        return AiChatResult(
            content=content.strip(),
            model=str(body.get("model") or self._config.ai_model),
        )
