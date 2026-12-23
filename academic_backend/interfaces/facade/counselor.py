"""辅导员门面。"""

from __future__ import annotations

from academic_backend.application.counselor.service import CounselorService
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.organization import (
    ClassGroupDTO,
    ClassQueryRequest,
    StudentDTO,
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


class CounselorFacade:
    def __init__(self, service: CounselorService) -> None:
        self._service = service

    def list_classes(
        self, token: str, request: ClassQueryRequest
    ) -> PageResult[ClassGroupDTO]:
        return self._service.list_classes(token, request)

    def list_class_students(
        self, token: str, class_id: int, page: PageRequest
    ) -> PageResult[StudentDTO]:
        return self._service.list_class_students(token, class_id, page)

    def class_grade_statistics(
        self, token: str, request: ClassStatisticsRequest
    ) -> ClassGradeStatisticsDTO:
        return self._service.class_grade_statistics(token, request)

    def warning_students(
        self, token: str, request: ClassWarningRequest
    ) -> PageResult[WarningStudentDTO]:
        return self._service.warning_students(token, request)

    def scholarship_candidates(
        self, token: str, request: ScholarshipCandidateRequest
    ) -> PageResult[ScholarshipCandidateDTO]:
        return self._service.scholarship_candidates(token, request)

    def class_report(self, token: str, request: ClassReportRequest) -> ClassReportDTO:
        return self._service.class_report(token, request)
