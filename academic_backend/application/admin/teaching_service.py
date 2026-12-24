"""管理员应用服务：课程、学期、教室、开课、聘任与排课。"""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation

from academic_backend.application.auth.service import AuthService
from academic_backend.application.classroom.service import (
    cancel_reservations_for_schedule,
)
from academic_backend.config.settings import AppConfig
from academic_backend.domain.organization import rules as organization_rules
from academic_backend.domain.teaching import rules as teaching_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.teaching_queries import TeachingQueryService
from academic_backend.infrastructure.query_services.timetable_queries import (
    TimetableQueryService,
)
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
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
from academic_backend.interfaces.dto.timetable import (
    ClassroomTimetableRequest,
    TimetableEntryDTO,
    TimetableQueryRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class TeachingAdminService:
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

    @staticmethod
    def _decimal(value: object, label: str) -> Decimal:
        try:
            parsed = value if isinstance(value, Decimal) else Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise ValidationError(f"{label}必须是十进制数") from None
        if not parsed.is_finite():
            raise ValidationError(f"{label}必须是有限值")
        return parsed

    # ----------------------------------------------------------------- course
    def create_course(self, token: str, request: CreateCourseRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.COURSE_MANAGE)
        code_check = organization_rules.validate_code(request.course_code, "课程编码")
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.course_name.strip():
            raise ValidationError("课程名称不能为空")
        credits = self._decimal(request.credits, "学分")
        credit_check = teaching_rules.validate_credits(credits)
        if not credit_check.allowed:
            raise ValidationError(credit_check.reason)
        hour_check = teaching_rules.validate_hours(request.total_hours)
        if not hour_check.allowed:
            raise ValidationError(hour_check.reason)
        code = request.course_code.strip()
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            college = OrganizationRepository(uow).get_college(request.college_id)
            if college is None or college.status != "active":
                raise NotFoundError("学院不存在或不可用", {"college_id": request.college_id})
            if repo.get_course_by_code(code) is not None:
                raise ConflictError("课程编码已存在")
            course_id = repo.insert_course(
                course_code=code,
                course_name=request.course_name.strip(),
                college_id=request.college_id,
                credits=credits,
                total_hours=request.total_hours,
                course_type=request.course_type,
                description=request.description,
            )
            audit_id = self._audit.record(
                uow,
                action="teaching.course.create",
                actor=principal,
                target_type="course",
                target_id=course_id,
                detail={"course_code": code},
            )
        return OperationResult(
            operation="teaching.course.create",
            resource_type="course",
            resource_id=course_id,
            status="created",
            audit_id=audit_id,
        )

    def list_courses(self, token: str, request: CourseQueryRequest) -> PageResult[CourseDTO]:
        self._principal(token, PermissionCode.COURSE_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_courses(request)

    def get_course(self, token: str, course_id: int) -> CourseDTO:
        self._principal(token, PermissionCode.COURSE_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).get_course(course_id)

    def add_prerequisite(self, token: str, request: AddPrerequisiteRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.COURSE_MANAGE)
        if request.course_id == request.prerequisite_course_id:
            raise BusinessRuleError("课程不能以自身作为先修课程")
        min_score = self._decimal(request.min_score, "先修最低成绩")
        if min_score < 0 or min_score > 100:
            raise ValidationError("先修最低成绩必须在 0-100 之间")
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            course = repo.get_course(request.course_id)
            if course is None:
                raise NotFoundError("课程不存在", {"course_id": request.course_id})
            prerequisite = repo.get_course(request.prerequisite_course_id)
            if prerequisite is None:
                raise NotFoundError(
                    "先修课程不存在", {"course_id": request.prerequisite_course_id}
                )
            if repo.get_prerequisite(request.course_id, request.prerequisite_course_id) is not None:
                raise ConflictError("先修关系已存在")
            prerequisite_id = repo.insert_prerequisite(
                request.course_id, request.prerequisite_course_id, min_score
            )
            audit_id = self._audit.record(
                uow,
                action="teaching.prerequisite.create",
                actor=principal,
                target_type="prerequisite",
                target_id=prerequisite_id,
                detail={
                    "course_id": request.course_id,
                    "prerequisite_course_id": request.prerequisite_course_id,
                },
            )
        return OperationResult(
            operation="teaching.prerequisite.create",
            resource_type="prerequisite",
            resource_id=prerequisite_id,
            status="created",
            audit_id=audit_id,
        )

    def list_prerequisites(self, token: str, course_id: int) -> list[PrerequisiteDTO]:
        self._principal(token, PermissionCode.COURSE_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_prerequisites(course_id)

    # --------------------------------------------------------------- semester
    def create_semester(self, token: str, request: CreateSemesterRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.SEMESTER_MANAGE)
        code_check = organization_rules.validate_code(request.semester_code, "学期编码")
        if not code_check.allowed:
            raise ValidationError(code_check.reason)
        if not request.academic_year.strip():
            raise ValidationError("学年不能为空")
        if request.term not in (1, 2):
            raise ValidationError("学期只能为第 1 或第 2 学期")
        date_check = teaching_rules.validate_semester_dates(
            start_date=request.start_date,
            end_date=request.end_date,
            selection_start=request.selection_start,
            selection_end=request.selection_end,
            grade_entry_start=request.grade_entry_start,
            grade_entry_end=request.grade_entry_end,
        )
        if not date_check.allowed:
            raise ValidationError(date_check.reason)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            if repo.get_semester_by_code(request.semester_code.strip()) is not None:
                raise ConflictError("学期编码已存在")
            if request.is_current:
                repo.clear_current_semesters()
            semester_id = repo.insert_semester(
                semester_code=request.semester_code.strip(),
                academic_year=request.academic_year.strip(),
                term=request.term,
                start_date=request.start_date,
                end_date=request.end_date,
                selection_start=request.selection_start,
                selection_end=request.selection_end,
                grade_entry_start=request.grade_entry_start,
                grade_entry_end=request.grade_entry_end,
                is_current=request.is_current,
            )
            audit_id = self._audit.record(
                uow,
                action="teaching.semester.create",
                actor=principal,
                target_type="semester",
                target_id=semester_id,
                detail={"semester_code": request.semester_code.strip()},
            )
        return OperationResult(
            operation="teaching.semester.create",
            resource_type="semester",
            resource_id=semester_id,
            status="created",
            audit_id=audit_id,
        )

    def list_semesters(
        self, token: str, request: SemesterQueryRequest
    ) -> PageResult[SemesterDTO]:
        self._principal(token, PermissionCode.SEMESTER_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_semesters(request)

    def get_semester(self, token: str, semester_id: int) -> SemesterDTO:
        self._principal(token, PermissionCode.SEMESTER_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).get_semester(semester_id)

    def get_current_semester(self, token: str) -> SemesterDTO | None:
        # The current semester is shared, read-only context for every signed-in
        # role (timetable, course selection, counselor reports and top bar).
        # Mutating it still requires SEMESTER_MANAGE.
        self._auth.authenticate(token)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).get_current_semester()

    def update_semester_status(
        self, token: str, request: UpdateSemesterStatusRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.SEMESTER_MANAGE)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            semester = repo.get_semester(request.semester_id)
            if semester is None:
                raise NotFoundError("学期不存在", {"semester_id": request.semester_id})
            transition = teaching_rules.can_change_semester_status(
                semester.status, request.status
            )
            if not transition.allowed:
                raise BusinessRuleError(transition.reason)
            repo.update_semester_status(semester.semester_id, request.status)
            audit_id = self._audit.record(
                uow,
                action="teaching.semester.status",
                actor=principal,
                target_type="semester",
                target_id=semester.semester_id,
                detail={"from": semester.status, "to": request.status},
            )
        return OperationResult(
            operation="teaching.semester.status",
            resource_type="semester",
            resource_id=semester.semester_id,
            status="updated",
            audit_id=audit_id,
        )

    def set_current_semester(
        self, token: str, request: SetCurrentSemesterRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.SEMESTER_MANAGE)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            semester = repo.get_semester(request.semester_id)
            if semester is None:
                raise NotFoundError("学期不存在", {"semester_id": request.semester_id})
            if semester.status == "archived":
                raise BusinessRuleError("已归档学期不能设为当前学期")
            repo.clear_current_semesters()
            repo.set_current_semester(semester.semester_id)
            audit_id = self._audit.record(
                uow,
                action="teaching.semester.set_current",
                actor=principal,
                target_type="semester",
                target_id=semester.semester_id,
            )
        return OperationResult(
            operation="teaching.semester.set_current",
            resource_type="semester",
            resource_id=semester.semester_id,
            status="updated",
            audit_id=audit_id,
        )

    # -------------------------------------------------------------- classroom
    def create_classroom(self, token: str, request: CreateClassroomRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.CLASSROOM_MANAGE)
        if not request.building.strip() or not request.room_number.strip():
            raise ValidationError("教学楼和房间号不能为空")
        if request.capacity <= 0:
            raise ValidationError("教室容量必须大于 0")
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            building = request.building.strip()
            room_number = request.room_number.strip()
            if repo.get_classroom_by_room(building, room_number) is not None:
                raise ConflictError("教室已存在")
            classroom_id = repo.insert_classroom(
                building, room_number, request.capacity, request.room_type
            )
            audit_id = self._audit.record(
                uow,
                action="teaching.classroom.create",
                actor=principal,
                target_type="classroom",
                target_id=classroom_id,
            )
        return OperationResult(
            operation="teaching.classroom.create",
            resource_type="classroom",
            resource_id=classroom_id,
            status="created",
            audit_id=audit_id,
        )

    def list_classrooms(
        self, token: str, request: ClassroomQueryRequest
    ) -> PageResult[ClassroomDTO]:
        self._principal(token, PermissionCode.CLASSROOM_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_classrooms(request)

    # --------------------------------------------------------------- offering
    def create_offering(self, token: str, request: CreateOfferingRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.OFFERING_MANAGE)
        if not request.section_no.strip():
            raise ValidationError("教学班号不能为空")
        check = teaching_rules.validate_offering(
            capacity=request.capacity,
            min_students=request.min_students,
            usual_weight_percent=request.usual_weight_percent,
            exam_weight_percent=request.exam_weight_percent,
        )
        if not check.allowed:
            raise ValidationError(check.reason)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            semester = repo.get_semester(request.semester_id)
            if semester is None:
                raise NotFoundError("学期不存在", {"semester_id": request.semester_id})
            if semester.status not in {"planned", "active"}:
                raise BusinessRuleError("只能在计划中或进行中的学期开课")
            course = repo.get_course(request.course_id)
            if course is None or course.status != "active":
                raise NotFoundError("课程不存在或不可用", {"course_id": request.course_id})
            section_no = request.section_no.strip()
            if repo.get_offering_by_section(request.semester_id, request.course_id, section_no) is not None:
                raise ConflictError("同一学期同一课程的教学班号已存在")
            if request.primary_teacher_id is not None:
                teacher = OrganizationRepository(uow).get_teacher(request.primary_teacher_id)
                if teacher is None or teacher.status != "active":
                    raise NotFoundError(
                        "教师不存在或不可用", {"teacher_id": request.primary_teacher_id}
                    )
            offering_id = repo.insert_offering(
                semester_id=request.semester_id,
                course_id=request.course_id,
                section_no=section_no,
                capacity=request.capacity,
                primary_teacher_id=request.primary_teacher_id,
                usual_weight_percent=request.usual_weight_percent,
                exam_weight_percent=request.exam_weight_percent,
                min_students=request.min_students,
                exam_type=request.exam_type,
                course_code_snapshot=course.course_code,
                course_name_snapshot=course.course_name,
                credits_snapshot=course.credits,
                course_type_snapshot=course.course_type,
                remark=request.remark,
            )
            if request.primary_teacher_id is not None:
                repo.insert_offering_teacher(
                    offering_id,
                    request.primary_teacher_id,
                    "lecturer",
                    Decimal("0"),
                    principal.account_id,
                )
            audit_id = self._audit.record(
                uow,
                action="teaching.offering.create",
                actor=principal,
                target_type="course_offering",
                target_id=offering_id,
                detail={"course_id": request.course_id, "section_no": section_no},
            )
        return OperationResult(
            operation="teaching.offering.create",
            resource_type="course_offering",
            resource_id=offering_id,
            status="created",
            audit_id=audit_id,
        )

    def list_offerings(
        self, token: str, request: OfferingQueryRequest
    ) -> PageResult[OfferingDTO]:
        self._principal(token, PermissionCode.OFFERING_MANAGE)
        self._page(request.page)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_offerings(request)

    def get_offering(self, token: str, offering_id: int) -> OfferingDTO:
        self._principal(token, PermissionCode.OFFERING_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).get_offering(offering_id)

    def get_offering_detail(self, token: str, offering_id: int) -> OfferingDetailDTO:
        self._principal(token, PermissionCode.OFFERING_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).get_offering_detail(offering_id)

    def update_offering_status(
        self, token: str, request: UpdateOfferingStatusRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.OFFERING_MANAGE)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            offering = repo.get_offering(request.offering_id)
            if offering is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            transition = teaching_rules.can_change_offering_status(
                offering.status, request.status
            )
            if not transition.allowed:
                raise BusinessRuleError(transition.reason)
            if request.status == "open":
                if offering.primary_teacher_id is None:
                    raise BusinessRuleError("发布教学班前必须先设置主讲教师")
                teacher = OrganizationRepository(uow).get_teacher(offering.primary_teacher_id)
                if teacher is None or teacher.status != "active":
                    raise BusinessRuleError("主讲教师不可用")
            repo.update_offering_status(offering.offering_id, request.status)
            audit_id = self._audit.record(
                uow,
                action="teaching.offering.status",
                actor=principal,
                target_type="course_offering",
                target_id=offering.offering_id,
                detail={"from": offering.status, "to": request.status},
            )
        return OperationResult(
            operation="teaching.offering.status",
            resource_type="course_offering",
            resource_id=offering.offering_id,
            status="updated",
            audit_id=audit_id,
        )

    def assign_offering_teacher(
        self, token: str, request: AssignOfferingTeacherRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.OFFERING_TEACHER_MANAGE)
        if request.teaching_role not in teaching_rules.TEACHING_ROLES:
            raise ValidationError("教学角色不合法")
        workload = self._decimal(request.workload_hours, "工作量")
        if workload < 0:
            raise ValidationError("工作量不能为负数")
        with self._uow.write() as uow:
            teaching_repo = TeachingRepository(uow)
            offering = teaching_repo.get_offering(request.offering_id)
            if offering is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            if offering.status in {"cancelled", "finished"}:
                raise BusinessRuleError("已取消或已结束的教学班不能再聘任教师")
            teacher = OrganizationRepository(uow).get_teacher(request.teacher_id)
            if teacher is None or teacher.status != "active":
                raise NotFoundError("教师不存在或不可用", {"teacher_id": request.teacher_id})
            existing = teaching_repo.get_offering_teacher(
                request.offering_id, request.teacher_id
            )
            if existing is None:
                teaching_repo.insert_offering_teacher(
                    request.offering_id,
                    request.teacher_id,
                    request.teaching_role,
                    workload,
                    principal.account_id,
                )
            else:
                teaching_repo.update_offering_teacher(
                    existing.offering_teacher_id, request.teaching_role, workload
                )
            if request.make_primary:
                teaching_repo.update_offering_primary_teacher(
                    request.offering_id, request.teacher_id
                )
            audit_id = self._audit.record(
                uow,
                action="teaching.offering.teacher_assign",
                actor=principal,
                target_type="course_offering",
                target_id=request.offering_id,
                detail={
                    "teacher_id": request.teacher_id,
                    "teaching_role": request.teaching_role,
                    "make_primary": request.make_primary,
                },
            )
        return OperationResult(
            operation="teaching.offering.teacher_assign",
            resource_type="course_offering",
            resource_id=request.offering_id,
            status="updated",
            audit_id=audit_id,
        )

    def list_offering_teachers(
        self, token: str, offering_id: int
    ) -> list[OfferingTeacherDTO]:
        self._principal(token, PermissionCode.OFFERING_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_offering_teachers(offering_id)

    # --------------------------------------------------------------- schedule
    def create_schedule(self, token: str, request: CreateScheduleRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.SCHEDULE_MANAGE)
        check = teaching_rules.validate_schedule(
            weekday=request.weekday,
            start_period=request.start_period,
            end_period=request.end_period,
            start_week=request.start_week,
            end_week=request.end_week,
        )
        if not check.allowed:
            raise ValidationError(check.reason)
        with self._uow.write() as uow:
            repo = TeachingRepository(uow)
            offering = repo.get_offering(request.offering_id)
            if offering is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            if offering.status not in {"draft", "open"}:
                raise BusinessRuleError("只有草稿或开放状态的教学班可以排课")
            classroom = repo.get_classroom(request.classroom_id)
            if classroom is None or classroom.status != "active":
                raise NotFoundError("教室不存在或不可用", {"classroom_id": request.classroom_id})

            classroom_conflicts = repo.list_classroom_conflicts(
                classroom_id=classroom.classroom_id,
                semester_id=offering.semester_id,
                weekday=request.weekday,
                start_period=request.start_period,
                end_period=request.end_period,
                start_week=request.start_week,
                end_week=request.end_week,
            )
            if classroom_conflicts:
                raise BusinessRuleError(
                    "教室在该时间段已被占用",
                    {"conflicts": [row["offering_id"] for row in classroom_conflicts]},
                )

            teacher_ids = set(repo.list_offering_teacher_ids(offering.offering_id))
            if offering.primary_teacher_id is not None:
                teacher_ids.add(offering.primary_teacher_id)
            for teacher_id in sorted(teacher_ids):
                conflicts = repo.list_teacher_conflicts(
                    teacher_id=teacher_id,
                    semester_id=offering.semester_id,
                    weekday=request.weekday,
                    start_period=request.start_period,
                    end_period=request.end_period,
                    start_week=request.start_week,
                    end_week=request.end_week,
                )
                if conflicts:
                    raise BusinessRuleError(
                        "教师在该时间段已有授课安排",
                        {"teacher_id": teacher_id, "conflicts": [row["offering_id"] for row in conflicts]},
                    )

            schedule_id = repo.insert_schedule(
                offering_id=offering.offering_id,
                classroom_id=classroom.classroom_id,
                weekday=request.weekday,
                start_period=request.start_period,
                end_period=request.end_period,
                start_week=request.start_week,
                end_week=request.end_week,
                schedule_type=request.schedule_type,
            )
            audit_id = self._audit.record(
                uow,
                action="teaching.schedule.create",
                actor=principal,
                target_type="schedule",
                target_id=schedule_id,
                detail={"offering_id": offering.offering_id, "classroom_id": classroom.classroom_id},
            )
            cancelled_reservations = cancel_reservations_for_schedule(
                uow,
                audit=self._audit,
                actor=principal,
                schedule_id=schedule_id,
                classroom_id=classroom.classroom_id,
                semester_id=offering.semester_id,
                weekday=request.weekday,
                start_week=request.start_week,
                end_week=request.end_week,
                start_period=request.start_period,
                end_period=request.end_period,
            )
        return OperationResult(
            operation="teaching.schedule.create",
            resource_type="schedule",
            resource_id=schedule_id,
            status="created",
            audit_id=audit_id,
            data={"cancelled_reservations": cancelled_reservations},
        )

    def list_schedules(self, token: str, offering_id: int) -> list[ScheduleDTO]:
        self._principal(token, PermissionCode.SCHEDULE_MANAGE)
        with self._uow.read() as uow:
            return TeachingQueryService(uow).list_schedules(offering_id)

    def classroom_timetable(
        self, token: str, request: ClassroomTimetableRequest
    ) -> list[TimetableEntryDTO]:
        self._principal(token, PermissionCode.SCHEDULE_MANAGE)
        with self._uow.read() as uow:
            if TeachingRepository(uow).get_classroom(request.classroom_id) is None:
                raise NotFoundError("教室不存在", {"classroom_id": request.classroom_id})
            return TimetableQueryService(uow).classroom_timetable(
                request.classroom_id,
                TimetableQueryRequest(
                    semester_id=request.semester_id, weekday=request.weekday
                ),
            )
