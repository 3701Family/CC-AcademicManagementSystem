"""教师门面。"""

from __future__ import annotations

from academic_backend.application.ai.service import AiSummaryService
from academic_backend.application.classroom.service import ClassroomReservationService
from academic_backend.application.teacher.service import TeacherService
from academic_backend.interfaces.dto.academic import (
    EnterGradesRequest,
    GradeChangeRequest,
    RosterQueryRequest,
    RosterStudentDTO,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.ai import AiSummaryDTO, TeacherAiSummaryRequest
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomAvailabilityDTO,
    ClassroomAvailabilityRequest,
    ClassroomReservationApplyRequest,
    ClassroomReservationCancelRequest,
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
)
from academic_backend.interfaces.dto.reporting import OfferingGradeStatisticsDTO
from academic_backend.interfaces.dto.teaching import OfferingDTO, OfferingQueryRequest
from academic_backend.interfaces.dto.timetable import TimetableEntryDTO, TimetableQueryRequest


class TeacherFacade:
    def __init__(
        self,
        service: TeacherService,
        ai_summary_service: AiSummaryService,
        classroom_reservation_service: ClassroomReservationService,
    ) -> None:
        self._service = service
        self._ai = ai_summary_service
        self._reservations = classroom_reservation_service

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

    # -------------------------------------------------------------- AI / 教室
    def ai_summary(
        self, token: str, request: TeacherAiSummaryRequest
    ) -> AiSummaryDTO:
        return self._ai.summarize_teacher(token, request)

    def available_classrooms(
        self, token: str, request: ClassroomAvailabilityRequest
    ) -> list[ClassroomAvailabilityDTO]:
        return self._reservations.available_classrooms(
            token, request, applicant_role="teacher"
        )

    def apply_classroom_reservation(
        self, token: str, request: ClassroomReservationApplyRequest
    ) -> OperationResult:
        return self._reservations.apply(
            token, request, applicant_role="teacher"
        )

    def list_my_classroom_reservations(
        self, token: str, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        return self._reservations.list_my_reservations(
            token, request, applicant_role="teacher"
        )

    def cancel_classroom_reservation(
        self, token: str, request: ClassroomReservationCancelRequest
    ) -> OperationResult:
        return self._reservations.cancel(
            token, request, applicant_role="teacher"
        )
