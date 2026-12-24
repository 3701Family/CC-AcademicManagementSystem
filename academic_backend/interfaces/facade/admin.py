"""管理员门面。"""

from __future__ import annotations

from academic_backend.application.admin.academic_service import AcademicAdminService
from academic_backend.application.admin.csv_archive_service import CsvArchiveImportService
from academic_backend.application.admin.csv_service import CsvTransferService
from academic_backend.application.admin.organization_service import OrganizationAdminService
from academic_backend.application.admin.service import AdminService
from academic_backend.application.admin.teaching_service import TeachingAdminService
from academic_backend.application.class_assignment.service import (
    ClassCourseAssignmentService,
)
from academic_backend.application.classroom.service import ClassroomReservationService
from academic_backend.application.reporting.service import ReportingService
from academic_backend.interfaces.dto.academic import (
    GradeChangeDTO,
    GradeChangeQueryRequest,
    GradeChangeReviewRequest,
    OfferingGradeActionRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.dto.class_assignment import (
    ClassCourseAssignmentDTO,
    ClassCourseAssignmentQueryRequest,
    ClassCourseAssignmentRequest,
    ClassCourseAssignmentResultDTO,
)
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
    ClassroomReservationReviewRequest,
)
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveImportRequest,
    CsvArchiveImportResultDTO,
    CsvDatasetDTO,
    CsvExportDTO,
    CsvExportRequest,
    CsvImportRequest,
    CsvImportResultDTO,
)
from academic_backend.interfaces.dto.identity import (
    AccountAccessDTO,
    AccountQueryRequest,
    AccountStatusRequest,
    AuditLogDTO,
    AuditQueryRequest,
    CreateAccountRequest,
    CreatePersonRequest,
    CreateRoleRequest,
    GrantPermissionRequest,
    GrantRoleRequest,
    PermissionDTO,
    PersonDTO,
    PersonQueryRequest,
    RegistrationQueryRequest,
    RegistrationRequestDTO,
    RegistrationReviewRequest,
    ResetPasswordRequest,
    RoleDTO,
    RoleRequestDTO,
    RoleRequestQueryRequest,
    RoleRequestReviewRequest,
    UpdatePersonRequest,
)
from academic_backend.interfaces.dto.organization import (
    AssignCounselorRequest,
    ChangeStudentClassRequest,
    ClassGroupDTO,
    ClassQueryRequest,
    CollegeDTO,
    CollegeQueryRequest,
    CounselorAssignmentDTO,
    CounselorDTO,
    CounselorQueryRequest,
    CreateClassRequest,
    CreateCollegeRequest,
    CreateCounselorRequest,
    CreateMajorRequest,
    CreateStudentRequest,
    CreateTeacherRequest,
    MajorDTO,
    MajorQueryRequest,
    StudentClassMembershipDTO,
    StudentDTO,
    StudentProfileDTO,
    StudentQueryRequest,
    TeacherDTO,
    TeacherQueryRequest,
    UpdateStudentStatusRequest,
)
from academic_backend.interfaces.dto.teaching import (
    AddPrerequisiteRequest,
    AssignOfferingTeacherRequest,
    ClassroomDTO,
    ClassroomQueryRequest,
    CourseDTO,
    CourseQueryRequest,
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    OfferingDTO,
    OfferingDetailDTO,
    OfferingQueryRequest,
    OfferingTeacherDTO,
    PrerequisiteDTO,
    ScheduleDTO,
    SemesterDTO,
    SemesterQueryRequest,
    SetCurrentSemesterRequest,
    UpdateOfferingStatusRequest,
    UpdateSemesterStatusRequest,
)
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
from academic_backend.interfaces.dto.timetable import (
    ClassroomTimetableRequest,
    StudentAffiliationDTO,
    TimetableEntryDTO,
)


