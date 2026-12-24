"""管理员 CSV 批量导入/导出服务。"""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Mapping

from academic_backend.application.admin.organization_service import OrganizationAdminService
from academic_backend.application.admin.service import AdminService
from academic_backend.application.admin.teaching_service import TeachingAdminService
from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.export import ExportService
from academic_backend.infrastructure.query_services.csv_queries import (
    CsvLookups,
    CsvTransferQueryService,
)
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.data_transfer import (
    CsvDatasetDTO,
    CsvExportDTO,
    CsvExportRequest,
    CsvImportErrorDTO,
    CsvImportRequest,
    CsvImportResultDTO,
)
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
)
from academic_backend.interfaces.dto.organization import (
    CreateClassRequest,
    CreateCollegeRequest,
    CreateCounselorRequest,
    CreateMajorRequest,
    CreateStudentRequest,
    CreateTeacherRequest,
)
from academic_backend.interfaces.dto.teaching import (
    AddPrerequisiteRequest,
    AssignOfferingTeacherRequest,
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
)
from academic_backend.interfaces.errors import (
    AppError,
    ConflictError,
    ValidationError,
)


@dataclass(frozen=True)
class _DatasetSpec:
    name: str
    title: str
    description: str
    export_columns: tuple[str, ...]
    import_columns: tuple[str, ...]
    required_columns: tuple[str, ...]


