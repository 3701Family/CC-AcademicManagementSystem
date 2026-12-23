"""报表门面。"""

from __future__ import annotations

from academic_backend.application.reporting.service import ReportingService
from academic_backend.interfaces.dto.common import PageResult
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


class ReportingFacade:
    def __init__(self, service: ReportingService) -> None:
        self._service = service

    def enrollment_report(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[EnrollmentReportRowDTO]:
        return self._service.enrollment_report(token, request)

    def course_saturation(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[CourseSaturationDTO]:
        return self._service.course_saturation(token, request)

    def teacher_teaching_report(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherOfferingReportDTO]:
        return self._service.teacher_teaching_report(token, request)

    def teacher_workload(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherWorkloadDTO]:
        return self._service.teacher_workload(token, request)

    def room_utilization(
        self, token: str, request: RoomUtilizationReportRequest
    ) -> PageResult[RoomUtilizationDTO]:
        return self._service.room_utilization(token, request)

    def top_courses(
        self, token: str, request: TopCoursesRequest
    ) -> list[CourseEnrollmentSummaryDTO]:
        return self._service.top_courses(token, request)

    def export_report(
        self, token: str, request: ReportExportRequest
    ) -> ExportResultDTO:
        return self._service.export_report(token, request)
