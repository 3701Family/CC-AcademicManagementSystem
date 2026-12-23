"""教师门面。"""

from __future__ import annotations

from academic_backend.application.teacher.service import TeacherService
from academic_backend.interfaces.dto.academic import (
    EnterGradesRequest,
    GradeChangeRequest,
    RosterQueryRequest,
    RosterStudentDTO,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.reporting import OfferingGradeStatisticsDTO
from academic_backend.interfaces.dto.teaching import OfferingDTO, OfferingQueryRequest
from academic_backend.interfaces.dto.timetable import TimetableEntryDTO, TimetableQueryRequest


class TeacherFacade:
    def __init__(self, service: TeacherService) -> None:
        self._service = service

    def list_offerings(
        self, token: str, request: OfferingQueryRequest
    ) -> PageResult[OfferingDTO]:
        return self._service.list_offerings(token, request)

    def roster(self, token: str, request: RosterQueryRequest) -> PageResult[RosterStudentDTO]:
        return self._service.roster(token, request)

    def enter_grades(self, token: str, request: EnterGradesRequest) -> OperationResult:
        return self._service.enter_grades(token, request)

    def submit_grades(self, token: str, request: SubmitGradesRequest) -> OperationResult:
        return self._service.submit_grades(token, request)

    def request_grade_change(
        self, token: str, request: GradeChangeRequest
    ) -> OperationResult:
        return self._service.request_grade_change(token, request)

    def timetable(
        self, token: str, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        return self._service.timetable(token, request)

    def grade_statistics(
        self, token: str, offering_id: int
    ) -> OfferingGradeStatisticsDTO:
        return self._service.grade_statistics(token, offering_id)