_DATASETS: dict[str, _DatasetSpec] = {
    "colleges": _DatasetSpec(
        name="colleges",
        title="学院",
        description="学院基础数据，按 college_code 幂等。",
        export_columns=("college_id", "college_code", "college_name", "status"),
        import_columns=("college_code", "college_name"),
        required_columns=("college_code", "college_name"),
    ),
    "majors": _DatasetSpec(
        name="majors",
        title="专业",
        description="专业基础数据，通过 college_code 关联学院，按 major_code 幂等。",
        export_columns=(
            "major_id",
            "college_code",
            "major_code",
            "major_name",
            "degree",
            "duration_years",
            "status",
        ),
        import_columns=(
            "college_code",
            "major_code",
            "major_name",
            "degree",
            "duration_years",
        ),
        required_columns=("college_code", "major_code", "major_name"),
    ),
    "classes": _DatasetSpec(
        name="classes",
        title="班级",
        description="行政班级，通过 major_code 关联专业，按 class_code 幂等。",
        export_columns=(
            "class_id",
            "major_code",
            "class_code",
            "class_name",
            "grade_year",
            "expected_graduation_year",
            "status",
        ),
        import_columns=(
            "major_code",
            "class_code",
            "class_name",
            "grade_year",
            "expected_graduation_year",
        ),
        required_columns=("major_code", "class_code", "class_name", "grade_year"),
    ),
    "persons": _DatasetSpec(
        name="persons",
        title="人员",
        description=(
            "人员档案。person_id/id_number/email 可用于匹配已有人员；"
            "后续账号、教师、学生和辅导员通过人员身份字段关联。"
        ),
        export_columns=(
            "person_id",
            "full_name",
            "gender",
            "birth_date",
            "phone",
            "email",
            "id_number",
            "status",
        ),
        import_columns=(
            "person_id",
            "full_name",
            "gender",
            "birth_date",
            "phone",
            "email",
            "id_number",
        ),
        required_columns=("full_name",),
    ),
    "accounts": _DatasetSpec(
        name="accounts",
        title="账号",
        description=(
            "登录账号。新账号必须提供 password；导出不包含口令。"
            "通过 username 或人员关联判断是否已存在。"
        ),
        export_columns=(
            "account_id",
            "username",
            "person_id",
            "person_full_name",
            "person_id_number",
            "person_email",
            "role_codes",
            "status",
        ),
        import_columns=(
            "username",
            "password",
            "person_id",
            "person_full_name",
            "person_id_number",
            "person_email",
            "role_codes",
        ),
        required_columns=("username",),
    ),
    "counselors": _DatasetSpec(
        name="counselors",
        title="辅导员",
        description="辅导员档案，通过人员身份字段关联已有人员，按 employee_no 幂等。",
        export_columns=(
            "counselor_id",
            "employee_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "title",
            "hire_date",
            "status",
        ),
        import_columns=(
            "employee_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "title",
            "hire_date",
        ),
        required_columns=("employee_no",),
    ),
    "teachers": _DatasetSpec(
        name="teachers",
        title="教师",
        description="教师档案，通过人员身份字段关联已有人员，按 employee_no 幂等。",
        export_columns=(
            "teacher_id",
            "employee_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "title",
            "college_code",
            "hire_date",
            "status",
        ),
        import_columns=(
            "employee_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "title",
            "college_code",
            "hire_date",
        ),
        required_columns=("employee_no",),
    ),
    "students": _DatasetSpec(
        name="students",
        title="学生",
        description=(
            "学生档案，通过 major_code 和 class_code 关联专业/班级；"
            "人员身份字段关联已有人员，按 student_no 幂等。"
        ),
        export_columns=(
            "student_id",
            "student_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "major_code",
            "admission_year",
            "class_code",
            "study_status",
            "status",
        ),
        import_columns=(
            "student_no",
            "person_id",
            "full_name",
            "person_id_number",
            "person_email",
            "major_code",
            "admission_year",
            "class_code",
            "study_status",
        ),
        required_columns=("student_no", "major_code", "admission_year"),
    ),
    "courses": _DatasetSpec(
        name="courses",
        title="课程",
        description="课程库，通过 college_code 关联学院，按 course_code 幂等。",
        export_columns=(
            "course_id",
            "course_code",
            "course_name",
            "college_code",
            "credits",
            "total_hours",
            "course_type",
            "description",
            "status",
        ),
        import_columns=(
            "course_code",
            "course_name",
            "college_code",
            "credits",
            "total_hours",
            "course_type",
            "description",
        ),
        required_columns=(
            "course_code",
            "course_name",
            "college_code",
            "credits",
            "total_hours",
        ),
    ),
    "prerequisites": _DatasetSpec(
        name="prerequisites",
        title="课程先修关系",
        description="先修课程关系，通过课程编码关联课程，按课程对幂等。",
        export_columns=("course_code", "prerequisite_course_code", "min_score"),
        import_columns=("course_code", "prerequisite_course_code", "min_score"),
        required_columns=("course_code", "prerequisite_course_code"),
    ),
    "semesters": _DatasetSpec(
        name="semesters",
        title="学期",
        description="学期基础数据，按 semester_code 幂等。",
        export_columns=(
            "semester_id",
            "semester_code",
            "academic_year",
            "term",
            "start_date",
            "end_date",
            "selection_start",
            "selection_end",
            "grade_entry_start",
            "grade_entry_end",
            "status",
            "is_current",
        ),
        import_columns=(
            "semester_code",
            "academic_year",
            "term",
            "start_date",
            "end_date",
            "selection_start",
            "selection_end",
            "grade_entry_start",
            "grade_entry_end",
            "is_current",
        ),
        required_columns=(
            "semester_code",
            "academic_year",
            "term",
            "start_date",
            "end_date",
        ),
    ),
    "classrooms": _DatasetSpec(
        name="classrooms",
        title="教室",
        description="教室基础数据，按 building + room_number 幂等。",
        export_columns=(
            "classroom_id",
            "building",
            "room_number",
            "capacity",
            "room_type",
            "status",
        ),
        import_columns=("building", "room_number", "capacity", "room_type"),
        required_columns=("building", "room_number", "capacity"),
    ),
    "offerings": _DatasetSpec(
        name="offerings",
        title="教学班",
        description=(
            "开课教学班，通过 semester_code + course_code + section_no 定位；"
            "可同时指定主讲教师工号或 teacher_id。"
        ),
        export_columns=(
            "offering_id",
            "semester_code",
            "course_code",
            "section_no",
            "capacity",
            "enrolled_count",
            "primary_teacher_employee_no",
            "primary_teacher_id",
            "status",
            "usual_weight_percent",
            "exam_weight_percent",
            "min_students",
            "exam_type",
            "remark",
        ),
        import_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "capacity",
            "primary_teacher_employee_no",
            "primary_teacher_id",
            "usual_weight_percent",
            "exam_weight_percent",
            "min_students",
            "exam_type",
            "remark",
        ),
        required_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "capacity",
        ),
    ),
    "offering_teachers": _DatasetSpec(
        name="offering_teachers",
        title="教学班聘任教师",
        description=(
            "教学班与教师聘任关系，通过学期/课程/教学班和教师工号定位；"
            "可设置教学角色、工作量和是否主讲。"
        ),
        export_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "teacher_employee_no",
            "teacher_id",
            "teaching_role",
            "workload_hours",
            "is_primary",
        ),
        import_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "teacher_employee_no",
            "teacher_id",
            "teaching_role",
            "workload_hours",
            "is_primary",
        ),
        required_columns=("semester_code", "course_code", "section_no"),
    ),
    "schedules": _DatasetSpec(
        name="schedules",
        title="排课",
        description=(
            "教学班排课，通过教学班、教室和星期/节次/起始周定位；"
            "导入会执行教室和教师冲突校验。"
        ),
        export_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "building",
            "room_number",
            "weekday",
            "start_period",
            "end_period",
            "start_week",
            "end_week",
            "schedule_type",
        ),
        import_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "building",
            "room_number",
            "weekday",
            "start_period",
            "end_period",
            "start_week",
            "end_week",
            "schedule_type",
        ),
        required_columns=(
            "semester_code",
            "course_code",
            "section_no",
            "building",
            "room_number",
            "weekday",
            "start_period",
            "end_period",
            "start_week",
            "end_week",
        ),
    ),
}

