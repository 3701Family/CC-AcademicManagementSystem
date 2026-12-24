from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from academic_backend.infrastructure.db_adapter.client import DbHealth
from academic_backend.interfaces.dto.academic import EnrollRequest, EnterGradesRequest
from academic_backend.interfaces.dto.common import OperationResult
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveFileResultDTO,
    CsvArchiveImportRequest,
    CsvArchiveImportResultDTO,
    CsvDatasetDTO,
    CsvExportDTO,
    CsvExportRequest,
    CsvImportRequest,
    CsvImportResultDTO,
)
from academic_backend.interfaces.dto.identity import (
    LoginRequest,
    LoginResult,
    PersonDTO,
    RoleDTO,
    SessionInfo,
)
from academic_backend.interfaces.dto.organization import CreateCollegeRequest
from academic_backend.interfaces.dto.reporting import (
    CourseEnrollmentSummaryDTO,
    TopCoursesRequest,
)
from academic_backend.interfaces.dto.system import SystemConfigDTO
from academic_backend.interfaces.dto.timetable import (
    TimetableEntryDTO,
    TimetableQueryRequest,
)
from academic_backend.interfaces.errors import (
    AuthenticationError,
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)

_TOKENS = {
    "admin-token": {
        "username": "admin",
        "account_id": 1,
        "person_id": 1,
        "roles": ("admin",),
        "permissions": ("admin.all",),
    },
    "student-token": {
        "username": "student",
        "account_id": 2,
        "person_id": 2,
        "roles": ("student",),
        "permissions": ("student.self",),
    },
}


def _subject(token: str) -> dict:
    subject = _TOKENS.get(token)
    if subject is None:
        raise AuthenticationError("invalid token")
    return subject


class FakeAuthFacade:
    def login(self, request: LoginRequest) -> LoginResult:
        if request.password != "secret":
            raise AuthenticationError("bad credentials")
        if request.username not in {"admin", "student"}:
            raise AuthenticationError("bad credentials")
        token = f"{request.username}-token"
        subject = _TOKENS[token]
        return LoginResult(
            session_token=token,
            account_id=subject["account_id"],
            username=subject["username"],
            person_id=subject["person_id"],
            roles=subject["roles"],
            permissions=subject["permissions"],
            expires_at=datetime.now(timezone.utc),
        )

    def logout(self, token: str) -> OperationResult:
        subject = _subject(token)
        return OperationResult(
            operation="auth.logout",
            resource_type="account",
            resource_id=subject["account_id"],
            status="success",
            audit_id=1,
        )

    def current_user(self, token: str) -> SessionInfo:
        subject = _subject(token)
        return SessionInfo(
            account_id=subject["account_id"],
            username=subject["username"],
            person_id=subject["person_id"],
            roles=subject["roles"],
            permissions=subject["permissions"],
            expires_at=datetime.now(timezone.utc),
        )


class FakeAdminFacade:
    def __init__(self) -> None:
        self.last_csv_archive: bytes | None = None
        self.last_csv_archive_mode: str | None = None

    @staticmethod
    def _require_admin(token: str) -> None:
        if _subject(token)["username"] != "admin":
            raise PermissionDeniedError("admin only")

    def list_roles(self, token: str) -> list[RoleDTO]:
        self._require_admin(token)
        return [
            RoleDTO(
                role_id=1,
                role_code="admin",
                role_name="管理员",
                description=None,
                builtin=True,
                status="active",
            )
        ]

    def create_college(self, token: str, request: CreateCollegeRequest) -> OperationResult:
        self._require_admin(token)
        if request.college_code == "DUP":
            raise ConflictError("duplicate")
        if request.college_code == "BAD":
            raise BusinessRuleError("rejected by rule")
        if request.college_code == "MISSING":
            raise NotFoundError("missing")
        return OperationResult(
            operation="organization.college.create",
            resource_type="college",
            resource_id=1,
            status="created",
            audit_id=2,
        )

    def list_csv_datasets(self, token: str) -> list[CsvDatasetDTO]:
        self._require_admin(token)
        return [
            CsvDatasetDTO(
                name="colleges",
                title="学院",
                description="测试学院数据集",
                export_columns=("college_id", "college_code", "college_name"),
                import_columns=("college_code", "college_name"),
                required_columns=("college_code", "college_name"),
            )
        ]

    def export_csv(self, token: str, request: CsvExportRequest) -> CsvExportDTO:
        self._require_admin(token)
        if request.template:
            return CsvExportDTO(
                dataset=request.dataset,
                file_name=f"{request.dataset}-template.csv",
                columns=("college_code", "college_name"),
                row_count=0,
                content="\ufeffcollege_code,college_name\r\n",
            )
        return CsvExportDTO(
            dataset=request.dataset,
            file_name=f"{request.dataset}.csv",
            columns=("college_id", "college_code", "college_name"),
            row_count=1,
            content="\ufeffcollege_id,college_code,college_name\r\n1,CS,计算机学院\r\n",
        )

    def import_csv(self, token: str, request: CsvImportRequest) -> CsvImportResultDTO:
        self._require_admin(token)
        return CsvImportResultDTO(
            dataset=request.dataset,
            mode=request.mode,
            total_rows=1,
            created_rows=1,
            skipped_rows=0,
            error_rows=0,
            errors=(),
        )

    def import_csv_archive(
        self, token: str, request: CsvArchiveImportRequest
    ) -> CsvArchiveImportResultDTO:
        self._require_admin(token)
        self.last_csv_archive = request.archive
        self.last_csv_archive_mode = request.mode
        single = CsvImportResultDTO(
            dataset="colleges",
            mode=request.mode,
            total_rows=1,
            created_rows=1,
            skipped_rows=0,
            error_rows=0,
            errors=(),
        )
        return CsvArchiveImportResultDTO(
            mode=request.mode,
            total_files=1,
            completed_files=1,
            failed_files=0,
            total_rows=1,
            created_rows=1,
            skipped_rows=0,
            error_rows=0,
            files=(
                CsvArchiveFileResultDTO(
                    file_name="colleges.csv",
                    dataset="colleges",
                    status="completed",
                    result=single,
                ),
            ),
            audit_id=99,
        )

    def get_person(self, token: str, person_id: int) -> PersonDTO:
        self._require_admin(token)
        return PersonDTO(
            person_id=person_id,
            full_name="测试人员",
            gender=None,
            birth_date=None,
            phone=None,
            email=None,
            id_number=None,
            status="active",
            created_at=None,
            updated_at=None,
        )


