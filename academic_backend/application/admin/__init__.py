"""管理员应用服务。"""

from academic_backend.application.admin.academic_service import AcademicAdminService
from academic_backend.application.admin.csv_service import CsvTransferService
from academic_backend.application.admin.organization_service import OrganizationAdminService
from academic_backend.application.admin.service import AdminService
from academic_backend.application.admin.teaching_service import TeachingAdminService

__all__ = [
    "AcademicAdminService",
    "AdminService",
    "CsvTransferService",
    "OrganizationAdminService",
    "TeachingAdminService",
]
