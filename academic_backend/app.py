"""应用装配入口。"""

from __future__ import annotations

from academic_backend.application.admin.organization_service import OrganizationAdminService
from academic_backend.application.admin.service import AdminService
from academic_backend.application.admin.teaching_service import TeachingAdminService
from academic_backend.application.auth.service import AuthService
from academic_backend.bootstrap import DatabaseInitializer
from academic_backend.config.logging import configure_logging
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.db_adapter.client import DbHealth, WkgDbClient
from academic_backend.infrastructure.security.password import PasswordHasher
from academic_backend.infrastructure.security.session import AuthSessionStore
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.facade.admin import AdminFacade
from academic_backend.interfaces.facade.auth import AuthFacade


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
        self.auth = AuthFacade(self._auth_service)
        self.admin = AdminFacade(
            self._admin_service, self._organization_service, self._teaching_service
        )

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

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> "AcademicBackend":
        return self

    def __exit__(self, exc_type, exc, traceback) -> None:
        self.close()


def create_backend(config: AppConfig | None = None) -> AcademicBackend:
    return AcademicBackend(config)
