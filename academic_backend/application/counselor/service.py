"""辅导员应用服务：负责班级跟踪、统计、预警与奖学金候选。"""

from __future__ import annotations

from academic_backend.application.auth.service import AuthService
from academic_backend.application.reporting.thresholds import RuleThresholdProvider
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.query_services.organization_queries import (
    OrganizationQueryService,
)
from academic_backend.infrastructure.query_services.reporting_queries import (
    ReportingQueryService,
)
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.organization import (
    ClassGroupDTO,
    ClassQueryRequest,
    StudentDTO,
    StudentQueryRequest,
)
from academic_backend.interfaces.dto.reporting import (
    ClassGradeStatisticsDTO,
    ClassReportDTO,
    ClassReportRequest,
    ClassStatisticsRequest,
    ClassWarningRequest,
    ScholarshipCandidateDTO,
    ScholarshipCandidateRequest,
    WarningStudentDTO,
)
from academic_backend.interfaces.errors import (
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)


class CounselorService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        config: AppConfig,
        threshold_provider: RuleThresholdProvider,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._config = config
        self._thresholds = threshold_provider

    def _principal(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.COUNSELOR_SELF)
        return principal

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    @staticmethod
    def _counselor(uow, principal: AuthPrincipal):
        counselor = OrganizationRepository(uow).get_counselor_by_person(principal.person_id)
        if counselor is None:
            raise NotFoundError("当前账号未关联辅导员档案")
        return counselor

    @staticmethod
    def _require_class(uow, counselor_id: int, class_id: int) -> None:
        if OrganizationRepository(uow).get_class(class_id) is None:
            raise NotFoundError("班级不存在", {"class_id": class_id})
        if not OrganizationRepository(uow).is_class_assigned_to_counselor(
            class_id, counselor_id
        ):
            raise PermissionDeniedError("只能查看本人负责的班级")

    def list_classes(
        self, token: str, request: ClassQueryRequest
    ) -> PageResult[ClassGroupDTO]:
        principal = self._principal(token)
        self._page(request.page)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            return OrganizationQueryService(uow).list_classes(
                request, counselor_id=counselor.counselor_id
            )

    def list_class_students(
        self, token: str, class_id: int, page: PageRequest
    ) -> PageResult[StudentDTO]:
        principal = self._principal(token)
        self._page(page)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            self._require_class(uow, counselor.counselor_id, class_id)
            return OrganizationQueryService(uow).list_students(
                StudentQueryRequest(page=page, class_id=class_id, status="active")
            )

    def class_grade_statistics(
        self, token: str, request: ClassStatisticsRequest
    ) -> ClassGradeStatisticsDTO:
        principal = self._principal(token)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            self._require_class(uow, counselor.counselor_id, request.class_id)
            thresholds = self._thresholds.resolve(uow)
            return ReportingQueryService(uow).class_grade_statistics(
                request.class_id, request.semester_id, thresholds
            )

    def warning_students(
        self, token: str, request: ClassWarningRequest
    ) -> PageResult[WarningStudentDTO]:
        principal = self._principal(token)
        self._page(request.page)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            self._require_class(uow, counselor.counselor_id, request.class_id)
            thresholds = self._thresholds.resolve(uow)
            return ReportingQueryService(uow).warning_students(
                request.class_id, request.semester_id, thresholds, request.page
            )

    def scholarship_candidates(
        self, token: str, request: ScholarshipCandidateRequest
    ) -> PageResult[ScholarshipCandidateDTO]:
        principal = self._principal(token)
        self._page(request.page)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            self._require_class(uow, counselor.counselor_id, request.class_id)
            thresholds = self._thresholds.resolve(uow)
            return ReportingQueryService(uow).scholarship_candidates(
                request.class_id, request.semester_id, thresholds, request.page
            )

    def class_report(self, token: str, request: ClassReportRequest) -> ClassReportDTO:
        principal = self._principal(token)
        with self._uow.read() as uow:
            counselor = self._counselor(uow, principal)
            self._require_class(uow, counselor.counselor_id, request.class_id)
            thresholds = self._thresholds.resolve(uow)
            return ReportingQueryService(uow).class_report(
                request.class_id, request.semester_id, thresholds
            )
