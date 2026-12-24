"""学生应用服务：选课、退课、成绩查询、课程评价与个人信息。"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.domain.academic import rules as academic_rules
from academic_backend.domain.organization import rules as organization_rules
from academic_backend.domain.teaching import rules as teaching_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.academic_queries import AcademicQueryService
from academic_backend.infrastructure.query_services.organization_queries import (
    OrganizationQueryService,
)
from academic_backend.infrastructure.query_services.timetable_queries import (
    TimetableQueryService,
)
from academic_backend.infrastructure.repositories.academic import AcademicRepository
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.infrastructure.security.idempotency import (
    IdempotencyStore,
    request_fingerprint,
)
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.academic import (
    DropRequest,
    EnrollRequest,
    EnrollmentDetailDTO,
    EvaluationRequest,
    StudentCourseQueryRequest,
    StudentGradeDTO,
)
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
from academic_backend.interfaces.dto.organization import StudentProfileDTO
from academic_backend.interfaces.dto.teaching import OfferingDTO
from academic_backend.interfaces.dto.timetable import (
    StudentAffiliationDTO,
    TimetableEntryDTO,
    TimetableQueryRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class StudentService:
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

    def _student(self, uow, principal: AuthPrincipal):
        student = OrganizationRepository(uow).get_student_by_person(principal.person_id)
        if student is None:
            raise NotFoundError("当前账号未关联学生档案")
        return student

    @staticmethod
    def _key(value: str | None, required: bool = False) -> str | None:
        if value is None or not str(value).strip():
            if required:
                raise ValidationError("缺少幂等键")
            return None
        return str(value).strip()

    # ---------------------------------------------------------------- profile
    def profile(self, token: str) -> StudentProfileDTO:
        principal = self._principal(token, PermissionCode.STUDENT_SELF)
        with self._uow.read() as uow:
            return OrganizationQueryService(uow).get_student_profile_by_person(
                principal.person_id
            )

    # ------------------------------------------------------ available courses
    def available_courses(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[OfferingDTO]:
        principal = self._principal(token, PermissionCode.ENROLLMENT_SELF)
        self._page(request.page)
        with self._uow.read() as uow:
            student = self._student(uow, principal)
            teaching_repo = TeachingRepository(uow)
            academic_repo = AcademicRepository(uow)
            semester_id = request.semester_id
            if semester_id is not None:
                semester = teaching_repo.get_semester(semester_id)
                if semester is None:
                    raise NotFoundError("学期不存在", {"semester_id": semester_id})
            else:
                semester = teaching_repo.get_current_semester()
                if semester is None:
                    raise BusinessRuleError("尚未设置当前学期")
                semester_id = semester.semester_id

            selected_offering_ids = set(academic_repo.list_student_offering_ids(student.student_id))
            passed_scores: dict[int, Decimal] = {}
            for row in academic_repo.list_passed_course_scores(student.student_id):
                course_id = int(row["course_id"])
                score = row["final_score"]
                if score is not None:
                    parsed = Decimal(str(score))
                    if course_id not in passed_scores or parsed > passed_scores[course_id]:
                        passed_scores[course_id] = parsed

            prerequisite_cache: dict[int, list[tuple[int, Decimal]]] = {}

            def requirements(course_id: int) -> list[tuple[int, Decimal]]:
                if course_id not in prerequisite_cache:
                    prerequisite_cache[course_id] = [
                        (
                            int(item["prerequisite_course_id"]),
                            Decimal(str(item["min_score"])),
                        )
                        for item in teaching_repo.list_prerequisite_rows(course_id)
                    ]
                return prerequisite_cache[course_id]

            matches: list[dict] = []
            for row in teaching_repo.list_open_offering_rows(semester_id):
                offering_id = int(row["offering_id"])
                if offering_id in selected_offering_ids:
                    continue
                if int(row["enrolled_count"]) >= int(row["capacity"]):
                    continue
                course_id = int(row["course_id"])
                if not academic_rules.prerequisites_satisfied(
                    requirements(course_id), passed_scores
                ).allowed:
                    continue
                matches.append(row)
            start = request.page.offset
            page_rows = matches[start : start + request.page.limit]
            return PageResult.of(
                [
                    OfferingDTO(
                        offering_id=int(row["offering_id"]),
                        semester_id=int(row["semester_id"]),
                        semester_code=row.get("semester_code"),
                        course_id=int(row["course_id"]),
                        course_code=str(row["course_code_snapshot"]),
                        course_name=str(row["course_name_snapshot"]),
                        section_no=str(row["section_no"]),
                        capacity=int(row["capacity"]),
                        enrolled_count=int(row["enrolled_count"]),
                        primary_teacher_id=(
                            int(row["primary_teacher_id"])
                            if row.get("primary_teacher_id") is not None
                            else None
                        ),
                        primary_teacher_name=row.get("primary_teacher_name"),
                        status=str(row["status"]),
                        usual_weight_percent=int(row["usual_weight_percent"]),
                        exam_weight_percent=int(row["exam_weight_percent"]),
                        min_students=int(row["min_students"]),
                        exam_type=row.get("exam_type"),
                        credits=Decimal(str(row["credits_snapshot"])),
                        course_type=row.get("course_type_snapshot"),
                        remark=row.get("remark"),
                    )
                    for row in page_rows
                ],
                len(matches),
                request.page,
            )

    # -------------------------------------------------------- selected courses
    def selected_courses(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[EnrollmentDetailDTO]:
        principal = self._principal(token, PermissionCode.STUDENT_SELF)
        self._page(request.page)
        with self._uow.read() as uow:
            student = self._student(uow, principal)
            return AcademicQueryService(uow).list_student_enrollments(
                student.student_id, request
            )

    # ---------------------------------------------------------------- enroll
    def enroll(self, token: str, request: EnrollRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ENROLLMENT_SELF)
        key = self._key(request.idempotency_key)
        with self._uow.write() as uow:
            student = self._student(uow, principal)
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {"student_id": student.student_id, "offering_id": request.offering_id}
            )
            cached = store.lookup("academic.enrollment.enroll", key, fingerprint)
            if cached is not None:
                return cached

            teaching_repo = TeachingRepository(uow)
            academic_repo = AcademicRepository(uow)
            offering = teaching_repo.get_offering(request.offering_id)
            if offering is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            if offering.status != "open":
                raise BusinessRuleError("该教学班当前不可选")
            semester = teaching_repo.get_semester(offering.semester_id)
            if semester is None:
                raise NotFoundError("学期不存在")
            if not teaching_rules.is_selection_open(
                semester.status,
                {
                    "selection_start": semester.selection_start,
                    "selection_end": semester.selection_end,
                    "start_date": semester.start_date,
                    "end_date": semester.end_date,
                },
                date.today(),
            ):
                raise BusinessRuleError("当前不在选课时间窗口内")
            if student.study_status != "active" or student.status != "active":
                raise BusinessRuleError("当前学籍状态不允许选课")

            existing = academic_repo.get_enrollment_by_student_offering(
                student.student_id, offering.offering_id
            )
            prior_status: str | None = None
            enrollment_id: int | None = None
            if existing is not None:
                prior_status = existing.status
                if existing.status == "enrolled":
                    result = OperationResult(
                        operation="academic.enrollment.enroll",
                        resource_type="enrollment",
                        resource_id=existing.enrollment_id,
                        status="unchanged",
                        message="已选修该教学班",
                        data={"offering_id": offering.offering_id},
                    )
                    audit_id = self._audit.record(
                        uow,
                        action="academic.enrollment.enroll",
                        actor=principal,
                        target_type="enrollment",
                        target_id=existing.enrollment_id,
                        detail={"offering_id": offering.offering_id, "noop": True},
                    )
                    result = OperationResult(
                        operation=result.operation,
                        resource_type=result.resource_type,
                        resource_id=result.resource_id,
                        status=result.status,
                        audit_id=audit_id,
                        message=result.message,
                        data=result.data,
                    )
                    store.save("academic.enrollment.enroll", key, fingerprint, result)
                    return result
                if existing.status == "completed":
                    raise BusinessRuleError("该课程已完成，不能重复选课")
                transition = academic_rules.can_change_enrollment_status(
                    existing.status, "enrolled"
                )
                if not transition.allowed:
                    raise BusinessRuleError(transition.reason)

            # 自选课按星期的节次/周次检查与当前在选课程的冲突；同类替代课程
            # 通常排在同一时段，因此无需再做额外的“同类互斥”规则。
            for schedule in teaching_repo.list_schedule_rows(offering.offering_id):
                conflicts = academic_repo.list_student_schedule_conflicts(
                    student.student_id,
                    semester_id=offering.semester_id,
                    weekday=int(schedule["weekday"]),
                    start_period=int(schedule["start_period"]),
                    end_period=int(schedule["end_period"]),
                    start_week=int(schedule["start_week"]),
                    end_week=int(schedule["end_week"]),
                )
                if conflicts:
                    raise ConflictError(
                        "与已选课程上课时间冲突",
                        {
                            "offering_id": offering.offering_id,
                            "conflicts": conflicts,
                        },
                    )

            requirements = [
                (
                    int(item["prerequisite_course_id"]),
                    Decimal(str(item["min_score"])),
                )
                for item in teaching_repo.list_prerequisite_rows(offering.course_id)
            ]
            passed_scores: dict[int, Decimal] = {}
            for row in academic_repo.list_passed_course_scores(student.student_id):
                score = row["final_score"]
                if score is not None:
                    passed_scores[int(row["course_id"])] = Decimal(str(score))
            prerequisite_check = academic_rules.prerequisites_satisfied(
                requirements, passed_scores
            )
            if not prerequisite_check.allowed:
                raise BusinessRuleError(prerequisite_check.reason)

            capacity_check = academic_rules.capacity_available(
                offering.enrolled_count, offering.capacity
            )
            if not capacity_check.allowed:
                raise BusinessRuleError(capacity_check.reason)
            if teaching_repo.increment_offering_enrolled(offering.offering_id) != 1:
                raise BusinessRuleError("课程容量已满")

            if existing is None:
                enrollment_id = academic_repo.insert_enrollment(
                    student.student_id, offering.offering_id
                )
                academic_repo.insert_enrollment_status_change(
                    enrollment_id, None, "enrolled", "选课", principal.account_id
                )
                academic_repo.insert_grade(
                    enrollment_id, student.student_id, offering.offering_id
                )
            else:
                enrollment_id = existing.enrollment_id
                academic_repo.update_enrollment_status(enrollment_id, "enrolled")
                academic_repo.insert_enrollment_status_change(
                    enrollment_id, prior_status, "enrolled", "重新选课", principal.account_id
                )
                if academic_repo.get_grade_by_enrollment(enrollment_id) is None:
                    academic_repo.insert_grade(
                        enrollment_id, student.student_id, offering.offering_id
                    )

            audit_id = self._audit.record(
                uow,
                action="academic.enrollment.enroll",
                actor=principal,
                target_type="enrollment",
                target_id=enrollment_id,
                detail={"offering_id": offering.offering_id},
            )
            result = OperationResult(
                operation="academic.enrollment.enroll",
                resource_type="enrollment",
                resource_id=enrollment_id,
                status="enrolled",
                audit_id=audit_id,
                data={"offering_id": offering.offering_id},
            )
            store.save("academic.enrollment.enroll", key, fingerprint, result)
            return result

    # ------------------------------------------------------------------ drop
    def drop(self, token: str, request: DropRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.ENROLLMENT_SELF)
        key = self._key(request.idempotency_key)
        with self._uow.write() as uow:
            student = self._student(uow, principal)
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "student_id": student.student_id,
                    "offering_id": request.offering_id,
                    "reason": request.reason,
                }
            )
            cached = store.lookup("academic.enrollment.drop", key, fingerprint)
            if cached is not None:
                return cached

            academic_repo = AcademicRepository(uow)
            enrollment = academic_repo.get_enrollment_by_student_offering(
                student.student_id, request.offering_id
            )
            if enrollment is None:
                raise NotFoundError("未找到该选课记录")
            if enrollment.status == "dropped":
                result = OperationResult(
                    operation="academic.enrollment.drop",
                    resource_type="enrollment",
                    resource_id=enrollment.enrollment_id,
                    status="unchanged",
                    message="课程已退选",
                )
                store.save("academic.enrollment.drop", key, fingerprint, result)
                return result
            check = academic_rules.can_drop_enrollment(enrollment.status)
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            academic_repo.update_enrollment_status(
                enrollment.enrollment_id,
                "dropped",
                dropped_at=datetime.now(),
                drop_reason=request.reason or None,
            )
            academic_repo.insert_enrollment_status_change(
                enrollment.enrollment_id,
                "enrolled",
                "dropped",
                request.reason or "退课",
                principal.account_id,
            )
            TeachingRepository(uow).decrement_offering_enrolled(request.offering_id)
            audit_id = self._audit.record(
                uow,
                action="academic.enrollment.drop",
                actor=principal,
                target_type="enrollment",
                target_id=enrollment.enrollment_id,
                detail={"offering_id": request.offering_id, "reason": request.reason},
            )
            result = OperationResult(
                operation="academic.enrollment.drop",
                resource_type="enrollment",
                resource_id=enrollment.enrollment_id,
                status="dropped",
                audit_id=audit_id,
                data={"offering_id": request.offering_id},
            )
            store.save("academic.enrollment.drop", key, fingerprint, result)
            return result

    # ----------------------------------------------------------------- grades
    def grades(
        self, token: str, request: StudentCourseQueryRequest
    ) -> PageResult[StudentGradeDTO]:
        principal = self._principal(token, PermissionCode.GRADE_SELF)
        self._page(request.page)
        with self._uow.read() as uow:
            student = self._student(uow, principal)
            return AcademicQueryService(uow).list_student_grades(student.student_id, request)

    # ------------------------------------------------------------- evaluation
    def evaluate(self, token: str, request: EvaluationRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.EVALUATION_SELF)
        if len(request.comment) > 1000:
            raise ValidationError("评价内容不能超过 1000 个字符")
        score_check = academic_rules.validate_evaluation_scores(
            request.teaching_score, request.content_score, request.workload_score
        )
        if not score_check.allowed:
            raise ValidationError(score_check.reason)
        with self._uow.write() as uow:
            student = self._student(uow, principal)
            teaching_repo = TeachingRepository(uow)
            academic_repo = AcademicRepository(uow)
            offering = teaching_repo.get_offering(request.offering_id)
            if offering is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            enrollment = academic_repo.get_enrollment_by_student_offering(
                student.student_id, offering.offering_id
            )
            if enrollment is None:
                raise BusinessRuleError("未选修该课程，不能评价")
            check = academic_rules.can_evaluate(enrollment.status)
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            semester = teaching_repo.get_semester(offering.semester_id)
            if semester is None:
                raise NotFoundError("学期不存在")
            if not teaching_rules.is_evaluation_open(
                semester.status, semester.start_date, date.today()
            ):
                raise BusinessRuleError("当前不在课程评价开放时间")
            if academic_repo.get_evaluation(student.student_id, offering.offering_id) is not None:
                raise ConflictError("该课程已评价，不能重复提交")
            evaluation_id = academic_repo.insert_evaluation(
                student_id=student.student_id,
                offering_id=offering.offering_id,
                enrollment_id=enrollment.enrollment_id,
                teaching_score=request.teaching_score,
                content_score=request.content_score,
                workload_score=request.workload_score,
                comment_text=request.comment or None,
                anonymous=request.anonymous,
            )
            audit_id = self._audit.record(
                uow,
                action="academic.evaluation.submit",
                actor=principal,
                target_type="course_evaluation",
                target_id=evaluation_id,
                detail={"offering_id": offering.offering_id},
            )
        return OperationResult(
            operation="academic.evaluation.submit",
            resource_type="course_evaluation",
            resource_id=evaluation_id,
            status="created",
            audit_id=audit_id,
        )

    # --------------------------------------------------------------- timetable
    def timetable(
        self, token: str, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        principal = self._principal(token, PermissionCode.STUDENT_SELF)
        with self._uow.read() as uow:
            student = self._student(uow, principal)
            return TimetableQueryService(uow).student_timetable(student.student_id, request)

    def affiliation(self, token: str) -> StudentAffiliationDTO:
        principal = self._principal(token, PermissionCode.STUDENT_SELF)
        with self._uow.read() as uow:
            student = self._student(uow, principal)
            return TimetableQueryService(uow).student_affiliation(student.student_id)
