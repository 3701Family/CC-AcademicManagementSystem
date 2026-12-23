"""只读查询服务。"""

from academic_backend.infrastructure.query_services.academic_queries import AcademicQueryService
from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.query_services.csv_queries import (
    CsvLookups,
    CsvTransferQueryService,
)
from academic_backend.infrastructure.query_services.identity_queries import IdentityQueryService
from academic_backend.infrastructure.query_services.organization_queries import (
    OrganizationQueryService,
)
from academic_backend.infrastructure.query_services.reporting_queries import (
    ReportingQueryService,
)
from academic_backend.infrastructure.query_services.system_queries import SystemQueryService
from academic_backend.infrastructure.query_services.teaching_queries import TeachingQueryService
from academic_backend.infrastructure.query_services.timetable_queries import (
    TimetableQueryService,
)

__all__ = [
    "AcademicQueryService",
    "BaseQueryService",
    "CsvLookups",
    "CsvTransferQueryService",
    "IdentityQueryService",
    "OrganizationQueryService",
    "ReportingQueryService",
    "SystemQueryService",
    "TeachingQueryService",
    "TimetableQueryService",
]
