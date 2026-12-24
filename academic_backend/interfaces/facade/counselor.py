"""辅导员门面。"""

from __future__ import annotations

from academic_backend.application.ai.service import AiSummaryService
from academic_backend.application.classroom.service import ClassroomReservationService
from academic_backend.application.counselor.service import CounselorService
from academic_backend.interfaces.dto.ai import AiSummaryDTO, CounselorAiSummaryRequest
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomAvailabilityDTO,
    ClassroomAvailabilityRequest,
    ClassroomReservationApplyRequest,
    ClassroomReservationCancelRequest,
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
)
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.common import OperationResult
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
    def __init__(
        self,
        service: CounselorService,
        ai_summary_service: AiSummaryService,
        classroom_reservation_service: ClassroomReservationService,
    ) -> None:
        self._service = service
        self._ai = ai_summary_service
        self._reservations = classroom_reservation_service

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

    # -------------------------------------------------------------- AI / 教室
    def ai_summary(
        self, token: str, request: CounselorAiSummaryRequest
    ) -> AiSummaryDTO:
        return self._ai.summarize_counselor(token, request)

    def available_classrooms(
        self, token: str, request: ClassroomAvailabilityRequest
    ) -> list[ClassroomAvailabilityDTO]:
        return self._reservations.available_classrooms(
            token, request, applicant_role="counselor"
        )

    def apply_classroom_reservation(
        self, token: str, request: ClassroomReservationApplyRequest
    ) -> OperationResult:
        return self._reservations.apply(
            token, request, applicant_role="counselor"
        )

    def list_my_classroom_reservations(
        self, token: str, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        return self._reservations.list_my_reservations(
            token, request, applicant_role="counselor"
        )

    def cancel_classroom_reservation(
        self, token: str, request: ClassroomReservationCancelRequest
    ) -> OperationResult:
        return self._reservations.cancel(
            token, request, applicant_role="counselor"
        )