# 单表导入与压缩包批量导入共用的依赖顺序（父表在前）。
CSV_DATASET_ORDER: tuple[str, ...] = tuple(_DATASETS)

_IMPORT_MODES = {"skip_existing", "fail_existing"}
_MAX_ERRORS = 1000
_HEADER_SEPARATOR = re.compile(r"[\s-]+")


class _RowError(Exception):
    def __init__(self, field: str | None, message: str) -> None:
        self.field = field
        self.message = message
        super().__init__(message)


def _normalize_header(name: str) -> str:
    return _HEADER_SEPARATOR.sub("_", name.strip().lower())


def _text(row: Mapping[str, str], field: str) -> str:
    value = row.get(field)
    return "" if value is None else str(value).strip()


def _required_text(row: Mapping[str, str], field: str, label: str) -> str:
    value = _text(row, field)
    if not value:
        raise _RowError(field, f"{label}不能为空")
    return value


def _optional_text(row: Mapping[str, str], field: str) -> str | None:
    value = _text(row, field)
    return value or None


def _int_value(
    row: Mapping[str, str],
    field: str,
    label: str,
    *,
    required: bool = False,
    default: int | None = None,
) -> int | None:
    value = _text(row, field)
    if not value:
        if required:
            raise _RowError(field, f"{label}不能为空")
        return default
    try:
        return int(value)
    except ValueError:
        raise _RowError(field, f"{label}必须是整数") from None


def _decimal_value(
    row: Mapping[str, str],
    field: str,
    label: str,
    *,
    required: bool = False,
    default: Decimal | None = None,
) -> Decimal | None:
    value = _text(row, field)
    if not value:
        if required:
            raise _RowError(field, f"{label}不能为空")
        return default
    try:
        parsed = Decimal(value)
    except (InvalidOperation, ValueError):
        raise _RowError(field, f"{label}必须是十进制数") from None
    if not parsed.is_finite():
        raise _RowError(field, f"{label}必须是有限值")
    return parsed


def _date_value(
    row: Mapping[str, str],
    field: str,
    label: str,
    *,
    required: bool = False,
) -> date | None:
    value = _text(row, field)
    if not value:
        if required:
            raise _RowError(field, f"{label}不能为空")
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise _RowError(field, f"{label}必须是 YYYY-MM-DD 日期") from None


def _bool_value(
    row: Mapping[str, str],
    field: str,
    label: str,
    *,
    default: bool = False,
) -> bool:
    value = _text(row, field).lower()
    if not value:
        return default
    if value in {"1", "true", "yes", "y", "t"}:
        return True
    if value in {"0", "false", "no", "n", "f"}:
        return False
    raise _RowError(field, f"{label}必须是 true/false") from None


def _codes(row: Mapping[str, str], field: str) -> tuple[str, ...]:
    value = _text(row, field)
    if not value:
        return ()
    return tuple(
        code.strip().lower()
        for code in re.split(r"[;,|]", value)
        if code.strip()
    )