class AdminFacade:
    def __init__(
        self,
        service: AdminService,
        organization_service: OrganizationAdminService,
        teaching_service: TeachingAdminService,
        academic_service: AcademicAdminService,
        reporting_service: ReportingService,
        csv_service: CsvTransferService,
        csv_archive_service: CsvArchiveImportService,
        classroom_reservation_service: ClassroomReservationService,
        class_assignment_service: ClassCourseAssignmentService,
    ) -> None:
        self._service = service
        self._organization = organization_service
        self._teaching = teaching_service
        self._academic = academic_service
        self._reporting = reporting_service
        self._csv = csv_service
        self._csv_archive = csv_archive_service
        self._classroom_reservations = classroom_reservation_service
        self._class_assignments = class_assignment_service

    # ---------------------------------------------------------------- persons
    def create_person(self, token: str, request: CreatePersonRequest) -> OperationResult:
        return self._service.create_person(token, request)

    def update_person(self, token: str, request: UpdatePersonRequest) -> OperationResult:
        return self._service.update_person(token, request)

    def list_persons(self, token: str, request: PersonQueryRequest) -> PageResult[PersonDTO]:
        return self._service.list_persons(token, request)

    def get_person(self, token: str, person_id: int) -> PersonDTO:
        return self._service.get_person(token, person_id)

    # --------------------------------------------------------------- accounts
    def create_account(self, token: str, request: CreateAccountRequest) -> OperationResult:
        return self._service.create_account(token, request)

    def list_accounts(self, token: str, request: AccountQueryRequest) -> PageResult:
        return self._service.list_accounts(token, request)

    def get_account_access(self, token: str, account_id: int) -> AccountAccessDTO:
        return self._service.get_account_access(token, account_id)

    def set_account_status(
        self, token: str, request: AccountStatusRequest
    ) -> OperationResult:
        return self._service.set_account_status(token, request)

    def reset_password(self, token: str, request: ResetPasswordRequest) -> OperationResult:
        return self._service.reset_password(token, request)

    # ------------------------------------------------------------------ roles
    def create_role(self, token: str, request: CreateRoleRequest) -> OperationResult:
        return self._service.create_role(token, request)

    def list_roles(self, token: str) -> list[RoleDTO]:
        return self._service.list_roles(token)

    def list_permissions(self, token: str) -> list[PermissionDTO]:
        return self._service.list_permissions(token)

    def grant_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        return self._service.grant_role(token, request)

    def revoke_role(self, token: str, request: GrantRoleRequest) -> OperationResult:
        return self._service.revoke_role(token, request)

    def grant_permission(self, token: str, request: GrantPermissionRequest) -> OperationResult:
        return self._service.grant_permission(token, request)

    def revoke_permission(self, token: str, request: GrantPermissionRequest) -> OperationResult:
        return self._service.revoke_permission(token, request)

    # --------------------------------------------------------------- requests
    def list_registration_requests(
        self, token: str, request: RegistrationQueryRequest
    ) -> PageResult[RegistrationRequestDTO]:
        return self._service.list_registration_requests(token, request)

    def review_registration(
        self, token: str, request: RegistrationReviewRequest
    ) -> OperationResult:
        return self._service.review_registration(token, request)

    def list_role_requests(
        self, token: str, request: RoleRequestQueryRequest
    ) -> PageResult[RoleRequestDTO]:
        return self._service.list_role_requests(token, request)

    def review_role_request(
        self, token: str, request: RoleRequestReviewRequest
    ) -> OperationResult:
        return self._service.review_role_request(token, request)

    # ---------------------------------------------------------------- audit
    def list_audit(self, token: str, request: AuditQueryRequest) -> PageResult[AuditLogDTO]:
        return self._service.list_audit(token, request)

    # ----------------------------------------------------------- organization
    def create_college(self, token: str, request: CreateCollegeRequest) -> OperationResult:
        return self._organization.create_college(token, request)

    def list_colleges(self, token: str, request: CollegeQueryRequest) -> PageResult[CollegeDTO]:
        return self._organization.list_colleges(token, request)

    def create_major(self, token: str, request: CreateMajorRequest) -> OperationResult:
        return self._organization.create_major(token, request)

    def list_majors(self, token: str, request: MajorQueryRequest) -> PageResult[MajorDTO]:
        return self._organization.list_majors(token, request)

    def create_class(self, token: str, request: CreateClassRequest) -> OperationResult:
        return self._organization.create_class(token, request)

    def list_classes(self, token: str, request: ClassQueryRequest) -> PageResult[ClassGroupDTO]:
        return self._organization.list_classes(token, request)

    def get_class(self, token: str, class_id: int) -> ClassGroupDTO:
        return self._organization.get_class(token, class_id)

    def create_student(self, token: str, request: CreateStudentRequest) -> OperationResult:
        return self._organization.create_student(token, request)

    def list_students(self, token: str, request: StudentQueryRequest) -> PageResult[StudentDTO]:
        return self._organization.list_students(token, request)

    def get_student(self, token: str, student_id: int) -> StudentDTO:
        return self._organization.get_student(token, student_id)

    def get_student_profile(self, token: str, student_id: int) -> StudentProfileDTO:
        return self._organization.get_student_profile(token, student_id)

    def get_student_affiliation(
        self, token: str, student_id: int
    ) -> StudentAffiliationDTO:
        return self._organization.student_affiliation(token, student_id)

    def update_student_status(
        self, token: str, request: UpdateStudentStatusRequest
    ) -> OperationResult:
        return self._organization.update_student_status(token, request)

    def change_student_class(
        self, token: str, request: ChangeStudentClassRequest
    ) -> OperationResult:
        return self._organization.change_student_class(token, request)

    def list_student_memberships(
        self, token: str, student_id: int
    ) -> list[StudentClassMembershipDTO]:
        return self._organization.list_memberships(token, student_id)

    def create_counselor(self, token: str, request: CreateCounselorRequest) -> OperationResult:
        return self._organization.create_counselor(token, request)

    def list_counselors(
        self, token: str, request: CounselorQueryRequest
    ) -> PageResult[CounselorDTO]:
        return self._organization.list_counselors(token, request)

    def assign_counselor(self, token: str, request: AssignCounselorRequest) -> OperationResult:
        return self._organization.assign_counselor(token, request)

    def list_counselor_assignments(
        self, token: str, class_id: int
    ) -> list[CounselorAssignmentDTO]:
        return self._organization.list_assignments(token, class_id)

    def create_teacher(self, token: str, request: CreateTeacherRequest) -> OperationResult:
        return self._organization.create_teacher(token, request)

    def list_teachers(self, token: str, request: TeacherQueryRequest) -> PageResult[TeacherDTO]:
        return self._organization.list_teachers(token, request)

    # --------------------------------------------------------------- teaching
    def create_course(self, token: str, request: CreateCourseRequest) -> OperationResult:
        return self._teaching.create_course(token, request)

    def list_courses(self, token: str, request: CourseQueryRequest) -> PageResult[CourseDTO]:
        return self._teaching.list_courses(token, request)

    def get_course(self, token: str, course_id: int) -> CourseDTO:
        return self._teaching.get_course(token, course_id)

    def add_prerequisite(self, token: str, request: AddPrerequisiteRequest) -> OperationResult:
        return self._teaching.add_prerequisite(token, request)

    def list_prerequisites(self, token: str, course_id: int) -> list[PrerequisiteDTO]:
        return self._teaching.list_prerequisites(token, course_id)

    def create_semester(self, token: str, request: CreateSemesterRequest) -> OperationResult:
        return self._teaching.create_semester(token, request)

    def list_semesters(self, token: str, request: SemesterQueryRequest) -> PageResult[SemesterDTO]:
        return self._teaching.list_semesters(token, request)

    def get_semester(self, token: str, semester_id: int) -> SemesterDTO:
        return self._teaching.get_semester(token, semester_id)

    def get_current_semester(self, token: str) -> SemesterDTO | None:
        return self._teaching.get_current_semester(token)

    def update_semester_status(
        self, token: str, request: UpdateSemesterStatusRequest
    ) -> OperationResult:
        return self._teaching.update_semester_status(token, request)

    def set_current_semester(
        self, token: str, request: SetCurrentSemesterRequest
    ) -> OperationResult:
        return self._teaching.set_current_semester(token, request)

    def create_classroom(
        self, token: str, request: CreateClassroomRequest
    ) -> OperationResult:
        return self._teaching.create_classroom(token, request)

    def list_classrooms(
        self, token: str, request: ClassroomQueryRequest
    ) -> PageResult[ClassroomDTO]:
        return self._teaching.list_classrooms(token, request)

    def create_offering(self, token: str, request: CreateOfferingRequest) -> OperationResult:
        return self._teaching.create_offering(token, request)

    def list_offerings(self, token: str, request: OfferingQueryRequest) -> PageResult[OfferingDTO]:
        return self._teaching.list_offerings(token, request)

    def get_offering(self, token: str, offering_id: int) -> OfferingDTO:
        return self._teaching.get_offering(token, offering_id)

    def get_offering_detail(self, token: str, offering_id: int) -> OfferingDetailDTO:
        return self._teaching.get_offering_detail(token, offering_id)

    def update_offering_status(
        self, token: str, request: UpdateOfferingStatusRequest
    ) -> OperationResult:
        return self._teaching.update_offering_status(token, request)

    def assign_offering_teacher(
        self, token: str, request: AssignOfferingTeacherRequest
    ) -> OperationResult:
        return self._teaching.assign_offering_teacher(token, request)

    def list_offering_teachers(
        self, token: str, offering_id: int
    ) -> list[OfferingTeacherDTO]:
        return self._teaching.list_offering_teachers(token, offering_id)

    def create_schedule(self, token: str, request: CreateScheduleRequest) -> OperationResult:
        return self._teaching.create_schedule(token, request)

    def list_schedules(self, token: str, offering_id: int) -> list[ScheduleDTO]:
        return self._teaching.list_schedules(token, offering_id)

    # --------------------------------------------------------------- academic
    def lock_grades(
        self, token: str, request: OfferingGradeActionRequest
    ) -> OperationResult:
        return self._academic.lock_grades(token, request)

    def publish_grades(
        self, token: str, request: OfferingGradeActionRequest
    ) -> OperationResult:
        return self._academic.publish_grades(token, request)

    def review_grade_change(
        self, token: str, request: GradeChangeReviewRequest
    ) -> OperationResult:
        return self._academic.review_grade_change(token, request)

    def list_grade_changes(
        self, token: str, request: GradeChangeQueryRequest
    ) -> PageResult[GradeChangeDTO]:
        return self._academic.list_grade_changes(token, request)

    def classroom_timetable(
        self, token: str, request: ClassroomTimetableRequest
    ) -> list[TimetableEntryDTO]:
        return self._teaching.classroom_timetable(token, request)

    # --------------------------------------------------------------- reports
    def enrollment_report(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[EnrollmentReportRowDTO]:
        return self._reporting.enrollment_report(token, request)

    def course_saturation(
        self, token: str, request: SemesterReportRequest
    ) -> PageResult[CourseSaturationDTO]:
        return self._reporting.course_saturation(token, request)

    def teacher_teaching_report(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherOfferingReportDTO]:
        return self._reporting.teacher_teaching_report(token, request)

    def teacher_workload(
        self, token: str, request: TeacherReportRequest
    ) -> PageResult[TeacherWorkloadDTO]:
        return self._reporting.teacher_workload(token, request)

    def room_utilization(
        self, token: str, request: RoomUtilizationReportRequest
    ) -> PageResult[RoomUtilizationDTO]:
        return self._reporting.room_utilization(token, request)

    def top_courses(
        self, token: str, request: TopCoursesRequest
    ) -> list[CourseEnrollmentSummaryDTO]:
        return self._reporting.top_courses(token, request)

    def export_report(
        self, token: str, request: ReportExportRequest
    ) -> ExportResultDTO:
        return self._reporting.export_report(token, request)

    # ------------------------------------------------------------------- csv
    def list_csv_datasets(self, token: str) -> list[CsvDatasetDTO]:
        return self._csv.list_datasets(token)

    def export_csv(self, token: str, request: CsvExportRequest) -> CsvExportDTO:
        return self._csv.export_csv(token, request)

    def import_csv(self, token: str, request: CsvImportRequest) -> CsvImportResultDTO:
        return self._csv.import_csv(token, request)

    def import_csv_archive(
        self, token: str, request: CsvArchiveImportRequest
    ) -> CsvArchiveImportResultDTO:
        return self._csv_archive.import_csv_archive(token, request)

    # --------------------------------------------------------- 教室 / 行政班
    def list_classroom_reservations(
        self, token: str, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        return self._classroom_reservations.list_reservations(token, request)

    def review_classroom_reservation(
        self, token: str, request: ClassroomReservationReviewRequest
    ) -> OperationResult:
        return self._classroom_reservations.review(token, request)

    def assign_class_courses(
        self, token: str, request: ClassCourseAssignmentRequest
    ) -> ClassCourseAssignmentResultDTO:
        return self._class_assignments.assign_class_courses(token, request)

    def list_class_course_assignments(
        self, token: str, request: ClassCourseAssignmentQueryRequest
    ) -> PageResult[ClassCourseAssignmentDTO]:
        return self._class_assignments.list_assignments(token, request)
