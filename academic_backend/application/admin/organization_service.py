"""管理员应用服务：组织架构、人员档案与当前归属。"""

from __future__ import annotations

from datetime import date

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.domain.organization import rules as organization_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.organization_queries import (
    OrganizationQueryService,
)
from academic_backend.infrastructure.query_services.timetable_queries import (
    TimetableQueryService,
)
from academic_backend.infrastructure.repositories.identity import IdentityRepository
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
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
from academic_backend.interfaces.dto.timetable import StudentAffiliationDTO
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class OrganizationAdminService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        audit_service: AuditService,
        config: AppConfig,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._audit = audit_service
        self._config = config

    def _principal(self, token: str, permission: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, permission)
        return principal

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    # ---------------------------------------------------------------- college
    def create_college(self, token: str, request: CreateCollegeRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.COLLEGE_MANAGE)
        code_check = organization_rules.validate_code(request.college_code, "学院编码")
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.college_name.strip():
            raise ValidationError("学院名称不能为空")
        code = request.college_code.strip()
        with self._uow.write() as uow:
            repo = OrganizationRepository(uow)
            if repo.get_college_by_code(code) is not None:
                raise ConflictError("学院编码已存在")
            college_id = repo.insert_college(code, request.college_name.strip())
            audit_id = self._audit.record(
                uow,
                action="organization.college.create",
                actor=principal,
                target_type="college",
                target_id=college_id,
                detail={"college_code": code},
            )
        return OperationResult(
            operation="organization.college.create",
            resource_type="college",
            resource_id=college_id,
            status="created",
            audit_id=audit_id,
        )

    def list_colleges(self, token: str, request: CollegeQueryRequest) -> PageResult[CollegeDTO]:
        self._principal(token, PermissionCode.COLLEGE_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_colleges(request)

    # ------------------------------------------------------------------ major
    def create_major(self, token: str, request: CreateMajorRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.MAJOR_MANAGE)
        code_check = organization_rules.validate_code(request.major_code, "专业编码")
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.major_name.strip():
            raise ValidationError("专业名称不能为空")
        code = request.major_code.strip()
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            college = org_repo.get_college(request.college_id)
            if college is None or college.status != "active":
                raise NotFoundError("学院不存在或不可用", {"college_id": request.college_id})
            if org_repo.get_major_by_code(code) is not None:
                raise ConflictError("专业编码已存在")
            year_check = organization_rules.validate_years(
                date.today().year, None, request.duration_years
            )
            if not year_check.allowed:
                raise ValidationError(year_check.reason)
            major_id = org_repo.insert_major(
                request.college_id,
                code,
                request.major_name.strip(),
                request.degree,
                request.duration_years,
            )
            audit_id = self._audit.record(
                uow,
                action="organization.major.create",
                actor=principal,
                target_type="major",
                target_id=major_id,
                detail={"major_code": code, "college_id": request.college_id},
            )
        return OperationResult(
            operation="organization.major.create",
            resource_type="major",
            resource_id=major_id,
            status="created",
            audit_id=audit_id,
        )

    def list_majors(self, token: str, request: MajorQueryRequest) -> PageResult[MajorDTO]:
        self._principal(token, PermissionCode.MAJOR_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_majors(request)

    # ------------------------------------------------------------------ class
    def create_class(self, token: str, request: CreateClassRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.CLASS_MANAGE)
        code_check = organization_rules.validate_code(request.class_code, "班级编码")
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.class_name.strip():
            raise ValidationError("班级名称不能为空")
        code = request.class_code.strip()
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            major = org_repo.get_major(request.major_id)
            if major is None or major.status != "active":
                raise NotFoundError("专业不存在或不可用", {"major_id": request.major_id})
            if org_repo.get_class_by_code(code) is not None:
                raise ConflictError("班级编码已存在")
            expected = request.expected_graduation_year
            if expected is None:
                expected = request.grade_year + major.duration_years
            year_check = organization_rules.validate_years(
                request.grade_year, expected, major.duration_years
            )
            if not year_check.allowed:
                raise ValidationError(year_check.reason)
            class_id = org_repo.insert_class(
                request.major_id,
                code,
                request.class_name.strip(),
                request.grade_year,
                expected,
            )
            audit_id = self._audit.record(
                uow,
                action="organization.class.create",
                actor=principal,
                target_type="class_group",
                target_id=class_id,
                detail={"class_code": code, "major_id": request.major_id},
            )
        return OperationResult(
            operation="organization.class.create",
            resource_type="class_group",
            resource_id=class_id,
            status="created",
            audit_id=audit_id,
        )

    def list_classes(self, token: str, request: ClassQueryRequest) -> PageResult[ClassGroupDTO]:
        self._principal(token, PermissionCode.CLASS_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_classes(request)

    def get_class(self, token: str, class_id: int) -> ClassGroupDTO:
        self._principal(token, PermissionCode.CLASS_MANAGE)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).get_class(class_id)

    # ---------------------------------------------------------------- student
    def create_student(self, token: str, request: CreateStudentRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.STUDENT_MANAGE)
        number_check = organization_rules.validate_number(request.student_no, "学号")
        if not number_check.allowed:
            raise ValidationError(number_check.reason)
        if request.admission_year < 1900 or request.admission_year > 2200:
            raise ValidationError("入学年份不合法")
        if request.study_status not in organization_rules.STUDY_STATUSES:
            raise ValidationError("学籍状态不合法")
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            identity_repo = IdentityRepository(uow)
            person = identity_repo.get_person(request.person_id)
            if person is None or person.status != "active":
                raise NotFoundError("人员不存在或不可用", {"person_id": request.person_id})
            if org_repo.get_student_by_person(request.person_id) is not None:
                raise ConflictError("该人员已有学生档案")
            if org_repo.get_student_by_no(request.student_no.strip()) is not None:
                raise ConflictError("学号已存在")
            major = org_repo.get_major(request.major_id)
            if major is None or major.status != "active":
                raise NotFoundError("专业不存在或不可用", {"major_id": request.major_id})
            if request.initial_class_id is not None:
                class_group = org_repo.get_class(request.initial_class_id)
                if class_group is None:
                    raise NotFoundError("班级不存在", {"class_id": request.initial_class_id})
                if class_group.major_id != request.major_id:
                    raise BusinessRuleError("初始班级不属于学生专业")
                membership_check = organization_rules.validate_membership_target(
                    "active", class_group.status
                )
                if not membership_check.allowed:
                    raise BusinessRuleError(membership_check.reason)
            student_id = org_repo.insert_student(
                request.person_id,
                request.student_no.strip(),
                request.major_id,
                request.admission_year,
                request.initial_class_id,
                request.study_status,
            )
            if request.initial_class_id is not None:
                org_repo.insert_membership(
                    student_id,
                    request.initial_class_id,
                    date.today(),
                    "入学编班",
                )
            audit_id = self._audit.record(
                uow,
                action="organization.student.create",
                actor=principal,
                target_type="student",
                target_id=student_id,
                detail={"student_no": request.student_no.strip(), "major_id": request.major_id},
            )
        return OperationResult(
            operation="organization.student.create",
            resource_type="student",
            resource_id=student_id,
            status="created",
            audit_id=audit_id,
        )

    def list_students(self, token: str, request: StudentQueryRequest) -> PageResult[StudentDTO]:
        self._principal(token, PermissionCode.STUDENT_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_students(request)

    def get_student(self, token: str, student_id: int) -> StudentDTO:
        self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).get_student(student_id)

    def get_student_profile(self, token: str, student_id: int) -> StudentProfileDTO:
        self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).get_student_profile(student_id)

    def update_student_status(
        self, token: str, request: UpdateStudentStatusRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            student = org_repo.get_student(request.student_id)
            if student is None:
                raise NotFoundError("学生不存在", {"student_id": request.student_id})
            transition = organization_rules.can_change_study_status(
                student.study_status, request.study_status
            )
            if not transition.allowed:
                raise BusinessRuleError(transition.reason)
            if student.study_status == request.study_status:
                return OperationResult(
                    operation="organization.student.status",
                    resource_type="student",
                    resource_id=student.student_id,
                    status="unchanged",
                )
            graduation_date = date.today() if request.study_status == "graduated" else None
            org_repo.update_student_study_status(
                student.student_id, request.study_status, graduation_date
            )
            audit_id = self._audit.record(
                uow,
                action="organization.student.status",
                actor=principal,
                target_type="student",
                target_id=student.student_id,
                detail={
                    "from": student.study_status,
                    "to": request.study_status,
                    "reason": request.reason,
                },
            )
        return OperationResult(
            operation="organization.student.status",
            resource_type="student",
            resource_id=student.student_id,
            status="updated",
            audit_id=audit_id,
        )

    def change_student_class(
        self, token: str, request: ChangeStudentClassRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            student = org_repo.get_student(request.student_id)
            if student is None:
                raise NotFoundError("学生不存在", {"student_id": request.student_id})
            class_group = org_repo.get_class(request.class_id)
            if class_group is None:
                raise NotFoundError("班级不存在", {"class_id": request.class_id})
            if class_group.major_id != student.major_id:
                raise BusinessRuleError("目标班级不属于学生专业")
            if student.current_class_id == request.class_id:
                return OperationResult(
                    operation="organization.student.change_class",
                    resource_type="student",
                    resource_id=student.student_id,
                    status="unchanged",
                )
            membership_check = organization_rules.validate_membership_target(
                student.study_status, class_group.status
            )
            if not membership_check.allowed:
                raise BusinessRuleError(membership_check.reason)
            effective_date = request.effective_date or date.today()
            org_repo.close_current_memberships(student.student_id, effective_date)
            org_repo.insert_membership(
                student.student_id,
                class_group.class_id,
                effective_date,
                request.reason or "班级变更",
            )
            org_repo.update_student_current_class(student.student_id, class_group.class_id)
            audit_id = self._audit.record(
                uow,
                action="organization.student.change_class",
                actor=principal,
                target_type="student",
                target_id=student.student_id,
                detail={
                    "from_class_id": student.current_class_id,
                    "to_class_id": class_group.class_id,
                    "reason": request.reason,
                },
            )
        return OperationResult(
            operation="organization.student.change_class",
            resource_type="student",
            resource_id=student.student_id,
            status="updated",
            audit_id=audit_id,
        )

    def list_memberships(self, token: str, student_id: int) -> list[StudentClassMembershipDTO]:
        self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_memberships(student_id)

    # -------------------------------------------------------------- counselor
    def create_counselor(self, token: str, request: CreateCounselorRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.COUNSELOR_MANAGE)
        number_check = organization_rules.validate_number(request.employee_no, "工号")
        if not number_check.allowed:
            raise ValidationError(number_check.reason)
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            person = IdentityRepository(uow).get_person(request.person_id)
            if person is None or person.status != "active":
                raise NotFoundError("人员不存在或不可用", {"person_id": request.person_id})
            if org_repo.get_counselor_by_person(request.person_id) is not None:
                raise ConflictError("该人员已有辅导员档案")
            if org_repo.get_counselor_by_employee_no(request.employee_no.strip()) is not None:
                raise ConflictError("工号已存在")
            counselor_id = org_repo.insert_counselor(
                request.person_id,
                request.employee_no.strip(),
                request.title,
                request.hire_date,
            )
            audit_id = self._audit.record(
                uow,
                action="organization.counselor.create",
                actor=principal,
                target_type="counselor",
                target_id=counselor_id,
                detail={"employee_no": request.employee_no.strip()},
            )
        return OperationResult(
            operation="organization.counselor.create",
            resource_type="counselor",
            resource_id=counselor_id,
            status="created",
            audit_id=audit_id,
        )

    def list_counselors(
        self, token: str, request: CounselorQueryRequest
    ) -> PageResult[CounselorDTO]:
        self._principal(token, PermissionCode.COUNSELOR_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_counselors(request)

    def assign_counselor(
        self, token: str, request: AssignCounselorRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.CLASS_MANAGE)
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            class_group = org_repo.get_class(request.class_id)
            if class_group is None:
                raise NotFoundError("班级不存在", {"class_id": request.class_id})
            counselor = org_repo.get_counselor(request.counselor_id)
            if counselor is None:
                raise NotFoundError("辅导员不存在", {"counselor_id": request.counselor_id})
            check = organization_rules.validate_counselor_assignment(
                counselor.status, class_group.status
            )
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            current = org_repo.get_current_counselor_assignment(request.class_id)
            if current is not None and current.counselor_id == request.counselor_id:
                return OperationResult(
                    operation="organization.counselor.assign",
                    resource_type="class_group",
                    resource_id=request.class_id,
                    status="unchanged",
                )
            effective_date = request.effective_date or date.today()
            org_repo.close_current_counselor_assignments(request.class_id, effective_date)
            org_repo.insert_counselor_assignment(
                request.counselor_id,
                request.class_id,
                effective_date,
                request.reason or "辅导员负责",
            )
            audit_id = self._audit.record(
                uow,
                action="organization.counselor.assign",
                actor=principal,
                target_type="class_group",
                target_id=request.class_id,
                detail={
                    "counselor_id": request.counselor_id,
                    "previous_counselor_id": current.counselor_id if current else None,
                    "reason": request.reason,
                },
            )
        return OperationResult(
            operation="organization.counselor.assign",
            resource_type="class_group",
            resource_id=request.class_id,
            status="updated",
            audit_id=audit_id,
        )

    def list_assignments(self, token: str, class_id: int) -> list[CounselorAssignmentDTO]:
        self._principal(token, PermissionCode.CLASS_MANAGE)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_assignments(class_id)

    # ---------------------------------------------------------------- teacher
    def create_teacher(self, token: str, request: CreateTeacherRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.TEACHER_MANAGE)
        number_check = organization_rules.validate_number(request.employee_no, "工号")
        if not number_check.allowed:
            raise ValidationError(number_check.reason)
        with self._uow.write() as uow:
            org_repo = OrganizationRepository(uow)
            person = IdentityRepository(uow).get_person(request.person_id)
            if person is None or person.status != "active":
                raise NotFoundError("人员不存在或不可用", {"person_id": request.person_id})
            if org_repo.get_teacher_by_person(request.person_id) is not None:
                raise ConflictError("该人员已有教师档案")
            if org_repo.get_teacher_by_employee_no(request.employee_no.strip()) is not None:
                raise ConflictError("工号已存在")
            college_id = request.college_id
            legacy_department = (request.department or "").strip() or None
            # 兼容仍传 department 文本的旧调用方：只接受可唯一匹配的学院名称/编码，
            # 不再把自由文本写进关系字段；新调用方应直接传 college_id。
            if college_id is None and legacy_department:
                matches = org_repo.find_colleges_by_name_or_code(legacy_department)
                if not matches:
                    raise ValidationError(
                        "所属院系不存在，请传入有效的 college_id",
                        {"department": legacy_department},
                    )
                if len(matches) > 1:
                    raise ValidationError(
                        "所属院系名称不唯一，请传入 college_id",
                        {"department": legacy_department},
                    )
                college_id = matches[0].college_id
            if college_id is not None:
                college = org_repo.get_college(college_id)
                if college is None or college.status != "active":
                    raise NotFoundError("学院不存在或不可用", {"college_id": college_id})
            teacher_id = org_repo.insert_teacher(
                request.person_id,
                request.employee_no.strip(),
                request.title,
                college_id,
                request.hire_date,
            )
            audit_id = self._audit.record(
                uow,
                action="organization.teacher.create",
                actor=principal,
                target_type="teacher",
                target_id=teacher_id,
                detail={
                    "employee_no": request.employee_no.strip(),
                    "college_id": college_id,
                },
            )
        return OperationResult(
            operation="organization.teacher.create",
            resource_type="teacher",
            resource_id=teacher_id,
            status="created",
            audit_id=audit_id,
        )

    def list_teachers(self, token: str, request: TeacherQueryRequest) -> PageResult[TeacherDTO]:
        self._principal(token, PermissionCode.TEACHER_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).list_teachers(request)

    def student_affiliation(self, token: str, student_id: int) -> StudentAffiliationDTO:
        self._principal(token, PermissionCode.STUDENT_MANAGE)
        with self._uow.read() as uow:
            return TimetableQueryService(uow).student_affiliation(student_id)
