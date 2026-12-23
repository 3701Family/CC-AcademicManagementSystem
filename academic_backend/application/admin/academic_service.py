"""管理员应用服务：成绩锁定、发布与成绩修改审核。"""

from __future__ import annotations

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.domain.academic import rules as academic_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.academic_queries import AcademicQueryService
from academic_backend.infrastructure.repositories.academic import AcademicRepository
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
    GradeChangeDTO,
    GradeChangeQueryRequest,
    GradeChangeReviewRequest,
    OfferingGradeActionRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageRequest, PageResult
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    NotFoundError,
    ValidationError,
)


class AcademicAdminService:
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
    def _key(value: str | None, required: bool = False) -> str | None:
        if value is None or not str(value).strip():
            if required:
                raise ValidationError("缺少幂等键")
            return None
        return str(value).strip()

    # ------------------------------------------------------------ lock grades
    def lock_grades(
        self, token: str, request: OfferingGradeActionRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_LOCK)
        key = self._key(request.idempotency_key)
        with self._uow.write() as uow:
            if TeachingRepository(uow).get_offering(request.offering_id) is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint({"offering_id": request.offering_id})
            cached = store.lookup("academic.grade.lock", key, fingerprint)
            if cached is not None:
                return cached
            academic_repo = AcademicRepository(uow)
            rows = academic_repo.list_active_enrollment_grades(request.offering_id)
            if not rows:
                raise BusinessRuleError("教学班没有在读学生")
            locked = 0
            for row in rows:
                grade_status = row.get("grade_status")
                if grade_status in {"locked", "published"}:
                    continue
                if grade_status != "submitted":
                    raise BusinessRuleError("存在尚未提交的成绩，不能锁定")
                academic_repo.update_grade_status(int(row["grade_id"]), "locked")
                locked += 1
            audit_id = self._audit.record(
                uow,
                action="academic.grade.lock",
                actor=principal,
                target_type="course_offering",
                target_id=request.offering_id,
                detail={"locked_count": locked},
            )
            result = OperationResult(
                operation="academic.grade.lock",
                resource_type="course_offering",
                resource_id=request.offering_id,
                status="locked",
                audit_id=audit_id,
                data={"locked_count": locked},
            )
            store.save("academic.grade.lock", key, fingerprint, result)
            return result

    # --------------------------------------------------------- publish grades
    def publish_grades(
        self, token: str, request: OfferingGradeActionRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_PUBLISH)
        key = self._key(request.idempotency_key)
        with self._uow.write() as uow:
            if TeachingRepository(uow).get_offering(request.offering_id) is None:
                raise NotFoundError("开课教学班不存在", {"offering_id": request.offering_id})
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint({"offering_id": request.offering_id})
            cached = store.lookup("academic.grade.publish", key, fingerprint)
            if cached is not None:
                return cached
            academic_repo = AcademicRepository(uow)
            rows = academic_repo.list_active_enrollment_grades(request.offering_id)
            if not rows:
                raise BusinessRuleError("教学班没有在读学生")
            published = 0
            for row in rows:
                grade_status = row.get("grade_status")
                if grade_status == "published":
                    continue
                if grade_status != "locked":
                    raise BusinessRuleError("存在尚未锁定的成绩，不能发布")
                academic_repo.update_grade_status(int(row["grade_id"]), "published")
                published += 1
            completed = academic_repo.complete_enrollments_for_offering(request.offering_id)
            audit_id = self._audit.record(
                uow,
                action="academic.grade.publish",
                actor=principal,
                target_type="course_offering",
                target_id=request.offering_id,
                detail={"published_count": published, "completed_enrollments": completed},
            )
            result = OperationResult(
                operation="academic.grade.publish",
                resource_type="course_offering",
                resource_id=request.offering_id,
                status="published",
                audit_id=audit_id,
                data={"published_count": published, "completed_enrollments": completed},
            )
            store.save("academic.grade.publish", key, fingerprint, result)
            return result

    # ------------------------------------------------------ review grade change
    def review_grade_change(
        self, token: str, request: GradeChangeReviewRequest
    ) -> OperationResult:
        principal = self._principal(token, PermissionCode.GRADE_REVIEW)
        key = self._key(request.idempotency_key, required=True)
        with self._uow.write() as uow:
            academic_repo = AcademicRepository(uow)
            change = academic_repo.get_grade_change(request.change_id)
            if change is None:
                raise NotFoundError("成绩修改申请不存在", {"change_id": request.change_id})
            store = IdempotencyStore(uow)
            fingerprint = request_fingerprint(
                {
                    "change_id": request.change_id,
                    "approved": request.approved,
                    "remark": request.remark,
                }
            )
            cached = store.lookup("academic.grade.change.review", key, fingerprint)
            if cached is not None:
                return cached
            check = academic_rules.can_review_grade_change(change.request_status)
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            grade = academic_repo.get_grade(change.grade_id)
            if grade is None:
                raise NotFoundError("成绩不存在", {"grade_id": change.grade_id})
            if request.approved:
                academic_repo.update_grade_final(
                    grade.grade_id,
                    change.new_score,
                    academic_rules.compute_grade_point(change.new_score),
                )
            status = "approved" if request.approved else "rejected"
            academic_repo.review_grade_change(
                change.change_id, status, principal.account_id, request.remark or None
            )
            action = (
                "academic.grade.change.approve"
                if request.approved
                else "academic.grade.change.reject"
            )
            audit_id = self._audit.record(
                uow,
                action=action,
                actor=principal,
                target_type="grade_change",
                target_id=change.change_id,
                detail={
                    "grade_id": grade.grade_id,
                    "old_score": change.old_score,
                    "new_score": change.new_score,
                    "approved": request.approved,
                },
            )
            result = OperationResult(
                operation=action,
                resource_type="grade_change",
                resource_id=change.change_id,
                status=status,
                audit_id=audit_id,
                data={"grade_id": grade.grade_id, "new_score": change.new_score},
            )
            store.save("academic.grade.change.review", key, fingerprint, result)
            return result

    def list_grade_changes(
        self, token: str, request: GradeChangeQueryRequest
    ) -> PageResult[GradeChangeDTO]:
        self._principal(token, PermissionCode.GRADE_REVIEW)
        self._page(request.page)
        with self._uow.read() as uow:
            return AcademicQueryService(uow).list_grade_changes(request)
