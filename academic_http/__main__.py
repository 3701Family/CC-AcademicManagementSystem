"""命令行启动独立 HTTP 网关。"""

from __future__ import annotations

import argparse
import logging
import sys

from academic_backend import create_backend
from academic_backend.interfaces.errors import AppError

from academic_http.router import FacadeRouter
from academic_http.server import build_server

_LOGGER = logging.getLogger("academic_http")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="academic_http",
        description="将学业管理系统 Python Facade 暴露为 HTTP/JSON",
    )
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--max-body-bytes", type=int, default=1024 * 1024)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    try:
        backend = create_backend()
    except (ValueError, AppError) as error:
        print(f"后端初始化失败: {error}", file=sys.stderr)
        return 1

    router = FacadeRouter(backend)
    try:
        server = build_server(
            backend,
            host=args.host,
            port=args.port,
            max_body_bytes=args.max_body_bytes,
            router=router,
        )
    except (OSError, ValueError) as error:
        backend.close()
        print(f"HTTP 服务启动失败: {error}", file=sys.stderr)
        return 1

    host, port = server.server_address[:2]
    print(f"Academic HTTP gateway listening on http://{host}:{port}", flush=True)
    _LOGGER.info("HTTP gateway started on %s:%s", host, port)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        _LOGGER.info("HTTP gateway stopped")
    finally:
        server.server_close()
        backend.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
