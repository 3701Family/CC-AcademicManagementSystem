"""学生门面。"""

from __future__ import annotations

from academic_backend.application.ai.service import AiSummaryService
from academic_backend.application.classroom.service import ClassroomReservationService
from academic_backend.application.student.service import StudentService
from academic_backend.interfaces.dto.academic import (
    DropRequest,
    EnrollRequest,
    EnrollmentDetailDTO,
    EvaluationRequest,
    StudentCourseQueryRequest,
    StudentGradeDTO,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.ai import AiSummaryDTO, StudentAiSummaryRequest
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomAvailabilityDTO,
    ClassroomAvailabilityRequest,
    ClassroomReservationApplyRequest,
    ClassroomReservationCancelRequest,
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
)
from academic_backend.interfaces.dto.organization import StudentProfileDTO
from academic_backend.interfaces.dto.teaching import OfferingDTO
from academic_backend.interfaces.dto.timetable import (
    StudentAffiliationDTO,
    TimetableEntryDTO,
    TimetableQueryRequest,
)


class StudentFacade:
    def __init__(
        self,
        service: StudentService,
        ai_summary_service: AiSummaryService,
        classroom_reservation_service: ClassroomReservationService,
    ) -> None:
        self._service = service
        self._ai = ai_summary_service
        self._reservations = classroom_reservation_service

    def profile(self, token: str) -> StudentProfileDTO:
        return self._service.profile(token)

    def available_courses(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[OfferingDTO]:
        return self._service.available_courses(token, request)

    def selected_courses(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[EnrollmentDetailDTO]:
        return self._service.selected_courses(token, request)

    def enroll(self, token: str, request: EnrollRequest) -> OperationResult:
        return self._service.enroll(token, request)

    def drop(self, token: str, request: DropRequest) -> OperationResult:
        return self._service.drop(token, request)

    def grades(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[StudentGradeDTO]:
        return self._service.grades(token, request)

    def evaluate(self, token: str, request: EvaluationRequest) -> OperationResult:
        return self._service.evaluate(token, request)

    def timetable(
        self, token: str, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        return self._service.timetable(token, request)

    def affiliation(self, token: str) -> StudentAffiliationDTO:
        return self._service.affiliation(token)

    # -------------------------------------------------------------- AI / 教室
    def ai_summary(
        self, token: str, request: StudentAiSummaryRequest
    ) -> AiSummaryDTO:
        return self._ai.summarize_student(token, request)

    def available_classrooms(
        self, token: str, request: ClassroomAvailabilityRequest
    ) -> list[ClassroomAvailabilityDTO]:
        return self._reservations.available_classrooms(
            token, request, applicant_role="student"
        )

    def apply_classroom_reservation(
        self, token: str, request: ClassroomReservationApplyRequest
    ) -> OperationResult:
        return self._reservations.apply(
            token, request, applicant_role="student"
        )

    def list_my_classroom_reservations(
        self, token: str, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        return self._reservations.list_my_reservations(
            token, request, applicant_role="student"
        )

    def cancel_classroom_reservation(
        self, token: str, request: ClassroomReservationCancelRequest
    ) -> OperationResult:
        return self._reservations.cancel(
            token, request, applicant_role="student"
        )