class FakeStudentFacade:
    def enroll(self, token: str, request: EnrollRequest) -> OperationResult:
        subject = _subject(token)
        if subject["username"] not in {"admin", "student"}:
            raise PermissionDeniedError("forbidden")
        return OperationResult(
            operation="academic.enrollment.enroll",
            resource_type="enrollment",
            resource_id=request.offering_id,
            status="enrolled",
            audit_id=3,
            data={"idempotency_key": request.idempotency_key},
        )

    def timetable(
        self, token: str, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        _subject(token)
        return [
            TimetableEntryDTO(
                schedule_id=1,
                offering_id=10,
                semester_id=request.semester_id or 1,
                semester_code="2026-1",
                course_id=100,
                course_code="CS101",
                course_name="程序设计",
                section_no="01",
                credits=Decimal("3.0"),
                offering_status="open",
                teacher_name="张老师",
                classroom_id=5,
                building="教学楼",
                room_number="101",
                weekday=request.weekday or 1,
                start_period=1,
                end_period=2,
                start_week=1,
                end_week=16,
                schedule_type="lecture",
            )
        ]


class FakeTeacherFacade:
    def enter_grades(self, token: str, request: EnterGradesRequest) -> OperationResult:
        _subject(token)
        return OperationResult(
            operation="academic.grade.enter",
            resource_type="course_offering",
            resource_id=request.offering_id,
            status="updated",
            audit_id=4,
            data={"entry_count": len(request.entries)},
        )


class FakeReportingFacade:
    def top_courses(
        self, token: str, request: TopCoursesRequest
    ) -> list[CourseEnrollmentSummaryDTO]:
        _subject(token)
        return [
            CourseEnrollmentSummaryDTO(
                course_id=100,
                course_code="CS101",
                course_name="程序设计",
                college_id=1,
                college_name="计算机学院",
                offering_count=1,
                total_capacity=40,
                total_enrolled=request.limit,
                saturation_rate=Decimal("0.5000"),
            )
        ]


class FakeSystemFacade:
    def list_configs(self, token: str) -> list[SystemConfigDTO]:
        _subject(token)
        return [
            SystemConfigDTO(
                config_key="academic.allow_self_registration",
                config_value="true",
                value_type="bool",
                description=None,
                updated_by=None,
                updated_at=None,
            )
        ]


class FakeBackend:
    def __init__(self) -> None:
        self.auth = FakeAuthFacade()
        self.admin = FakeAdminFacade()
        self.student = FakeStudentFacade()
        self.teacher = FakeTeacherFacade()
        self.reporting = FakeReportingFacade()
        self.system = FakeSystemFacade()

    def health(self) -> DbHealth:
        return DbHealth(
            status="ok",
            protocol_version=2,
            recovery_status="clean",
            limits={"max_request_bytes": 1048576, "max_rows": 10000},
            capabilities={"crash_recovery": True},
            raw={"status": "ok"},
        )
