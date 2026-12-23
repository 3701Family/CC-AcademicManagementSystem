"""报表应用服务。"""

from __future__ import annotations

import json

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.export import ExportService
from academic_backend.infrastructure.query_services.reporting_queries import (
    ReportingQueryService,
)
from academic_backend.infrastructure.repositories.system import SystemRepository
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.reporting import (
    CourseEnrollmentSummaryDTO,
    CourseSaturationDTO,
    EnrollmentReportRowDTO,
    ExportResultDTO,
    ReportExportRequest,
    RoomUtilizationDTO,
    RoomUtilizationReportRequest,
    SemesterReportRequest,
    TeacherOfferingReportDTO,
    TeacherReportRequest,
    TeacherWorkloadDTO,
    TopCoursesRequest,
)
from academic_backend.interfaces.dto.serialize import to_primitive
from academic_backend.interfaces.errors import ServiceUnavailableError, ValidationError

_REPORT_COLUMNS: dict[str, tuple[str, ...]] = {
    "enrollment": (
        "offering_id",
        "semester_id",
        "semester_code",
        "course_id",
        "course_code",
        "course_name",
        "section_no",
        "college_id",
        "college_name",
        "capacity",
        "enrolled_count",
        "dropped_count",
        "saturation_rate",
        "status",
    ),
    "course_saturation": (
        "offering_id",
        "semester_id",
        "semester_code",
        "course_id",
        "course_code",
        "course_name",
        "section_no",
        "college_id",
        "college_name",
        "capacity",
        "enrolled_count",
        "saturation_rate",
        "primary_teacher_name",
        "status",
    ),
    "teacher_teaching": (
        "teacher_id",
        "employee_no",
        "teacher_name",
        "offering_id",
        "semester_id",
        "semester_code",
        "course_id",
        "course_code",
        "course_name",
        "section_no",
        "teaching_role",
        "workload_hours",
        "enrolled_count",
        "capacity",
        "schedule_count",
        "offering_status",
    ),
    "teacher_workload": (
        "teacher_id",
        "employee_no",
        "teacher_name",
        "offering_count",
        "total_workload_hours",
        "total_enrolled_count",
    ),
    "room_utilization": (
        "classroom_id",
        "building",
        "room_number",
        "capacity",
        "room_type",
        "status",
        "offering_count",
        "scheduled_weekly_periods",
        "available_weekly_slots",
        "utilization_rate",
    ),
    "top_courses": (
        "course_id",
        "course_code",
        "course_name",
        "college_id",
        "college_name",
        "offering_count",
        "total_capacity",
        "total_enrolled",
        "saturation_rate",
    ),
}


class ReportingService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        config: AppConfig,
        audit_service: AuditService | None = None,
        export_service: ExportService | None = None,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._config = config
        self._audit = audit_service or AuditService()
        self._export = export_service or ExportService(config.export_dir)

    def _authorize(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.REPORTING_VIEW)
        return principal

    def _authorize_export(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.REPORTING_VIEW)
        Authorizer.require(principal, PermissionCode.REPORTING_EXPORT)
        return principal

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

    # ---------------------------------------------------------------- export
    def export_report(self, token: str, request: ReportExportRequest) -> ExportResultDTO:
        principal = self._authorize_export(token)
        report_type = request.report_type.strip().lower()
        if report_type not in _REPORT_COLUMNS:
            raise ValidationError("不支持的导出报表类型")
        if request.limit < 1 or request.limit > 100:
            raise ValidationError("limit 必须在 1-100 之间")
        columns = _REPORT_COLUMNS[report_type]
        page = PageRequest(1, 10000)
        with self._uow.read() as uow:
            query = ReportingQueryService(uow)
            if report_type == "enrollment":
                items = query.enrollment_report(
                    SemesterReportRequest(
                        semester_id=request.semester_id,
                        college_id=request.college_id,
                        page=page,
                    )
                ).items
            elif report_type == "course_saturation":
                items = query.course_saturation_report(
                    SemesterReportRequest(
                        semester_id=request.semester_id,
                        college_id=request.college_id,
                        page=page,
                    )
                ).items
            elif report_type == "teacher_teaching":
                items = query.teacher_offering_report(
                    TeacherReportRequest(
                        semester_id=request.semester_id,
                        college_id=request.college_id,
                        teacher_id=request.teacher_id,
                        page=page,
                    )
                ).items
            elif report_type == "teacher_workload":
                items = query.teacher_workload_report(
                    TeacherReportRequest(
                        semester_id=request.semester_id,
                        college_id=request.college_id,
                        teacher_id=request.teacher_id,
                        page=page,
                    )
                ).items
            elif report_type == "room_utilization":
                items = query.room_utilization_report(
                    RoomUtilizationReportRequest(
                        semester_id=request.semester_id,
                        building=request.building,
                        page=page,
                    )
                ).items
            else:
                items = query.top_courses(
                    TopCoursesRequest(
                        semester_id=request.semester_id,
                        limit=request.limit,
                        college_id=request.college_id,
                    )
                )
        rows = [to_primitive(item) for item in items]
        params = {
            "semester_id": request.semester_id,
            "college_id": request.college_id,
            "teacher_id": request.teacher_id,
            "building": request.building,
            "limit": request.limit,
        }
        failure: ServiceUnavailableError | None = None
        result: ExportResultDTO | None = None
        with self._uow.write() as uow:
            repository = SystemRepository(uow)
            task_id = repository.insert_export_task(
                report_type,
                json.dumps(params, ensure_ascii=False, sort_keys=True),
                principal.account_id,
            )
            try:
                path, row_count = self._export.write_csv(report_type, columns, rows)
            except ServiceUnavailableError as error:
                repository.complete_export_task(task_id, "failed", None, "export failed")
                self._audit.record(
                    uow,
                    action="reporting.export",
                    result="failed",
                    actor=principal,
                    target_type="export_task",
                    target_id=task_id,
                    detail={"report_type": report_type, "reason": "write_failed"},
                )
                failure = error
            else:
                repository.complete_export_task(task_id, "completed", str(path), None)
                self._audit.record(
                    uow,
                    action="reporting.export",
                    actor=principal,
                    target_type="export_task",
                    target_id=task_id,
                    detail={"report_type": report_type, "row_count": row_count},
                )
                result = ExportResultDTO(
                    task_id=task_id,
                    report_type=report_type,
                    file_path=str(path),
                    row_count=row_count,
                    status="completed",
                )
        if failure is not None:
            raise failure
        if result is None:
            raise ServiceUnavailableError("导出未完成")
        return result
