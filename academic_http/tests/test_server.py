from __future__ import annotations

import base64
import io
import json
import threading
import unittest
import zipfile
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from academic_http.router import FacadeRouter
from academic_http.server import build_server
from academic_http.tests.support import FakeBackend

_MISSING = object()


class ServerTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.backend = FakeBackend()
        cls.server = build_server(
            cls.backend,
            host="127.0.0.1",
            port=0,
            router=FacadeRouter(cls.backend),
        )
        cls.port = int(cls.server.server_address[1])
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.opener = build_opener(ProxyHandler({}))

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(
        self,
        method: str,
        path: str,
        payload=_MISSING,
        *,
        token: str | None = None,
        raw: bytes | None = None,
        content_type: str = "application/json",
        port: int | None = None,
        extra_headers: dict[str, str] | None = None,
        expect_json: bool = True,
    ):
        url = f"http://127.0.0.1:{port or self.port}{path}"
        if raw is not None:
            data = raw
        elif payload is _MISSING:
            data = None
        else:
            data = json.dumps(payload).encode("utf-8")
        headers: dict[str, str] = {}
        if data is not None:
            headers["Content-Type"] = content_type
        if token:
            headers["Authorization"] = f"Bearer {token}"
        if extra_headers:
            headers.update(extra_headers)
        request = Request(url, data=data, headers=headers, method=method)
        try:
            with self.opener.open(request, timeout=5) as response:
                body = response.read()
                if not expect_json:
                    return response.status, dict(response.headers), body
                return response.status, dict(response.headers), json.loads(body) if body else None
        except HTTPError as error:
            body = error.read()
            if not expect_json:
                return error.code, dict(error.headers), body
            return error.code, dict(error.headers), json.loads(body) if body else None

    def test_health_endpoint(self) -> None:
        status, _, payload = self.request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["protocol_version"], 2)
        self.assertTrue(payload["data"]["capabilities"]["crash_recovery"])

    def test_route_catalog(self) -> None:
        status, _, payload = self.request("GET", "/api/routes")
        self.assertEqual(status, 200)
        self.assertIn("auth", payload["data"]["facades"])
        self.assertIn("login", payload["data"]["facades"]["auth"])
        self.assertTrue(
            payload["data"]["facades"]["admin"]["create_college"]["token_required"]
        )

    def test_login_and_authorized_calls(self) -> None:
        status, _, payload = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "secret"},
        )
        self.assertEqual(status, 200)
        token = payload["data"]["session_token"]
        self.assertEqual(token, "admin-token")

        status, _, payload = self.request(
            "POST", "/api/admin/list_roles", {}, token=token
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"][0]["role_code"], "admin")

        status, _, payload = self.request(
            "POST",
            "/api/admin/create_college",
            {"college_code": "CS", "college_name": "计算机学院"},
            token=token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["resource_id"], 1)

        status, _, payload = self.request(
            "POST",
            "/api/admin/create_college",
            {"request": {"college_code": "CS", "college_name": "计算机学院"}},
            token=token,
        )
        self.assertEqual(status, 200)

        status, _, payload = self.request(
            "POST", "/api/admin/get_person", {"person_id": 7}, token=token
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["person_id"], 7)

        status, _, payload = self.request(
            "POST", "/api/system/list_configs", {}, token=token
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"][0]["config_key"], "academic.allow_self_registration")

        status, _, payload = self.request(
            "POST",
            "/api/teacher/enter_grades",
            {
                "offering_id": 10,
                "entries": [
                    {"enrollment_id": 1, "usual_score": "80", "exam_score": "90"}
                ],
            },
            token=token,
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["data"]["entry_count"], 1)

    def test_authentication_and_permission_errors(self) -> None:
        status, _, payload = self.request("POST", "/api/admin/list_roles", {})
        self.assertEqual(status, 401)
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"]["code"], "UNAUTHENTICATED")

        status, _, payload = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "wrong"},
        )
        self.assertEqual(status, 401)
        self.assertFalse(payload["ok"])

        status, _, payload = self.request(
            "POST", "/api/admin/list_roles", {}, token="student-token"
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"]["code"], "PERMISSION_DENIED")

    def test_application_error_status_mapping(self) -> None:
        cases = {
            "DUP": (409, "CONFLICT"),
            "BAD": (422, "BUSINESS_RULE"),
            "MISSING": (404, "NOT_FOUND"),
        }
        for college_code, (expected_status, expected_code) in cases.items():
            status, _, payload = self.request(
                "POST",
                "/api/admin/create_college",
                {"college_code": college_code, "college_name": "测试学院"},
                token="admin-token",
            )
            self.assertEqual(status, expected_status, college_code)
            self.assertEqual(payload["error"]["code"], expected_code, college_code)

    def test_route_and_method_errors(self) -> None:
        status, _, payload = self.request("POST", "/api/nope/method", {})
        self.assertEqual(status, 404)
        self.assertEqual(payload["error"]["code"], "ROUTE_NOT_FOUND")

        status, _, payload = self.request("GET", "/nope")
        self.assertEqual(status, 404)
        self.assertFalse(payload["ok"])

        status, headers, payload = self.request("GET", "/api/auth/login")
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "POST")
        self.assertEqual(payload["error"]["code"], "METHOD_NOT_ALLOWED")

        status, headers, _ = self.request("POST", "/health", {})
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "GET")

        status, _, _ = self.request("POST", "/api/routes", {})
        self.assertEqual(status, 405)

    def test_loopback_cors_for_desktop_webview(self) -> None:
        origin = "http://127.0.0.1:19090"
        status, headers, _ = self.request(
            "OPTIONS",
            "/api/auth/login",
            raw=b"",
            extra_headers={
                "Origin": origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )
        self.assertEqual(status, 204)
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), origin)
        self.assertEqual(headers.get("Vary"), "Origin")
        self.assertIn("POST", headers.get("Access-Control-Allow-Methods", ""))
        self.assertIn("Content-Type", headers.get("Access-Control-Allow-Headers", ""))

        status, headers, payload = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "secret"},
            extra_headers={"Origin": origin},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(headers.get("Access-Control-Allow-Origin"), origin)

        status, headers, _ = self.request(
            "OPTIONS",
            "/api/auth/login",
            raw=b"",
            extra_headers={
                "Origin": "https://example.invalid",
                "Access-Control-Request-Method": "POST",
            },
        )
        self.assertEqual(status, 405)
        self.assertIsNone(headers.get("Access-Control-Allow-Origin"))

    def test_request_validation_errors(self) -> None:
        status, _, payload = self.request(
            "POST", "/api/auth/login", raw=b"{bad json"
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"]["code"], "INVALID_ARGUMENT")

        status, _, payload = self.request(
            "POST",
            "/api/auth/login",
            {"username": "admin", "password": "secret", "unknown": 1},
        )
        self.assertEqual(status, 400)
        self.assertFalse(payload["ok"])

        status, _, payload = self.request(
            "POST",
            "/api/admin/create_college",
            {"college_code": "CS"},
            token="admin-token",
        )
        self.assertEqual(status, 400)

        status, _, _ = self.request(
            "POST",
            "/api/admin/get_person",
            {"person_id": "7"},
            token="admin-token",
        )
        self.assertEqual(status, 400)

    def test_media_type_and_body_limits(self) -> None:
        status, _, payload = self.request(
            "POST",
            "/api/auth/login",
            raw=json.dumps({"username": "admin", "password": "secret"}).encode(),
            content_type="text/plain",
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

        backend = FakeBackend()
        small_server = build_server(
            backend,
            host="127.0.0.1",
            port=0,
            max_body_bytes=32,
            router=FacadeRouter(backend),
        )
        port = int(small_server.server_address[1])
        thread = threading.Thread(target=small_server.serve_forever, daemon=True)
        thread.start()
        try:
            status, _, payload = self.request(
                "POST",
                "/api/auth/login",
                {"username": "admin", "password": "secret", "extra": "x" * 100},
                port=port,
            )
            self.assertEqual(status, 413)
            self.assertEqual(payload["error"]["code"], "REQUEST_TOO_LARGE")
        finally:
            small_server.shutdown()
            small_server.server_close()
            thread.join(timeout=5)

    def test_csv_dataset_list_and_download(self) -> None:
        status, _, payload = self.request(
            "GET", "/api/csv/datasets", token="admin-token"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"][0]["name"], "colleges")

        status, headers, body = self.request(
            "GET",
            "/api/csv/export/colleges",
            token="admin-token",
            expect_json=False,
        )
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "text/csv; charset=utf-8")
        self.assertIn(
            'attachment; filename="colleges.csv"',
            headers.get("Content-Disposition", ""),
        )
        self.assertTrue(body.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"college_id,college_code,college_name", body)

        status, _, body = self.request(
            "GET",
            "/api/csv/export/colleges?template=1",
            token="admin-token",
            expect_json=False,
        )
        self.assertEqual(status, 200)
        self.assertIn(b"college_code,college_name", body)
        self.assertNotIn(b"college_id", body)

    def test_csv_import_upload(self) -> None:
        csv_body = "college_code,college_name\r\nCS,Computer\r\n".encode("utf-8")
        status, _, payload = self.request(
            "POST",
            "/api/csv/import/colleges",
            raw=csv_body,
            content_type="text/csv",
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["created_rows"], 1)

        status, _, payload = self.request(
            "POST",
            "/api/csv/import/colleges?mode=fail_existing",
            raw=csv_body,
            content_type="text/csv",
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["mode"], "fail_existing")

        status, _, payload = self.request(
            "POST",
            "/api/csv/import/colleges",
            raw=csv_body,
            content_type="application/json",
            token="admin-token",
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    def test_csv_http_auth_and_methods(self) -> None:
        status, _, payload = self.request("GET", "/api/csv/datasets")
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"]["code"], "UNAUTHENTICATED")

        status, _, payload = self.request("GET", "/api/csv/export/colleges")
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"]["code"], "UNAUTHENTICATED")

        status, headers, payload = self.request(
            "GET", "/api/csv/import/colleges", token="admin-token"
        )
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "POST")
        self.assertEqual(payload["error"]["code"], "METHOD_NOT_ALLOWED")

        status, headers, _ = self.request(
            "POST", "/api/csv/datasets", {}, token="admin-token"
        )
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "GET")

    @staticmethod
    def _zip_archive() -> bytes:
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(
                "colleges.csv",
                "college_code,college_name\r\nCS,Computer\r\n",
            )
        return buffer.getvalue()

    def test_csv_archive_upload(self) -> None:
        archive = self._zip_archive()
        status, _, payload = self.request(
            "POST",
            "/api/csv/import-archive?mode=skip_existing",
            raw=archive,
            content_type="application/zip",
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["data"]["mode"], "skip_existing")
        self.assertEqual(payload["data"]["created_rows"], 1)
        self.assertEqual(self.backend.admin.last_csv_archive, archive)
        self.assertEqual(self.backend.admin.last_csv_archive_mode, "skip_existing")

        status, _, payload = self.request(
            "POST",
            "/api/csv/import-archive?mode=fail_existing",
            raw=archive,
            content_type="application/x-zip-compressed",
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["mode"], "fail_existing")

        status, _, payload = self.request(
            "POST",
            "/api/csv/import-archive",
            raw=archive,
            content_type="application/json",
            token="admin-token",
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    def test_csv_archive_auth_methods_and_generic_route(self) -> None:
        archive = self._zip_archive()
        status, _, payload = self.request(
            "POST",
            "/api/csv/import-archive",
            raw=archive,
            content_type="application/zip",
        )
        self.assertEqual(status, 401)
        self.assertEqual(payload["error"]["code"], "UNAUTHENTICATED")

        status, headers, payload = self.request(
            "GET", "/api/csv/import-archive", token="admin-token"
        )
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "POST")
        self.assertEqual(payload["error"]["code"], "METHOD_NOT_ALLOWED")

        status, _, payload = self.request(
            "POST",
            "/api/admin/import_csv_archive",
            {
                "archive": base64.b64encode(archive).decode("ascii"),
                "mode": "fail_existing",
            },
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["mode"], "fail_existing")
        self.assertEqual(self.backend.admin.last_csv_archive, archive)
        self.assertEqual(
            payload["data"]["files"][0]["result"]["dataset"], "colleges"
        )

        status, headers, _ = self.request(
            "POST", "/api/csv/export/colleges", {}, token="admin-token"
        )
        self.assertEqual(status, 405)
        self.assertEqual(headers.get("Allow"), "GET")

    def test_csv_generic_json_routes(self) -> None:
        status, _, payload = self.request(
            "POST", "/api/admin/list_csv_datasets", {}, token="admin-token"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"][0]["name"], "colleges")

        status, _, payload = self.request(
            "POST",
            "/api/admin/export_csv",
            {"dataset": "colleges"},
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["data"]["content"].startswith("\ufeff"))

        status, _, payload = self.request(
            "POST",
            "/api/admin/import_csv",
            {
                "dataset": "colleges",
                "content": "college_code,college_name\nCS,Computer\n",
            },
            token="admin-token",
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["data"]["dataset"], "colleges")


if __name__ == "__main__":
    unittest.main()
