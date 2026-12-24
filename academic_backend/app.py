"""应用装配入口。"""

from __future__ import annotations

from academic_backend.application.admin.academic_service import AcademicAdminService
from academic_backend.application.admin.csv_archive_service import CsvArchiveImportService
from academic_backend.application.admin.csv_service import CsvTransferService
from academic_backend.application.admin.organization_service import OrganizationAdminService
from academic_backend.application.admin.service import AdminService
from academic_backend.application.admin.teaching_service import TeachingAdminService
from academic_backend.application.ai.service import AiSummaryService
from academic_backend.application.auth.service import AuthService
from academic_backend.application.class_assignment.service import (
    ClassCourseAssignmentService,
)
from academic_backend.application.classroom.service import ClassroomReservationService
from academic_backend.application.counselor.service import CounselorService
from academic_backend.application.reporting.service import ReportingService
from academic_backend.application.reporting.thresholds import RuleThresholdProvider
from academic_backend.application.student.service import StudentService
from academic_backend.application.system.service import SystemService
from academic_backend.application.teacher.service import TeacherService
from academic_backend.bootstrap import DatabaseInitializer
from academic_backend.config.logging import configure_logging
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.backup import BackupService
from academic_backend.infrastructure.db_adapter.client import DbHealth, WkgDbClient
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.infrastructure.security.session import AuthSessionStore
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.facade.admin import AdminFacade
from academic_backend.interfaces.facade.auth import AuthFacade
from academic_backend.interfaces.facade.counselor import CounselorFacade
from academic_backend.interfaces.facade.reporting import ReportingFacade
from academic_backend.interfaces.facade.student import StudentFacade
from academic_backend.interfaces.facade.system import SystemFacade
from academic_backend.interfaces.facade.teacher import TeacherFacade
from academic_backend.interfaces.errors import AppError
from academic_wkgdb import EmbeddedWkgDb


class AcademicBackend:
    """总门面与运行期依赖装配。

    前端只需持有本对象，通过 ``auth/student/teacher/admin/counselor/reporting/system``
    分门面调用用例；不直接接触数据库、HTTP 或 Repository。
    """

    def __init__(self, config: AppConfig | None = None) -> None:
        self.config = config or AppConfig.from_env()
        self.config.validate()
        configure_logging(self.config.log_level)
        self._db = WkgDbClient(self.config)
        self._uow = UnitOfWorkFactory(self._db)
        self._sessions = AuthSessionStore(self.config.session_ttl_seconds)
        self._passwords = PasswordHasher()
        self._audit = AuditService()
        self._thresholds = RuleThresholdProvider()

        self._auth_service = AuthService(
            self._uow, self._sessions, self._passwords, self._audit
        )
        self._admin_service = AdminService(
            self._uow,
            self._auth_service,
            self._audit,
            self._passwords,
            self._sessions,
            self.config,
        )
        self._organization_service = OrganizationAdminService(
            self._uow, self._auth_service, self._audit, self.config
        )
        self._teaching_service = TeachingAdminService(
            self._uow, self._auth_service, self._audit, self.config
        )
        self._academic_admin_service = AcademicAdminService(
            self._uow, self._auth_service, self._audit, self.config
        )
        self._student_service = StudentService(
            self._uow, self._auth_service, self._audit, self.config
        )
        self._teacher_service = TeacherService(
            self._uow, self._auth_service, self._audit, self.config, self._thresholds
        )
        self._reporting_service = ReportingService(
            self._uow, self._auth_service, self.config, self._audit
        )
        self._counselor_service = CounselorService(
            self._uow, self._auth_service, self.config, self._thresholds
        )
        self._backup_service = BackupService(
            source_data_dir=self.config.database_data_dir,
            backup_dir=self.config.backup_dir,
            database_reachable=self._database_reachable,
        )
        self._system_service = SystemService(
            uow_factory=self._uow,
            auth_service=self._auth_service,
            audit_service=self._audit,
            config=self.config,
            session_store=self._sessions,
            threshold_provider=self._thresholds,
            backup_service=self._backup_service,
            db=self._db,
        )
        self._csv_service = CsvTransferService(
            self._uow,
            self._auth_service,
            self._audit,
            self._admin_service,
            self._organization_service,
            self._teaching_service,
            self.config,
        )
        self._csv_archive_service = CsvArchiveImportService(
            self._csv_service,
            self._auth_service,
            self._audit,
            self._uow,
        )
        self._ai_summary_service = AiSummaryService(
            self._uow,
            self._auth_service,
            self._audit,
            self.config,
            self._thresholds,
        )
        self._classroom_reservation_service = ClassroomReservationService(
            self._uow,
            self._auth_service,
            self._audit,
            self.config,
        )
        self._class_assignment_service = ClassCourseAssignmentService(
            self._uow,
            self._auth_service,
            self._audit,
            self.config,
        )
        self.auth = AuthFacade(self._auth_service)
        self.admin = AdminFacade(
            self._admin_service,
            self._organization_service,
            self._teaching_service,
            self._academic_admin_service,
            self._reporting_service,
            self._csv_service,
            self._csv_archive_service,
            self._classroom_reservation_service,
            self._class_assignment_service,
        )
        self.student = StudentFacade(
            self._student_service,
            self._ai_summary_service,
            self._classroom_reservation_service,
        )
        self.teacher = TeacherFacade(
            self._teacher_service,
            self._ai_summary_service,
            self._classroom_reservation_service,
        )
        self.counselor = CounselorFacade(
            self._counselor_service,
            self._ai_summary_service,
            self._classroom_reservation_service,
        )
        self.reporting = ReportingFacade(self._reporting_service)
        self.system = SystemFacade(self._system_service)

        self._embedded_wkgdb = EmbeddedWkgDb(self.config)
        try:
            self._embedded_wkgdb.ensure_started()
        except Exception:
            self._db.close()
            raise

    @property
    def embedded_database(self) -> EmbeddedWkgDb:
        """内嵌 WKGDB 进程管理器，供本进程启动/停止实例使用。"""
        return self._embedded_wkgdb

    def initialize_database(
        self,
        *,
        admin_username: str | None = None,
        admin_password: str | None = None,
        admin_full_name: str = "系统管理员",
    ) -> int | None:
        return DatabaseInitializer(self._db, self._passwords).initialize(
            admin_username=admin_username,
            admin_password=admin_password,
            admin_full_name=admin_full_name,
        )

    def health(self) -> DbHealth:
        return self._db.health()

    def _database_reachable(self) -> bool:
        try:
            self._db.health()
            return True
        except AppError:
            return False

    def close(self) -> None:
        try:
            self._db.close()
        finally:
            self._embedded_wkgdb.stop()

    def __enter__(self) -> "AcademicBackend":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


def create_backend(config: AppConfig | None = None) -> AcademicBackend:
    return AcademicBackend(config)
