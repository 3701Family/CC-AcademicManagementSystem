"""独立的 HTTP 传输层：把 Facade 调用暴露为 JSON over HTTP。"""

from __future__ import annotations

import json
import logging
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Mapping
from urllib.parse import parse_qs, urlsplit

from academic_backend.interfaces.errors import (
    AppError,
    InternalError,
    NotFoundError,
    ValidationError,
)
from academic_backend.interfaces.dto.serialize import to_primitive

from academic_http.errors import HttpRequestError, status_for_app_error
from academic_http.router import FacadeRouter

_LOGGER = logging.getLogger("academic_http")


class AcademicHttpServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(
        self,
        server_address: tuple[str, int],
        backend: Any,
        router: FacadeRouter,
        max_body_bytes: int = 1024 * 1024,
    ) -> None:
        if max_body_bytes <= 0:
            raise ValueError("max_body_bytes 必须大于 0")
        super().__init__(server_address, AcademicHttpRequestHandler)
        self.backend = backend
        self.router = router
        self.max_body_bytes = max_body_bytes


class AcademicHttpRequestHandler(BaseHTTPRequestHandler):
    server_version = "AcademicHttp/0.1"
    protocol_version = "HTTP/1.1"

    # --------------------------------------------------------------- dispatch
    def do_GET(self) -> None:
        try:
            path = self._path()
            if path == "/health":
                self._handle_health()
                return
            if path == "/api/routes":
                self._send_success(self.server.router.catalog())
                return
            csv_route = self._csv_route(path)
            if csv_route is not None:
                action, dataset = csv_route
                if action == "datasets":
                    self._handle_csv_datasets()
                    return
                if action == "export" and dataset is not None:
                    self._handle_csv_export(dataset)
                    return
            self._handle_unsupported("GET")
        except HttpRequestError as error:
            self._send_http_error(error)
        except AppError as error:
            self._send_app_error(error)
        except Exception:
            _LOGGER.exception("unhandled HTTP GET error")
            self._send_internal_error()

    def do_POST(self) -> None:
        try:
            path = self._path()
            if path in ("/health", "/api/routes"):
                self._discard_body()
                self.close_connection = True
                self._send_http_error(
                    HttpRequestError(405, "METHOD_NOT_ALLOWED", "method not allowed", {"Allow": "GET"})
                )
                return
            csv_route = self._csv_route(path)
            if csv_route is not None:
                action, dataset = csv_route
                if action == "import" and dataset is not None:
                    self._handle_csv_import(dataset)
                    return
                if action == "import-archive":
                    self._handle_csv_archive_import()
                    return
                self._discard_body()
                self.close_connection = True
                self._send_http_error(
                    HttpRequestError(
                        405,
                        "METHOD_NOT_ALLOWED",
                        "method not allowed",
                        {"Allow": "GET"},
                    )
                )
                return
            route = self._api_route(path)
            if route is None:
                self._discard_body()
                self.close_connection = True
                self._send_http_error(
                    HttpRequestError(404, "ROUTE_NOT_FOUND", "route not found")
                )
                return
            facade_name, method_name = route
            try:
                self.server.router.resolve(facade_name, method_name)
            except NotFoundError:
                self._discard_body()
                self.close_connection = True
                raise HttpRequestError(
                    404, "ROUTE_NOT_FOUND", "route not found"
                ) from None
            except AppError:
                self._discard_body()
                self.close_connection = True
                raise
            body = self._read_json_body()
            token = self._token()
            result = self.server.router.call(facade_name, method_name, body, token)
            self._send_success(result)
        except HttpRequestError as error:
            self._send_http_error(error)
        except AppError as error:
            self._send_app_error(error)
        except Exception:
            _LOGGER.exception("unhandled HTTP POST error")
            self._send_internal_error()

    def do_PUT(self) -> None:
        self._handle_unsupported("PUT")

    def do_DELETE(self) -> None:
        self._handle_unsupported("DELETE")

    def do_PATCH(self) -> None:
        self._handle_unsupported("PATCH")

    def do_OPTIONS(self) -> None:
        try:
            self._discard_body()
            cors = self._cors_headers()
            requested_method = self.headers.get("Access-Control-Request-Method", "")
            if cors and requested_method in {"GET", "POST"}:
                headers = {
                    **cors,
                    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
                    "Access-Control-Allow-Headers": (
                        "Authorization, Content-Type, X-Session-Token"
                    ),
                    "Access-Control-Max-Age": "600",
                    "Content-Length": "0",
                }
                self.send_response(204)
                for name, value in headers.items():
                    self.send_header(name, value)
                self.end_headers()
                return
            self._handle_unsupported("OPTIONS")
        except HttpRequestError as error:
            self._send_http_error(error)
        except Exception:
            _LOGGER.exception("unhandled HTTP OPTIONS error")
            self._send_internal_error()

    # ----------------------------------------------------------------- paths
    def _path(self) -> str:
        path = urlsplit(self.path).path.rstrip("/")
        return path or "/"

    def _query(self) -> dict[str, list[str]]:
        return parse_qs(urlsplit(self.path).query)

    def _cors_headers(self) -> dict[str, str]:
        """Allow the local WebView/dev origin to call the loopback gateway.

        The desktop shell serves local assets from an ephemeral loopback port,
        so its API requests are cross-origin. Only loopback browser origins
        receive CORS permission; non-browser clients do not need these headers.
        """
        origin = self.headers.get("Origin")
        if not origin:
            return {}
        try:
            parsed = urlsplit(origin)
        except ValueError:
            return {}
        if parsed.scheme not in {"http", "https"} or parsed.hostname not in {
            "127.0.0.1",
            "localhost",
            "::1",
        }:
            return {}
        return {
            "Access-Control-Allow-Origin": origin,
            "Vary": "Origin",
        }

    @staticmethod
    def _api_route(path: str) -> tuple[str, str] | None:
        parts = path.strip("/").split("/")
        if len(parts) == 3 and parts[0] == "api" and parts[1] and parts[2]:
            return parts[1], parts[2]
        return None

    @staticmethod
    def _csv_route(path: str) -> tuple[str, str | None] | None:
        parts = path.strip("/").split("/")
        if (
            len(parts) == 3
            and parts[0] == "api"
            and parts[1] == "csv"
            and parts[2] in {"datasets", "import-archive"}
        ):
            return parts[2], None
        if (
            len(parts) == 4
            and parts[0] == "api"
            and parts[1] == "csv"
            and parts[2] in {"export", "import"}
            and parts[3]
        ):
            return parts[2], parts[3]
        return None

    def _handle_unsupported(self, requested: str) -> None:
        try:
            self._discard_body()
            self.close_connection = True
            path = self._path()
            csv_route = self._csv_route(path)
            if path in ("/health", "/api/routes"):
                allow = "GET"
            elif csv_route is not None:
                allow = "POST" if csv_route[0] in {"import", "import-archive"} else "GET"
            else:
                route = self._api_route(path)
                if route is None:
                    self._send_http_error(
                        HttpRequestError(404, "ROUTE_NOT_FOUND", "route not found")
                    )
                    return
                try:
                    self.server.router.resolve(*route)
                except AppError:
                    self._send_http_error(
                        HttpRequestError(404, "ROUTE_NOT_FOUND", "route not found")
                    )
                    return
                allow = "POST"
            self._send_http_error(
                HttpRequestError(
                    405,
                    "METHOD_NOT_ALLOWED",
                    f"method {requested} not allowed",
                    {"Allow": allow},
                )
            )
        except HttpRequestError as error:
            self._send_http_error(error)
        except Exception:
            _LOGGER.exception("unhandled HTTP method error")
            self._send_internal_error()

    # ---------------------------------------------------------------- request
    def _token(self) -> str | None:
        authorization = self.headers.get("Authorization")
        if authorization:
            value = authorization.strip()
            if value.lower().startswith("bearer "):
                token = value[7:].strip()
                if token:
                    return token
        session_token = self.headers.get("X-Session-Token")
        if session_token and session_token.strip():
            return session_token.strip()
        return None

    def _discard_body(self, max_bytes: int = 8 * 1024 * 1024) -> None:
        length_header = self.headers.get("Content-Length")
        if not length_header:
            return
        try:
            remaining = int(length_header)
        except ValueError:
            self.close_connection = True
            return
        if remaining <= 0:
            return
        to_read = min(remaining, max_bytes)
        while to_read > 0:
            chunk = self.rfile.read(min(65536, to_read))
            if not chunk:
                break
            to_read -= len(chunk)
        if remaining > max_bytes:
            self.close_connection = True

    def _read_json_body(self) -> dict[str, Any]:
        length_header = self.headers.get("Content-Length")
        if length_header is None:
            length = 0
        else:
            try:
                length = int(length_header)
            except ValueError:
                self.close_connection = True
                raise ValidationError("Content-Length 不合法") from None
            if length < 0:
                self.close_connection = True
                raise ValidationError("Content-Length 不合法")
        if length > self.server.max_body_bytes:
            self._discard_body()
            self.close_connection = True
            raise HttpRequestError(
                413, "REQUEST_TOO_LARGE", "request body is too large"
            )
        if length == 0:
            return {}

        content_type = self.headers.get("Content-Type", "")
        if not content_type:
            self._discard_body()
            self.close_connection = True
            raise HttpRequestError(
                415, "UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json"
            )
        media_type, _, parameters = content_type.partition(";")
        if media_type.strip().lower() != "application/json":
            self._discard_body()
            self.close_connection = True
            raise HttpRequestError(
                415, "UNSUPPORTED_MEDIA_TYPE", "Content-Type must be application/json"
            )
        for parameter in parameters.split(";"):
            key, separator, value = parameter.strip().partition("=")
            if separator and key.strip().lower() == "charset":
                charset = value.strip().strip('"').lower()
                if charset not in ("utf-8", "utf8"):
                    self._discard_body()
                    self.close_connection = True
                    raise HttpRequestError(
                        415,
                        "UNSUPPORTED_MEDIA_TYPE",
                        "only UTF-8 JSON is supported",
                    )

        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValidationError("请求体不完整")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ValidationError("请求体不是合法的 UTF-8 JSON") from None
        if not isinstance(payload, dict):
            raise ValidationError("请求体必须是 JSON 对象")
        return payload

    def _read_upload_body(
        self,
        *,
        allowed_types: set[str],
        empty_message: str,
        media_error: str,
        charset_error: str,
    ) -> bytes:
        """读取受请求体上限约束的二进制上传体并校验 Content-Type。"""

        length_header = self.headers.get("Content-Length")
        if length_header is None:
            length = 0
        else:
            try:
                length = int(length_header)
            except ValueError:
                self.close_connection = True
                raise ValidationError("Content-Length 不合法") from None
            if length < 0:
                self.close_connection = True
                raise ValidationError("Content-Length 不合法")
        if length > self.server.max_body_bytes:
            self._discard_body()
            self.close_connection = True
            raise HttpRequestError(
                413, "REQUEST_TOO_LARGE", "request body is too large"
            )
        if length == 0:
            raise ValidationError(empty_message)
        content_type = self.headers.get("Content-Type", "")
        media_type, _, parameters = content_type.partition(";")
        if not content_type or media_type.strip().lower() not in allowed_types:
            self._discard_body()
            self.close_connection = True
            raise HttpRequestError(
                415,
                "UNSUPPORTED_MEDIA_TYPE",
                media_error,
            )
        for parameter in parameters.split(";"):
            key, separator, value = parameter.strip().partition("=")
            if separator and key.strip().lower() == "charset":
                charset = value.strip().strip('"').lower()
                if charset not in ("utf-8", "utf8"):
                    self._discard_body()
                    self.close_connection = True
                    raise HttpRequestError(
                        415,
                        "UNSUPPORTED_MEDIA_TYPE",
                        charset_error,
                    )
        raw = self.rfile.read(length)
        if len(raw) != length:
            raise ValidationError("请求体不完整")
        return raw

    def _read_csv_body(self) -> str:
        raw = self._read_upload_body(
            allowed_types={
                "text/csv",
                "application/csv",
                "application/vnd.ms-excel",
                "application/octet-stream",
            },
            empty_message="CSV 请求体为空",
            media_error="Content-Type must be text/csv",
            charset_error="only UTF-8 CSV is supported",
        )
        try:
            return raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise ValidationError("CSV 请求体不是合法的 UTF-8") from None

    def _read_archive_body(self) -> bytes:
        return self._read_upload_body(
            allowed_types={
                "application/zip",
                "application/x-zip-compressed",
                "application/x-zip",
                "application/octet-stream",
            },
            empty_message="压缩包请求体为空",
            media_error="Content-Type must be application/zip",
            charset_error="only UTF-8 charset is supported",
        )

    # ---------------------------------------------------------------- handlers
    def _handle_csv_datasets(self) -> None:
        token = self._token()
        result = self.server.router.call("admin", "list_csv_datasets", {}, token)
        self._send_success(result)

    def _handle_csv_export(self, dataset: str) -> None:
        token = self._token()
        template_value = self._query().get("template", ["0"])[0].strip().lower()
        template = template_value in {"1", "true", "yes", "on"}
        result = self.server.router.call(
            "admin",
            "export_csv",
            {"dataset": dataset, "template": template},
            token,
        )
        payload = to_primitive(result)
        content = payload.get("content")
        file_name = payload.get("file_name") or f"{dataset}.csv"
        if not isinstance(content, str):
            raise InternalError("CSV export response is invalid")
        self._send_csv(content, str(file_name))

    def _handle_csv_import(self, dataset: str) -> None:
        token = self._token()
        content = self._read_csv_body()
        mode = self._query().get("mode", ["skip_existing"])[0]
        result = self.server.router.call(
            "admin",
            "import_csv",
            {"dataset": dataset, "content": content, "mode": mode},
            token,
        )
        self._send_success(result)

    def _handle_csv_archive_import(self) -> None:
        token = self._token()
        archive = self._read_archive_body()
        mode = self._query().get("mode", ["skip_existing"])[0]
        result = self.server.router.call(
            "admin",
            "import_csv_archive",
            {"archive": archive, "mode": mode},
            token,
        )
        self._send_success(result)

    def _handle_health(self) -> None:
        health = self.server.backend.health()
        self._send_success(
            {
                "status": health.status,
                "protocol_version": health.protocol_version,
                "recovery_status": health.recovery_status,
                "limits": dict(health.limits),
                "capabilities": dict(health.capabilities),
            }
        )

    # ---------------------------------------------------------------- response
    def _send_success(self, result: Any) -> None:
        self._send_json(200, {"ok": True, "data": to_primitive(result)})

    def _send_app_error(self, error: AppError) -> None:
        self._send_json(
            status_for_app_error(error), {"ok": False, "error": error.to_dict()}
        )

    def _send_http_error(self, error: HttpRequestError) -> None:
        self._send_json(
            error.status, {"ok": False, "error": error.to_dict()}, error.headers
        )

    def _send_internal_error(self) -> None:
        self._send_json(
            500,
            {
                "ok": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "internal error",
                    "details": {},
                },
            },
        )

    def _send_json(
        self,
        status: int,
        payload: Mapping[str, Any],
        headers: Mapping[str, str] | None = None,
    ) -> None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        response_headers = {**self._cors_headers(), **(headers or {})}
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if self.close_connection:
            self.send_header("Connection", "close")
        for name, value in response_headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _send_csv(self, content: str, file_name: str) -> None:
        data = content.encode("utf-8")
        headers = self._cors_headers()
        if headers:
            headers["Access-Control-Expose-Headers"] = "Content-Disposition"
        headers["Content-Disposition"] = f'attachment; filename="{file_name}"'
        headers["Cache-Control"] = "no-store"
        self.send_response(200)
        self.send_header("Content-Type", "text/csv; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        if self.close_connection:
            self.send_header("Connection", "close")
        for name, value in headers.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args: Any) -> None:
        _LOGGER.debug("http %s - %s", self.address_string(), format % args)


def build_server(
    backend: Any,
    *,
    host: str = "127.0.0.1",
    port: int = 8080,
    max_body_bytes: int = 1024 * 1024,
    router: FacadeRouter | None = None,
) -> AcademicHttpServer:
    return AcademicHttpServer(
        (host, port),
        backend,
        router or FacadeRouter(backend),
        max_body_bytes=max_body_bytes,
    )
