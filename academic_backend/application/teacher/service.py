"""教师应用服务：授课教学班、学生名单、成绩录入与修改申请。"""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal, InvalidOperation

from academic_backend.application.auth.service import AuthService
from academic_backend.application.reporting.thresholds import RuleThresholdProvider
from academic_backend.config.settings import AppConfig
from academic_backend.domain.academic import rules as academic_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.academic_queries import AcademicQueryService
from academic_backend.infrastructure.query_services.reporting_queries import ReportingQueryService
from academic_backend.infrastructure.query_services.teaching_queries import TeachingQueryService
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
    EnterGradesRequest,
    GradeChangeRequest,
    RosterQueryRequest,
    RosterStudentDTO,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
from academic_backend.interfaces.dto.reporting import OfferingGradeStatisticsDTO
from academic_backend.interfaces.dto.teaching import OfferingDTO, OfferingQueryRequest
from academic_backend.interfaces.dto.timetable import TimetableEntryDTO, TimetableQueryRequest
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)


class TeacherService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        auth_service: AuthService,
        audit_service: AuditService,
        config: AppConfig,
        threshold_provider: RuleThresholdProvider,
    ) -> None:
        self._uow = uow_factory
        self._auth = auth_service
        self._audit = audit_service
        self._config = config
        self._thresholds = threshold_provider

    def _principal(self, token: str, permission: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, permission)
        return principal

    def _page(self, page: PageRequest) -> PageRequest:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(f"page_size 不能超过 {self._config.max_page_size}")
        return page

    @staticmethod
    def _teacher(uow, principal: AuthPrincipal):
        teacher = OrganizationRepository(uow).get_teacher_by_person(principal.person_id)
        if teacher is None:
            raise NotFoundError("当前账号未关联教师档案")
        return teacher

    @staticmethod
    def _owned_offering(uow, teacher_id: int, offering_id: int):
        teaching_repo = TeachingRepository(uow)
        offering = teaching_repo.get_offering(offering_id)
        if offering is None:
            raise NotFoundError("开课教学班不存在", {"offering_id": offering_id})
        teacher_ids = set(teaching_repo.list_offering_teacher_ids(offering_id))
        if offering.primary_teacher_id is not None:
            teacher_ids.add(offering.primary_teacher_id)
        if teacher_id not in teacher_ids:
            raise BusinessRuleError("只能操作本人授课的教学班")
        return offering

    @staticmethod
    def _key(value: str | None, required: bool = False) -> str | None:
        if value is None or not str(value).strip():
            if required:
                raise ValidationError("缺少幂等键")
            return None
        return str(value).strip()

    @staticmethod
    def _score(value: object, label: str) -> Decimal:
        try:
            parsed = value if isinstance(value, Decimal) else Decimal(str(value))
        except (InvalidOperation, ValueError):
            raise ValidationError(f"{label}必须是十进制数") from None
        if not parsed.is_finite():
            raise ValidationError(f"{label}必须是有限值")
        parsed = academic_rules.quantize_score(parsed)
        check = academic_rules.validate_score(parsed, label)
        if not check.allowed:
            raise ValidationError(check.reason)
        return parsed

    # ------------------------------------------------------------- offerings
    def list_offerings(
        self, token: str, request: OfferingQueryRequest
    ) -> PageResult[OfferingDTO]:
        principal = self._principal(token, PermissionCode.TEACHER_SELF)
        self._page(request.page)
        with self._uow.read() as uow:
            teacher = self._teacher(uow, principal)
            scoped = replace(request, teacher_id=teacher.teacher_id)
            return TeachingQueryService(uow).list_offerings(scoped)

    # ---------------------------------------------------------------- roster
    def roster(self, token: str, request: RosterQueryRequest) -> PageResult[RosterStudentDTO]:
        principal = self._principal(token, PermissionCode.ROSTER_VIEW)
        self._page(request.page)
        with self._uow.read() as uow:
            teacher = self._teacher(uow, principal)
            self._owned_offering(uow, teacher.teacher_id, request.offering_id)
            return AcademicQueryService(uow).list_roster(request)

    # -------------------------------------------------------- grade entering
    def enter_grades(self, token: str, request: EnterGradesRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_ENTER)
        key = self._key(request.idempotency_key)
        if not request.entries:
            raise ValidationError("至少需要录入一名学生的成绩")
        with self._uow.write() as uow:
            teacher = self._teacher(uow, principal)
            offering = self._owned_offering(uow, teacher.teacher_id, request.offering_id)
            if offering.status not in {"open", "closed"}:
                raise BusinessRuleError("只有开放或已关闭的教学班可以录入成绩")
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "teacher_id": teacher.teacher_id,
                    "offering_id": request.offering_id,
                    "entries": request.entries,
                }
            )
            cached = store.lookup("academic.grade.enter", key, fingerprint)
            if cached is not None:
                return cached
            academic_repo = AcademicRepository(uow)
            seen: set[int] = set()
            updated = 0
            for item in request.entries:
                if item.enrollment_id in seen:
                    raise ValidationError("成绩录入中包含重复的选课记录")
                seen.add(item.enrollment_id)
                enrollment = academic_repo.get_enrollment(item.enrollment_id)
                if enrollment is None or enrollment.offering_id != offering.offering_id:
                    raise NotFoundError(
                        "选课记录不属于该教学班",
                        {"enrollment_id": item.enrollment_id},
                    )
                if enrollment.status != "enrolled":
                    raise BusinessRuleError("只有已完成选课的学生可以录入成绩")
                grade = academic_repo.get_grade_by_enrollment(item.enrollment_id)
                if grade is None:
                    raise BusinessRuleError("成绩记录缺失")
                check = academic_rules.can_modify_grade(grade.status)
                if not check.allowed:
                    raise BusinessRuleError(check.reason)
                usual = self._score(item.usual_score, "平时成绩")
                exam = self._score(item.exam_score, "考试成绩")
                final_score = academic_rules.compute_final_score(
                    usual,
                    exam,
                    offering.usual_weight_percent,
                    offering.exam_weight_percent,
                )
                new_status = "draft"
                academic_repo.update_grade_scores(
                    grade.grade_id,
                    usual_score=usual,
                    exam_score=exam,
                    final_score=final_score,
                    grade_point=academic_rules.compute_grade_point(final_score),
                    status=new_status,
                    entered_by=principal.account_id,
                )
                updated += 1
            audit_id = self._audit.record(
                uow,
                action="academic.grade.enter",
                actor=principal,
                target_type="course_offering",
                target_id=offering.offering_id,
                detail={"count": updated},
            )
            result = OperationResult(
                operation="academic.grade.enter",
                resource_type="course_offering",
                resource_id=offering.offering_id,
                status="updated",
                audit_id=audit_id,
                data={"updated_count": updated},
            )
            store.save("academic.grade.enter", key, fingerprint, result)
            return result

    # -------------------------------------------------------- grade submission
    def submit_grades(self, token: str, request: SubmitGradesRequest) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_ENTER)
        key = self._key(request.idempotency_key)
        with self._uow.write() as uow:
            teacher = self._teacher(uow, principal)
            offering = self._owned_offering(uow, teacher.teacher_id, request.offering_id)
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {"teacher_id": teacher.teacher_id, "offering_id": request.offering_id}
            )
            cached = store.lookup("academic.grade.submit", key, fingerprint)
            if cached is not None:
                return cached
            academic_repo = AcademicRepository(uow)
            rows = academic_repo.list_active_enrollment_grades(offering.offering_id)
            if not rows:
                raise BusinessRuleError("教学班没有在读学生")
            submitted = 0
            for row in rows:
                grade_status = row.get("grade_status")
                if grade_status in {"locked", "published"}:
                    continue
                if grade_status is None or row.get("final_score") is None:
                    raise BusinessRuleError("存在尚未录入成绩的学生")
                if grade_status == "draft":
                    academic_repo.update_grade_status(int(row["grade_id"]), "submitted")
                    submitted += 1
            audit_id = self._audit.record(
                uow,
                action="academic.grade.submit",
                actor=principal,
                target_type="course_offering",
                target_id=offering.offering_id,
                detail={"submitted_count": submitted},
            )
            result = OperationResult(
                operation="academic.grade.submit",
                resource_type="course_offering",
                resource_id=offering.offering_id,
                status="submitted",
                audit_id=audit_id,
                data={"submitted_count": submitted},
            )
            store.save("academic.grade.submit", key, fingerprint, result)
            return result

    # ------------------------------------------------------ grade change request
    def request_grade_change(
        self, token: str, request: GradeChangeRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_CHANGE_REQUEST)
        key = self._key(request.idempotency_key, required=True)
        new_score = self._score(request.new_score, "修改后成绩")
        reason = request.reason.strip()
        check = academic_rules.validate_grade_change(new_score, reason)
        if not check.allowed:
            raise ValidationError(check.reason)
        with self._uow.write() as uow:
            teacher = self._teacher(uow, principal)
            academic_repo = AcademicRepository(uow)
            grade = academic_repo.get_grade(request.grade_id)
            if grade is None:
                raise NotFoundError("成绩不存在", {"grade_id": request.grade_id})
            offering = self._owned_offering(uow, teacher.teacher_id, grade.offering_id)
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "teacher_id": teacher.teacher_id,
                    "grade_id": request.grade_id,
                    "new_score": new_score,
                    "reason": reason,
                }
            )
            cached = store.lookup("academic.grade.change.request", key, fingerprint)
            if cached is not None:
                return cached
            status_check = academic_rules.can_request_grade_change(
                grade.status, grade.final_score
            )
            if not status_check.allowed:
                raise BusinessRuleError(status_check.reason)
            if academic_repo.get_pending_grade_change(grade.grade_id) is not None:
                raise ConflictError("该成绩已有待审核的修改申请")
            change_id = academic_repo.insert_grade_change(
                grade.grade_id,
                grade.final_score,
                new_score,
                reason,
                principal.account_id,
            )
            audit_id = self._audit.record(
                uow,
                action="academic.grade.change.request",
                actor=principal,
                target_type="grade_change",
                target_id=change_id,
                detail={
                    "grade_id": grade.grade_id,
                    "offering_id": offering.offering_id,
                    "old_score": grade.final_score,
                    "new_score": new_score,
                    "reason": reason,
                },
            )
            result = OperationResult(
                operation="academic.grade.change.request",
                resource_type="grade_change",
                resource_id=change_id,
                status="pending",
                audit_id=audit_id,
                data={"grade_id": grade.grade_id},
            )
            store.save("academic.grade.change.request", key, fingerprint, result)
            return result

    # --------------------------------------------------------------- timetable
    def timetable(
        self, token: str, request: TimetableQueryRequest
    ) -> list[TimetableEntryDTO]:
        principal = self._principal(token, PermissionCode.TEACHER_SELF)
        with self._uow.read() as uow:
            teacher = self._teacher(uow, principal)
            return TimetableQueryService(uow).teacher_timetable(teacher.teacher_id, request)

    # --------------------------------------------------------------- statistics
    def grade_statistics(
        self, token: str, offering_id: int
    ) -> OfferingGradeStatisticsDTO:
        principal = self._principal(token, PermissionCode.TEACHER_SELF)
        with self._uow.read() as uow:
            teacher = self._teacher(uow, principal)
            self._owned_offering(uow, teacher.teacher_id, offering_id)
            thresholds = self._thresholds.resolve(uow)
            return ReportingQueryService(uow).offering_grade_statistics(
                offering_id, thresholds
            )
