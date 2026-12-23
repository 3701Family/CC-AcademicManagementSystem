"""接口门面。"""

from academic_backend.interfaces.facade.admin import AdminFacade
from academic_backend.interfaces.facade.auth import AuthFacade
from academic_backend.interfaces.facade.counselor import CounselorFacade
from academic_backend.interfaces.facade.reporting import ReportingFacade
from academic_backend.interfaces.facade.student import StudentFacade
from academic_backend.interfaces.facade.system import SystemFacade
from academic_backend.interfaces.facade.teacher import TeacherFacade

__all__ = [
    "AdminFacade",
    "AuthFacade",
    "CounselorFacade",
    "ReportingFacade",
    "StudentFacade",
    "SystemFacade",
    "TeacherFacade",
]
