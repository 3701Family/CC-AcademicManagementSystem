from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.ai.openai_compatible import (
    OpenAICompatibleChatClient,
)
from academic_backend.interfaces.errors import ServiceUnavailableError


class _AiHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        self.server.recorded = {
            "path": self.path,
            "headers": dict(self.headers.items()),
            "body": json.loads(raw.decode("utf-8")),
        }
        body = self.server.response_body
        self.send_response(self.server.response_status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


class AiClientTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _AiHandler)
        self.server.recorded = None
        self.server.response_status = 200
        self.server.response_body = json.dumps(
            {
                "model": "demo-model-2026",
                "choices": [{"message": {"role": "assistant", "content": "这是一段总结。"}}],
            },
            ensure_ascii=False,
        ).encode("utf-8")
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def _config(self, **overrides) -> AppConfig:
        values = {
            "ai_enabled": True,
            "ai_base_url": f"http://127.0.0.1:{self.port}/v1",
            "ai_api_key": "sk-test-secret",
            "ai_model": "demo-model",
            "ai_timeout_seconds": 5,
            "ai_max_output_tokens": 321,
            "ai_temperature": 0.3,
        }
        values.update(overrides)
        return AppConfig(**values)

    def _client(self, config: AppConfig) -> OpenAICompatibleChatClient:
        return OpenAICompatibleChatClient(
            config, opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        )

    def test_sends_chat_completions_request_and_returns_content(self) -> None:
        result = self._client(self._config()).complete(
            [{"role": "system", "content": "规则"}, {"role": "user", "content": "数据"}]
        )
        self.assertEqual(result.content, "这是一段总结。")
        self.assertEqual(result.model, "demo-model-2026")
        recorded = self.server.recorded
        self.assertIsNotNone(recorded)
        self.assertEqual(recorded["path"], "/v1/chat/completions")
        self.assertEqual(recorded["headers"].get("Authorization"), "Bearer sk-test-secret")
        body = recorded["body"]
        self.assertEqual(body["model"], "demo-model")
        self.assertEqual(body["messages"][0], {"role": "system", "content": "规则"})
        self.assertEqual(body["max_tokens"], 321)
        self.assertEqual(body["temperature"], 0.3)

    def test_full_chat_completions_url_is_not_duplicated(self) -> None:
        self._client(
            self._config(ai_base_url=f"http://127.0.0.1:{self.port}/v1/chat/completions")
        ).complete([{"role": "user", "content": "hi"}])
        self.assertEqual(self.server.recorded["path"], "/v1/chat/completions")

    def test_http_error_becomes_service_unavailable(self) -> None:
        self.server.response_status = 429
        self.server.response_body = b'{"error":{"message":"rate limit"}}'
        with self.assertRaises(ServiceUnavailableError) as raised:
            self._client(self._config()).complete([{"role": "user", "content": "hi"}])
        self.assertEqual(raised.exception.details.get("status"), 429)

    def test_invalid_response_and_disabled_config_are_rejected(self) -> None:
        self.server.response_body = b'{"choices":[]}'
        with self.assertRaises(ServiceUnavailableError):
            self._client(self._config()).complete([{"role": "user", "content": "hi"}])
        with self.assertRaises(ServiceUnavailableError) as raised:
            self._client(self._config(ai_enabled=False)).complete(
                [{"role": "user", "content": "hi"}]
            )
        self.assertIn("未启用", raised.exception.message)

    def test_ai_settings_from_env_are_sanitized(self) -> None:
        config = AppConfig.from_env(
            {
                "ACADEMIC_DB_USERNAME": "svc",
                "ACADEMIC_DB_PASSWORD": "db-secret",
                "ACADEMIC_AI_ENABLED": "true",
                "ACADEMIC_AI_BASE_URL": "https://provider.example/v1/",
                "ACADEMIC_AI_API_KEY": "sk-env-secret",
                "ACADEMIC_AI_MODEL": "provider-model",
                "ACADEMIC_AI_MAX_OUTPUT_TOKENS": "640",
            }
        )
        self.assertTrue(config.ai_enabled)
        self.assertEqual(config.ai_base_url, "https://provider.example/v1")
        self.assertEqual(config.ai_model, "provider-model")
        self.assertEqual(config.ai_max_output_tokens, 640)
        self.assertNotIn("sk-env-secret", repr(config))
        self.assertNotIn("sk-env-secret", str(config.sanitized()))
        self.assertTrue(config.sanitized()["ai_api_key_configured"])
        with self.assertRaises(ValueError):
            AppConfig(ai_enabled=True, ai_base_url="not-a-url").validate()


if __name__ == "__main__":
    unittest.main()
