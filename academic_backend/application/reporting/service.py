"""报表应用服务。"""

from __future__ import annotations

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.query_services.reporting_queries import (
    ReportingQueryService,
)
from academic_backend.infrastructure.security.rbac import Authorizer, PermissionCode
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.reporting import (
    CourseEnrollmentSummaryDTO,
    CourseSaturationDTO,
    EnrollmentReportRowDTO,
    RoomUtilizationDTO,
    RoomUtilizationReportRequest,
    SemesterReportRequest,
    TeacherOfferingReportDTO,
    TeacherReportRequest,
    TeacherWorkloadDTO,
    TopCoursesRequest,
)
from academic_backend.interfaces.errors import ValidationError


class ReportingService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        config: AppConfig,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._config = config

    def _authorize(self, token: str) -> None:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.REPORTING_VIEW)

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    def enrollment_report(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[EnrollmentReportRowDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).enrollment_report(request)

    def course_saturation(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[CourseSaturationDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).course_saturation_report(request)

    def teacher_teaching_report(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherOfferingReportDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).teacher_offering_report(request)

    def teacher_workload(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherWorkloadDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).teacher_workload_report(request)

    def room_utilization(
        self, token: str, request: RoomUtilizationReportRequest
    ) -> PageResult[RoomUtilizationDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).room_utilization_report(request)

    def top_courses(
        self, token: str, request: TopCoursesRequest
    ) -> list[CourseEnrollmentSummaryDTO]:
        self._authorize(token)
        with self._uow.read() as uow:
            return ReportingQueryService(uow).top_courses(request)
