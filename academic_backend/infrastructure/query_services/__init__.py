"""只读查询服务。"""

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.query_services.identity_queries import IdentityQueryService
from academic_backend.infrastructure.query_services.organization_queries import (
    OrganizationQueryService,
)
from academic_backend.infrastructure.query_services.teaching_queries import TeachingQueryService

__all__ = [
    "BaseQueryService",
    "IdentityQueryService",
    "OrganizationQueryService",
    "TeachingQueryService",
]
