"""只读查询服务。"""

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.query_services.identity_queries import IdentityQueryService

__all__ = ["BaseQueryService", "IdentityQueryService"]