class CsvTransferService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        audit_service: AuditService,
        admin_service: AdminService,
        organization_service: OrganizationAdminService,
        teaching_service: TeachingAdminService,
        config: AppConfig,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._audit = audit_service
        self._admin = admin_service
        self._organization = organization_service
        self._teaching = teaching_service
        self._export = ExportService(config.export_dir)

    def _authorize(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.ADMIN_ALL)
        return principal

    @staticmethod
    def _spec(dataset: str) -> _DatasetSpec:
        name = (dataset or "").strip().lower()
        spec = _DATASETS.get(name)
        if spec is None:
            raise ValidationError("不支持的 CSV 数据集", {"dataset": name})
        return spec

    @staticmethod
    def _mode(mode: str) -> str:
        value = (mode or "skip_existing").strip().lower()
        if value not in _IMPORT_MODES:
            raise ValidationError("mode 只能是 skip_existing 或 fail_existing")
        return value

    def list_datasets(self, token: str) -> list[CsvDatasetDTO]:
        self._authorize(token)
        return [
            CsvDatasetDTO(
                name=spec.name,
                title=spec.title,
                description=spec.description,
                export_columns=spec.export_columns,
                import_columns=spec.import_columns,
                required_columns=spec.required_columns,
            )
            for spec in _DATASETS.values()
        ]

    def export_csv(
        self, token: str, request: CsvExportRequest
    ) -> CsvExportDTO:
        principal = self._authorize(token)
        spec = self._spec(request.dataset)
        if request.template:
            columns = spec.import_columns
            rows: list[dict[str, Any]] = []
            file_name = f"{spec.name}-template.csv"
        else:
            with self._uow.read() as uow:
                rows = CsvTransferQueryService(uow).export_rows(spec.name)
            columns = spec.export_columns
            stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            file_name = f"{spec.name}-{stamp}.csv"
        content = self._export.render_csv(columns, rows, bom=True)
        with self._uow.write() as uow:
            self._audit.record(
                uow,
                action="data.csv.export",
                actor=principal,
                target_type="csv_dataset",
                target_id=spec.name,
                detail={
                    "dataset": spec.name,
                    "row_count": len(rows),
                    "template": bool(request.template),
                },
            )
        return CsvExportDTO(
            dataset=spec.name,
            file_name=file_name,
            columns=columns,
            row_count=len(rows),
            content=content,
        )

    def import_csv(
        self, token: str, request: CsvImportRequest
    ) -> CsvImportResultDTO:
        principal = self._authorize(token)
        spec = self._spec(request.dataset)
        mode = self._mode(request.mode)
        rows, parse_errors = self._parse_csv(request.content, spec)
        lookups: CsvLookups | None = None
        if rows:
            with self._uow.read() as uow:
                lookups = CsvTransferQueryService(uow).load_lookups()

        errors: list[CsvImportErrorDTO] = []
        error_rows = 0
        truncated = False

        def add_error(row_number: int, field: str | None, message: str) -> None:
            nonlocal error_rows, truncated
            error_rows += 1
            if len(errors) < _MAX_ERRORS:
                errors.append(
                    CsvImportErrorDTO(
                        row=row_number, field=field, message=message
                    )
                )
            else:
                truncated = True

        for row_number, message in parse_errors:
            add_error(row_number, None, message)

        created_rows = 0
        skipped_rows = 0
        handler = getattr(self, f"_import_{spec.name}")
        if lookups is not None:
            for row_number, row in rows:
                try:
                    outcome = handler(row, lookups, mode, token)
                except _RowError as error:
                    add_error(row_number, error.field, error.message)
                except ConflictError as error:
                    if mode == "skip_existing":
                        skipped_rows += 1
                    else:
                        add_error(row_number, None, error.message)
                except AppError as error:
                    add_error(row_number, None, error.message)
                else:
                    if outcome == "skipped":
                        skipped_rows += 1
                    else:
                        created_rows += 1

        total_rows = len(rows) + len(parse_errors)
        with self._uow.write() as uow:
            self._audit.record(
                uow,
                action="data.csv.import",
                actor=principal,
                target_type="csv_dataset",
                target_id=spec.name,
                detail={
                    "dataset": spec.name,
                    "mode": mode,
                    "total_rows": total_rows,
                    "created_rows": created_rows,
                    "skipped_rows": skipped_rows,
                    "error_rows": error_rows,
                },
            )
        return CsvImportResultDTO(
            dataset=spec.name,
            mode=mode,
            total_rows=total_rows,
            created_rows=created_rows,
            skipped_rows=skipped_rows,
            error_rows=error_rows,
            errors=tuple(errors),
            errors_truncated=truncated,
        )

    def _parse_csv(
        self, content: str, spec: _DatasetSpec
    ) -> tuple[list[tuple[int, dict[str, str]]], list[tuple[int, str]]]:
        if not isinstance(content, str):
            raise ValidationError("CSV 内容必须是字符串")
        if content.startswith("\ufeff"):
            content = content[1:]
        if not content.strip():
            raise ValidationError("CSV 内容为空")
        reader = csv.DictReader(io.StringIO(content), skipinitialspace=True)
        if not reader.fieldnames:
            raise ValidationError("CSV 缺少表头")
        headers = [_normalize_header(name) for name in reader.fieldnames]
        if any(not name for name in headers):
            raise ValidationError("CSV 表头包含空列名")
        if len(set(headers)) != len(headers):
            raise ValidationError("CSV 表头存在重复列")
        missing = [
            name for name in spec.required_columns if name not in headers
        ]
        if missing:
            raise ValidationError(
                "CSV 缺少必填列: " + ", ".join(missing), {"columns": missing}
            )
        reader.fieldnames = headers
        rows: list[tuple[int, dict[str, str]]] = []
        parse_errors: list[tuple[int, str]] = []
        for raw in reader:
            if None in raw:
                parse_errors.append((reader.line_num, "该行列数多于表头"))
                continue
            row = {
                key: "" if value is None else str(value).strip()
                for key, value in raw.items()
                if key is not None
            }
            if not any(row.values()):
                continue
            rows.append((reader.line_num, row))
        return rows, parse_errors

    def _duplicate(self, mode: str, field: str, message: str) -> str:
        if mode == "skip_existing":
            return "skipped"
        raise _RowError(field, message)

    def _resolve_college(self, row: Mapping[str, str], lookups: CsvLookups) -> int:
        code = _required_text(row, "college_code", "学院编码")
        college_id = lookups.colleges_by_code.get(code)
        if college_id is None:
            raise _RowError("college_code", "学院不存在")
        return college_id

    def _resolve_major(self, row: Mapping[str, str], lookups: CsvLookups) -> int:
        code = _required_text(row, "major_code", "专业编码")
        major_id = lookups.majors_by_code.get(code)
        if major_id is None:
            raise _RowError("major_code", "专业不存在")
        return major_id

    def _resolve_class(self, row: Mapping[str, str], lookups: CsvLookups) -> int | None:
        code = _text(row, "class_code")
        if not code:
            return None
        class_id = lookups.classes_by_code.get(code)
        if class_id is None:
            raise _RowError("class_code", "班级不存在")
        return class_id

    def _resolve_course(self, code: str, field: str, lookups: CsvLookups) -> int:
        course_id = lookups.courses_by_code.get(code)
        if course_id is None:
            raise _RowError(field, "课程不存在")
        return course_id

    def _resolve_semester(self, row: Mapping[str, str], lookups: CsvLookups) -> int:
        code = _required_text(row, "semester_code", "学期编码")
        semester_id = lookups.semesters_by_code.get(code)
        if semester_id is None:
            raise _RowError("semester_code", "学期不存在")
        return semester_id

    def _resolve_classroom(self, row: Mapping[str, str], lookups: CsvLookups) -> int:
        building = _required_text(row, "building", "教学楼")
        room_number = _required_text(row, "room_number", "房间号")
        classroom_id = lookups.classrooms_by_key.get((building, room_number))
        if classroom_id is None:
            raise _RowError("building", "教室不存在")
        return classroom_id

    def _resolve_offering(
        self, row: Mapping[str, str], lookups: CsvLookups
    ) -> dict[str, Any]:
        semester_code = _required_text(row, "semester_code", "学期编码")
        course_code = _required_text(row, "course_code", "课程编码")
        section_no = _required_text(row, "section_no", "教学班号")
        offering = lookups.offerings_by_key.get(
            (semester_code, course_code, section_no)
        )
        if offering is None:
            raise _RowError("section_no", "教学班不存在")
        return offering

    def _resolve_teacher(
        self,
        row: Mapping[str, str],
        lookups: CsvLookups,
        *,
        employee_field: str,
        id_field: str,
        required: bool,
    ) -> int | None:
        employee_no = _text(row, employee_field)
        if employee_no:
            teacher = lookups.teachers_by_employee_no.get(employee_no)
            if teacher is None:
                raise _RowError(employee_field, "教师不存在")
            return int(teacher["teacher_id"])
        teacher_id_value = _int_value(
            row, id_field, "教师ID", required=False
        )
        if teacher_id_value is not None:
            if teacher_id_value not in lookups.teachers_by_id:
                raise _RowError(id_field, "教师不存在")
            return teacher_id_value
        if required:
            raise _RowError(employee_field, "缺少教师引用")
        return None

    def _resolve_person(self, row: Mapping[str, str], lookups: CsvLookups) -> int:
        id_number = _text(row, "person_id_number") or _text(row, "id_number")
        email = (_text(row, "person_email") or _text(row, "email")).lower()
        full_name = _text(row, "person_full_name") or _text(row, "full_name")
        identity_provided = bool(id_number or email or full_name)
        if id_number:
            if id_number in lookups.ambiguous_id_numbers:
                raise _RowError("person_id_number", "人员身份证号对应多条记录")
            person_id = lookups.persons_by_id_number.get(id_number)
            if person_id is not None:
                return person_id
        if email:
            if email in lookups.ambiguous_emails:
                raise _RowError("person_email", "人员邮箱对应多条记录")
            person_id = lookups.persons_by_email.get(email)
            if person_id is not None:
                return person_id
        if full_name:
            if full_name in lookups.ambiguous_full_names:
                raise _RowError("person_full_name", "人员姓名对应多条记录")
            person_id = lookups.persons_by_full_name.get(full_name)
            if person_id is not None:
                return person_id
        if identity_provided:
            raise _RowError("person_id_number", "找不到对应人员")
        person_id_value = _int_value(row, "person_id", "人员ID", required=False)
        if person_id_value is not None:
            if person_id_value not in lookups.persons_by_id:
                raise _RowError("person_id", "人员不存在")
            return person_id_value
        raise _RowError(
            "person_id",
            "缺少人员引用（person_id / person_id_number / person_email / person_full_name）",
        )

    def _find_existing_person(
        self, row: Mapping[str, str], lookups: CsvLookups
    ) -> int | None:
        id_number = _text(row, "id_number")
        if id_number:
            if id_number in lookups.ambiguous_id_numbers:
                raise _RowError("id_number", "身份证号对应多条人员记录")
            person_id = lookups.persons_by_id_number.get(id_number)
            if person_id is not None:
                return person_id
        email = _text(row, "email").lower()
        if email:
            if email in lookups.ambiguous_emails:
                raise _RowError("email", "邮箱对应多条人员记录")
            person_id = lookups.persons_by_email.get(email)
            if person_id is not None:
                return person_id
        person_id_value = _int_value(row, "person_id", "人员ID", required=False)
        if person_id_value is not None and person_id_value in lookups.persons_by_id:
            return person_id_value
        return None

    # ---------------------------------------------------------------- handlers
    def _import_colleges(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        code = _required_text(row, "college_code", "学院编码")
        name = _required_text(row, "college_name", "学院名称")
        if code in lookups.colleges_by_code:
            return self._duplicate(mode, "college_code", "学院编码已存在")
        result = self._organization.create_college(
            token, CreateCollegeRequest(college_code=code, college_name=name)
        )
        lookups.colleges_by_code[code] = int(result.resource_id)
        return "created"

    def _import_majors(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        code = _required_text(row, "major_code", "专业编码")
        if code in lookups.majors_by_code:
            return self._duplicate(mode, "major_code", "专业编码已存在")
        college_id = self._resolve_college(row, lookups)
        name = _required_text(row, "major_name", "专业名称")
        result = self._organization.create_major(
            token,
            CreateMajorRequest(
                college_id=college_id,
                major_code=code,
                major_name=name,
                degree=_optional_text(row, "degree"),
                duration_years=_int_value(
                    row, "duration_years", "学制", required=False, default=4
                ),
            ),
        )
        lookups.majors_by_code[code] = int(result.resource_id)
        return "created"

    def _import_classes(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        code = _required_text(row, "class_code", "班级编码")
        if code in lookups.classes_by_code:
            return self._duplicate(mode, "class_code", "班级编码已存在")
        major_id = self._resolve_major(row, lookups)
        name = _required_text(row, "class_name", "班级名称")
        result = self._organization.create_class(
            token,
            CreateClassRequest(
                major_id=major_id,
                class_code=code,
                class_name=name,
                grade_year=_int_value(
                    row, "grade_year", "年级", required=True
                ),
                expected_graduation_year=_int_value(
                    row, "expected_graduation_year", "预计毕业年份", required=False
                ),
            ),
        )
        lookups.classes_by_code[code] = int(result.resource_id)
        return "created"

    def _import_persons(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        existing = self._find_existing_person(row, lookups)
        if existing is not None:
            return self._duplicate(mode, "id_number", "人员已存在")
        full_name = _required_text(row, "full_name", "姓名")
        id_number = _optional_text(row, "id_number")
        email = _optional_text(row, "email")
        result = self._admin.create_person(
            token,
            CreatePersonRequest(
                full_name=full_name,
                gender=_optional_text(row, "gender"),
                birth_date=_date_value(row, "birth_date", "出生日期"),
                phone=_optional_text(row, "phone"),
                email=email,
                id_number=id_number,
            ),
        )
        person_id = int(result.resource_id)
        lookups.persons_by_id[person_id] = {
            "full_name": full_name,
            "id_number": id_number,
            "email": email,
            "status": "active",
        }
        if id_number:
            lookups.persons_by_id_number[id_number] = person_id
        if email:
            lookups.persons_by_email[email.strip().lower()] = person_id
        if full_name:
            if full_name in lookups.persons_by_full_name or full_name in lookups.ambiguous_full_names:
                lookups.ambiguous_full_names.add(full_name)
                lookups.persons_by_full_name.pop(full_name, None)
            else:
                lookups.persons_by_full_name[full_name] = person_id
        return "created"

    def _import_accounts(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        username = _required_text(row, "username", "用户名")
        normalized_username = username.lower()
        if normalized_username in lookups.accounts_by_username:
            return self._duplicate(mode, "username", "用户名已被使用")
        person_id = self._resolve_person(row, lookups)
        if person_id in lookups.account_person_ids:
            return self._duplicate(mode, "person_id", "该人员已拥有账号")
        password = _text(row, "password")
        if not password:
            raise _RowError("password", "新账号必须提供 password")
        result = self._admin.create_account(
            token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password=password,
                role_codes=_codes(row, "role_codes"),
            ),
        )
        lookups.accounts_by_username.add(normalized_username)
        lookups.account_person_ids.add(person_id)
        return "created"

    def _import_counselors(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        employee_no = _required_text(row, "employee_no", "工号")
        if employee_no in lookups.counselors_by_employee_no:
            return self._duplicate(mode, "employee_no", "工号已存在")
        person_id = self._resolve_person(row, lookups)
        result = self._organization.create_counselor(
            token,
            CreateCounselorRequest(
                person_id=person_id,
                employee_no=employee_no,
                title=_optional_text(row, "title"),
                hire_date=_date_value(row, "hire_date", "入职日期"),
            ),
        )
        lookups.counselors_by_employee_no[employee_no] = {
            "counselor_id": int(result.resource_id),
            "person_id": person_id,
        }
        return "created"

    def _import_teachers(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        employee_no = _required_text(row, "employee_no", "工号")
        if employee_no in lookups.teachers_by_employee_no:
            return self._duplicate(mode, "employee_no", "工号已存在")
        person_id = self._resolve_person(row, lookups)
        college_code = _optional_text(row, "college_code")
        college_id: int | None = None
        if college_code:
            college_id = lookups.colleges_by_code.get(college_code)
            if college_id is None:
                raise _RowError("college_code", "学院不存在")
        # 兼容旧 CSV 的 department 文本：只做学院名称/编码唯一匹配，不再写自由文本。
        legacy_department = _optional_text(row, "department")
        result = self._organization.create_teacher(
            token,
            CreateTeacherRequest(
                person_id=person_id,
                employee_no=employee_no,
                title=_optional_text(row, "title"),
                department=legacy_department if college_id is None else None,
                hire_date=_date_value(row, "hire_date", "入职日期"),
                college_id=college_id,
            ),
        )
        teacher_id = int(result.resource_id)
        lookups.teachers_by_employee_no[employee_no] = {
            "teacher_id": teacher_id,
            "person_id": person_id,
        }
        lookups.teachers_by_id[teacher_id] = {
            "teacher_id": teacher_id,
            "person_id": person_id,
        }
        return "created"

    def _import_students(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        student_no = _required_text(row, "student_no", "学号")
        if student_no in lookups.students_by_no:
            return self._duplicate(mode, "student_no", "学号已存在")
        person_id = self._resolve_person(row, lookups)
        existing = lookups.students_by_person_id.get(person_id)
        if existing is not None:
            return self._duplicate(mode, "person_id", "该人员已有学生档案")
        major_id = self._resolve_major(row, lookups)
        class_id = self._resolve_class(row, lookups)
        result = self._organization.create_student(
            token,
            CreateStudentRequest(
                person_id=person_id,
                student_no=student_no,
                major_id=major_id,
                admission_year=_int_value(
                    row, "admission_year", "入学年份", required=True
                ),
                initial_class_id=class_id,
                study_status=_optional_text(row, "study_status") or "active",
            ),
        )
        student_id = int(result.resource_id)
        lookups.students_by_no[student_no] = {
            "student_id": student_id,
            "person_id": person_id,
        }
        lookups.students_by_person_id[person_id] = lookups.students_by_no[student_no]
        return "created"

    def _import_courses(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        code = _required_text(row, "course_code", "课程编码")
        if code in lookups.courses_by_code:
            return self._duplicate(mode, "course_code", "课程编码已存在")
        college_id = self._resolve_college(row, lookups)
        name = _required_text(row, "course_name", "课程名称")
        result = self._teaching.create_course(
            token,
            CreateCourseRequest(
                course_code=code,
                course_name=name,
                college_id=college_id,
                credits=_decimal_value(
                    row, "credits", "学分", required=True
                ),
                total_hours=_int_value(
                    row, "total_hours", "总学时", required=True
                ),
                course_type=_optional_text(row, "course_type"),
                description=_optional_text(row, "description"),
            ),
        )
        lookups.courses_by_code[code] = int(result.resource_id)
        return "created"

    def _import_prerequisites(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        course_code = _required_text(row, "course_code", "课程编码")
        prerequisite_code = _required_text(
            row, "prerequisite_course_code", "先修课程编码"
        )
        course_id = self._resolve_course(course_code, "course_code", lookups)
        prerequisite_id = self._resolve_course(
            prerequisite_code, "prerequisite_course_code", lookups
        )
        if course_id == prerequisite_id:
            raise _RowError("prerequisite_course_code", "课程不能以自身作为先修课程")
        if (course_id, prerequisite_id) in lookups.prerequisites:
            return self._duplicate(mode, "prerequisite_course_code", "先修关系已存在")
        self._teaching.add_prerequisite(
            token,
            AddPrerequisiteRequest(
                course_id=course_id,
                prerequisite_course_id=prerequisite_id,
                min_score=_decimal_value(
                    row, "min_score", "先修最低成绩", required=False, default=Decimal("60")
                ),
            ),
        )
        lookups.prerequisites.add((course_id, prerequisite_id))
        return "created"

    def _import_semesters(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        code = _required_text(row, "semester_code", "学期编码")
        if code in lookups.semesters_by_code:
            return self._duplicate(mode, "semester_code", "学期编码已存在")
        result = self._teaching.create_semester(
            token,
            CreateSemesterRequest(
                semester_code=code,
                academic_year=_required_text(row, "academic_year", "学年"),
                term=_int_value(row, "term", "学期", required=True),
                start_date=_date_value(
                    row, "start_date", "开始日期", required=True
                ),
                end_date=_date_value(
                    row, "end_date", "结束日期", required=True
                ),
                selection_start=_date_value(row, "selection_start", "选课开始日期"),
                selection_end=_date_value(row, "selection_end", "选课结束日期"),
                grade_entry_start=_date_value(row, "grade_entry_start", "成绩录入开始日期"),
                grade_entry_end=_date_value(row, "grade_entry_end", "成绩录入结束日期"),
                is_current=_bool_value(row, "is_current", "是否当前学期"),
            ),
        )
        lookups.semesters_by_code[code] = int(result.resource_id)
        return "created"

    def _import_classrooms(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        building = _required_text(row, "building", "教学楼")
        room_number = _required_text(row, "room_number", "房间号")
        key = (building, room_number)
        if key in lookups.classrooms_by_key:
            return self._duplicate(mode, "room_number", "教室已存在")
        result = self._teaching.create_classroom(
            token,
            CreateClassroomRequest(
                building=building,
                room_number=room_number,
                capacity=_int_value(
                    row, "capacity", "容量", required=True
                ),
                room_type=_optional_text(row, "room_type"),
            ),
        )
        lookups.classrooms_by_key[key] = int(result.resource_id)
        return "created"

    def _import_offerings(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        semester_code = _required_text(row, "semester_code", "学期编码")
        course_code = _required_text(row, "course_code", "课程编码")
        section_no = _required_text(row, "section_no", "教学班号")
        key = (semester_code, course_code, section_no)
        if key in lookups.offerings_by_key:
            return self._duplicate(mode, "section_no", "同一学期同一课程的教学班号已存在")
        semester_id = self._resolve_semester(row, lookups)
        course_id = self._resolve_course(course_code, "course_code", lookups)
        primary_teacher_id = self._resolve_teacher(
            row,
            lookups,
            employee_field="primary_teacher_employee_no",
            id_field="primary_teacher_id",
            required=False,
        )
        result = self._teaching.create_offering(
            token,
            CreateOfferingRequest(
                semester_id=semester_id,
                course_id=course_id,
                section_no=section_no,
                capacity=_int_value(
                    row, "capacity", "容量", required=True
                ),
                primary_teacher_id=primary_teacher_id,
                usual_weight_percent=_int_value(
                    row,
                    "usual_weight_percent",
                    "平时成绩比例",
                    required=False,
                    default=40,
                ),
                exam_weight_percent=_int_value(
                    row,
                    "exam_weight_percent",
                    "考试成绩比例",
                    required=False,
                    default=60,
                ),
                min_students=_int_value(
                    row, "min_students", "最少开班人数", required=False, default=0
                ),
                exam_type=_optional_text(row, "exam_type"),
                remark=_optional_text(row, "remark"),
            ),
        )
        offering_id = int(result.resource_id)
        lookups.offerings_by_key[key] = {
            "offering_id": offering_id,
            "semester_id": semester_id,
            "course_id": course_id,
        }
        if primary_teacher_id is not None:
            lookups.offering_teachers.add((offering_id, primary_teacher_id))
        return "created"

    def _import_offering_teachers(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        offering = self._resolve_offering(row, lookups)
        offering_id = int(offering["offering_id"])
        teacher_id = self._resolve_teacher(
            row,
            lookups,
            employee_field="teacher_employee_no",
            id_field="teacher_id",
            required=True,
        )
        assert teacher_id is not None
        if (offering_id, teacher_id) in lookups.offering_teachers:
            return self._duplicate(mode, "teacher_employee_no", "该教师已聘任到教学班")
        self._teaching.assign_offering_teacher(
            token,
            AssignOfferingTeacherRequest(
                offering_id=offering_id,
                teacher_id=teacher_id,
                teaching_role=_optional_text(row, "teaching_role") or "lecturer",
                workload_hours=_decimal_value(
                    row, "workload_hours", "工作量", required=False, default=Decimal("0")
                ),
                make_primary=_bool_value(row, "is_primary", "是否主讲"),
            ),
        )
        lookups.offering_teachers.add((offering_id, teacher_id))
        return "created"

    def _import_schedules(
        self, row: Mapping[str, str], lookups: CsvLookups, mode: str, token: str
    ) -> str:
        offering = self._resolve_offering(row, lookups)
        offering_id = int(offering["offering_id"])
        classroom_id = self._resolve_classroom(row, lookups)
        weekday = _int_value(row, "weekday", "星期", required=True)
        start_period = _int_value(
            row, "start_period", "开始节次", required=True
        )
        start_week = _int_value(
            row, "start_week", "开始周", required=True
        )
        schedule_key = (offering_id, weekday, start_period, start_week)
        if schedule_key in lookups.schedules:
            return self._duplicate(mode, "start_week", "该排课时间已存在")
        self._teaching.create_schedule(
            token,
            CreateScheduleRequest(
                offering_id=offering_id,
                classroom_id=classroom_id,
                weekday=weekday,
                start_period=start_period,
                end_period=_int_value(
                    row, "end_period", "结束节次", required=True
                ),
                start_week=start_week,
                end_week=_int_value(
                    row, "end_week", "结束周", required=True
                ),
                schedule_type=_optional_text(row, "schedule_type") or "lecture",
            ),
        )
        lookups.schedules.add(schedule_key)
        return "created"
