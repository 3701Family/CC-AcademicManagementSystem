"""学业管理系统独立 HTTP 网关。"""

from academic_http.errors import HttpRequestError, status_for_app_error
from academic_http.router import FACADE_NAMES, FacadeRouter
from academic_http.server import AcademicHttpServer, build_server

__version__ = "0.1.0"

__all__ = [
    "AcademicHttpServer",
    "FACADE_NAMES",
    "FacadeRouter",
    "HttpRequestError",
    "build_server",
    "status_for_app_error",
]
