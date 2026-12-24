from __future__ import annotations

import os
import secrets
import unittest
from unittest.mock import patch

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.ai.openai_compatible import AiChatResult
from academic_backend.interfaces.dto.ai import StudentAiSummaryRequest
from academic_backend.interfaces.dto.ai_settings import SetAiServiceConfigRequest
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.serialize import to_primitive
from academic_backend.interfaces.errors import (
    PermissionDeniedError,
    ServiceUnavailableError,
    ValidationError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class AiSettingsIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        session = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.admin_token = session.session_token
        cls.suffix = secrets.token_hex(4)
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token,
                CreatePersonRequest(full_name="AI 设置权限测试学生"),
            ).resource_id
        )
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=f"aisetting{cls.suffix}",
                password="AiSetting123!",
                role_codes=("student",),
            ),
        )
        cls.student_token = cls.backend.auth.login(
            LoginRequest(
                username=f"aisetting{cls.suffix}", password="AiSetting123!"
            )
        ).session_token

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def setUp(self) -> None:
        self._clear_ai_config()

    def tearDown(self) -> None:
        self._clear_ai_config()

    def _clear_ai_config(self) -> None:
        with self.backend._uow.write() as uow:
            uow.execute("DELETE FROM ai_service_config WHERE config_id = 1")

    def _request(self, **overrides) -> SetAiServiceConfigRequest:
        values = {
            "enabled": True,
            "base_url": "https://demo.example/v1/",
            "model": "demo-model",
            "api_key": "sk-config-test-secret",
            "timeout_seconds": 12.5,
            "max_output_tokens": 456,
            "temperature": 0.4,
        }
        values.update(overrides)
        return SetAiServiceConfigRequest(**values)

    def test_admin_can_configure_and_secret_is_never_returned(self) -> None:
        initial = self.backend.system.get_ai_config(self.admin_token)
        self.assertEqual(initial.source, "environment")
        result = self.backend.system.set_ai_config(
            self.admin_token, self._request()
        )
        self.assertEqual(result.status, "updated")
        self.assertIsNotNone(result.audit_id)
        self.assertEqual(result.data.get("api_key_configured"), True)

        dto = self.backend.system.get_ai_config(self.admin_token)
        self.assertTrue(dto.enabled)
        self.assertEqual(dto.base_url, "https://demo.example/v1")
        self.assertEqual(dto.model, "demo-model")
        self.assertEqual(dto.timeout_seconds, 12.5)
        self.assertEqual(dto.max_output_tokens, 456)
        self.assertEqual(dto.temperature, 0.4)
        self.assertTrue(dto.api_key_configured)
        self.assertEqual(dto.source, "database")
        self.assertNotIn("sk-config-test-secret", repr(dto))
        self.assertNotIn("sk-config-test-secret", str(to_primitive(dto)))

        # 留空 API Key 保存其他字段时，原密钥保持已配置。
        self.backend.system.set_ai_config(
            self.admin_token,
            SetAiServiceConfigRequest(
                enabled=True,
                base_url="https://demo.example/v1",
                model="demo-model-2",
            ),
        )
        kept = self.backend.system.get_ai_config(self.admin_token)
        self.assertEqual(kept.model, "demo-model-2")
        self.assertTrue(kept.api_key_configured)

        cleared = self.backend.system.set_ai_config(
            self.admin_token,
            SetAiServiceConfigRequest(
                enabled=True,
                base_url="https://demo.example/v1",
                model="demo-model-2",
                clear_api_key=True,
            ),
        )
        self.assertFalse(cleared.data.get("api_key_configured"))
        self.assertFalse(
            self.backend.system.get_ai_config(self.admin_token).api_key_configured
        )

    def test_settings_are_admin_only_and_validated(self) -> None:
        with self.assertRaises(PermissionDeniedError):
            self.backend.system.get_ai_config(self.student_token)
        with self.assertRaises(PermissionDeniedError):
            self.backend.system.set_ai_config(self.student_token, self._request())
        with self.assertRaises(PermissionDeniedError):
            self.backend.system.test_ai_config(self.student_token)
        for invalid in (
            self._request(base_url="not-a-url"),
            self._request(model="   "),
            self._request(timeout_seconds=0),
            self._request(max_output_tokens=-1),
            self._request(temperature=3),
            self._request(api_key="sk-new", clear_api_key=True),
        ):
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValidationError):
                    self.backend.system.set_ai_config(self.admin_token, invalid)

    def test_saved_config_drives_ai_summary_runtime_immediately(self) -> None:
        self.backend.system.set_ai_config(
            self.admin_token, self._request(enabled=False)
        )
        with self.assertRaises(ServiceUnavailableError):
            self.backend.student.ai_summary(
                self.student_token, StudentAiSummaryRequest()
            )
        runtime = self.backend._ai_summary_service._runtime_config()
        self.assertFalse(runtime.ai_enabled)
        self.assertEqual(runtime.ai_base_url, "https://demo.example/v1")
        self.assertEqual(runtime.ai_api_key, "sk-config-test-secret")
        self.assertEqual(runtime.ai_model, "demo-model")
        self.assertEqual(runtime.ai_timeout_seconds, 12.5)
        self.assertEqual(runtime.ai_max_output_tokens, 456)
        self.assertEqual(runtime.ai_temperature, 0.4)

        self.backend.system.set_ai_config(
            self.admin_token, self._request(enabled=True)
        )
        self.assertTrue(
            self.backend._ai_summary_service._runtime_config().ai_enabled
        )

    def test_connection_test_uses_saved_config_and_audits(self) -> None:
        with self.assertRaises(ValidationError):
            self.backend.system.test_ai_config(self.admin_token)
        self.backend.system.set_ai_config(
            self.admin_token, self._request()
        )
        with patch(
            "academic_backend.application.system.service.OpenAICompatibleChatClient"
        ) as client_class:
            client_class.return_value.complete.return_value = AiChatResult(
                content="连接正常", model="demo-model"
            )
            result = self.backend.system.test_ai_config(self.admin_token)
        self.assertTrue(result.ok)
        self.assertEqual(result.message, "连接正常")
        self.assertEqual(result.model, "demo-model")
        self.assertIsNotNone(result.audit_id)
        passed_config = client_class.call_args.args[0]
        self.assertEqual(passed_config.ai_base_url, "https://demo.example/v1")
        self.assertEqual(passed_config.ai_model, "demo-model")
        self.assertEqual(passed_config.ai_api_key, "sk-config-test-secret")


if __name__ == "__main__":
    unittest.main()
