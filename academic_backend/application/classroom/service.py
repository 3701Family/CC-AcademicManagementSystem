"""教室预约：教学班优先，空档按座位 / 整间申请，管理员审核。"""

from __future__ import annotations

from dataclasses import replace
from datetime import date

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.domain.teaching import rules as teaching_rules
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.classroom_reservation_queries import (
    ClassroomReservationQueryService,
)
from academic_backend.infrastructure.repositories.classroom_reservation import (
    ClassroomReservationRepository,
)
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
from academic_backend.infrastructure.unit_of_work import UnitOfWork, UnitOfWorkFactory
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomAvailabilityDTO,
    ClassroomAvailabilityRequest,
    ClassroomReservationApplyRequest,
    ClassroomReservationCancelRequest,
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
    ClassroomReservationReviewRequest,
)
from academic_backend.interfaces.dto.common import OperationResult, PageResult
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ValidationError,
)

_ROLE_SELF_PERMISSIONS = {
    "student": PermissionCode.STUDENT_SELF,
    "teacher": PermissionCode.TEACHER_SELF,
    "counselor": PermissionCode.COUNSELOR_SELF,
}
_APPLICANT_ROLES = tuple(_ROLE_SELF_PERMISSIONS)
_RESERVATION_OPERATION = "classroom.reservation.apply"


class ClassroomReservationService:
    """共享给三个申请人门面和管理员门面的教室预约服务。"""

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

    # ------------------------------------------------------------- authorize
    def _authorize_applicant(self, token: str, role: str) -> AuthPrincipal:
        permission = _ROLE_SELF_PERMISSIONS.get(role)
        if permission is None:
            raise ValidationError("不支持的教室预约申请人角色")
        principal = self._auth.authenticate(token)
        if role not in principal.role_codes:
            raise PermissionDeniedError("当前账号不是该申请角色")
        Authorizer.require(principal, permission)
        return principal

    def _authorize_manager(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.CLASSROOM_MANAGE)
        return principal

    def _page(self, page) -> None:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(
                f"page_size 不能超过 {self._config.max_page_size}"
            )

    @staticmethod
    def _resolve_slot(
        uow: UnitOfWork, semester_id: int, reservation_date: date
    ):
        semester = TeachingRepository(uow).get_semester(semester_id)
        if semester is None:
            raise NotFoundError("学期不存在", {"semester_id": semester_id})
        if semester.status not in {"planned", "active"}:
            raise BusinessRuleError("只有计划中或进行中的学期可以预约教室")
        if not semester.start_date <= reservation_date <= semester.end_date:
            raise ValidationError(
                "预约日期不在学期范围内",
                {
                    "semester_id": semester_id,
                    "start_date": semester.start_date.isoformat(),
                    "end_date": semester.end_date.isoformat(),
                },
            )
        week_no = (reservation_date - semester.start_date).days // 7 + 1
        if week_no < 1 or week_no > 30:
            raise ValidationError("预约日期超出可排课周次范围（前 30 周）")
        return semester, week_no, reservation_date.isoweekday()

    def _validate_slot(
        self,
        uow: UnitOfWork,
        semester_id: int,
        reservation_date: date,
        start_period: int,
        end_period: int,
    ):
        semester, week_no, weekday = self._resolve_slot(
            uow, semester_id, reservation_date
        )
        check = teaching_rules.validate_schedule(
            weekday=weekday,
            start_period=start_period,
            end_period=end_period,
            start_week=week_no,
            end_week=week_no,
        )
        if not check.allowed:
            raise ValidationError(check.reason)
        return semester, week_no, weekday

    # ------------------------------------------------------------ availability
    def available_classrooms(
        self,
        token: str,
        request: ClassroomAvailabilityRequest,
        *,
        applicant_role: str,
    ) -> list[ClassroomAvailabilityDTO]:
        self._authorize_applicant(token, applicant_role)
        if request.requested_seats is not None and request.requested_seats < 1:
            raise ValidationError("requested_seats 必须大于 0")
        with self._uow.read() as uow:
            _semester, week_no, weekday = self._validate_slot(
                uow,
                request.semester_id,
                request.reservation_date,
                request.start_period,
                request.end_period,
            )
            classrooms = TeachingRepository(uow).list_active_classroom_rows()
            reservations = ClassroomReservationRepository(uow)
            result: list[ClassroomAvailabilityDTO] = []
            for classroom in classrooms:
                classroom_id = int(classroom["classroom_id"])
                capacity = int(classroom["capacity"])
                teaching_occupied = bool(
                    reservations.list_teaching_conflicts(
                        classroom_id=classroom_id,
                        semester_id=request.semester_id,
                        weekday=weekday,
                        week_no=week_no,
                        start_period=request.start_period,
                        end_period=request.end_period,
                    )
                )
                occupied = reservations.list_active_reservations_for_slot(
                    classroom_id=classroom_id,
                    reservation_date=request.reservation_date,
                    start_period=request.start_period,
                    end_period=request.end_period,
                )
                reserved_seats = sum(item.requested_seats for item in occupied)
                remaining_seats = (
                    0
                    if teaching_occupied
                    else max(capacity - reserved_seats, 0)
                )
                available = (
                    not teaching_occupied
                    and remaining_seats > 0
                    and (
                        request.requested_seats is None
                        or remaining_seats >= request.requested_seats
                    )
                )
                result.append(
                    ClassroomAvailabilityDTO(
                        classroom_id=classroom_id,
                        building=str(classroom["building"]),
                        room_number=str(classroom["room_number"]),
                        capacity=capacity,
                        room_type=classroom.get("room_type"),
                        teaching_occupied=teaching_occupied,
                        reserved_seats=reserved_seats,
                        remaining_seats=remaining_seats,
                        available=available,
                    )
                )
            return result

    # ------------------------------------------------------------------ apply
    def apply(
        self,
        token: str,
        request: ClassroomReservationApplyRequest,
        *,
        applicant_role: str,
    ) -> OperationResult:
        principal = self._authorize_applicant(token, applicant_role)
        purpose = (request.purpose or "").strip()
        if not purpose:
            raise ValidationError("purpose 不能为空")
        if len(purpose) > 200:
            raise ValidationError("purpose 不能超过 200 个字符")
        if request.reservation_date < date.today():
            raise ValidationError("不能申请过去的日期")
        key = (request.idempotency_key or "").strip() or None
        with self._uow.write() as uow:
            fingerprint = request_fingerprint(
                {
                    "account_id": principal.account_id,
                    "role": applicant_role,
                    "classroom_id": request.classroom_id,
                    "semester_id": request.semester_id,
                    "reservation_date": request.reservation_date.isoformat(),
                    "start_period": request.start_period,
                    "end_period": request.end_period,
                    "purpose": purpose,
                    "requested_seats": request.requested_seats,
                    "whole_room": request.whole_room,
                }
            )
            store = IdempotencyStore(uow)
            cached = store.lookup(_RESERVATION_OPERATION, key, fingerprint)
            if cached is not None:
                return cached

            teaching_repo = TeachingRepository(uow)
            classroom = teaching_repo.get_classroom(request.classroom_id)
            if classroom is None or classroom.status != "active":
                raise NotFoundError(
                    "教室不存在或不可用", {"classroom_id": request.classroom_id}
                )
            semester, week_no, weekday = self._validate_slot(
                uow,
                request.semester_id,
                request.reservation_date,
                request.start_period,
                request.end_period,
            )
            capacity = classroom.capacity
            if request.whole_room:
                if (
                    request.requested_seats is not None
                    and request.requested_seats != capacity
                ):
                    raise ValidationError("整间申请不能指定少于教室容量的座位数")
                requested_seats = capacity
            else:
                if request.requested_seats is None:
                    raise ValidationError("按座位预约必须提供 requested_seats")
                requested_seats = request.requested_seats
            check = teaching_rules.validate_classroom_reservation(
                weekday=weekday,
                week_no=week_no,
                start_period=request.start_period,
                end_period=request.end_period,
                requested_seats=requested_seats,
                capacity=capacity,
            )
            if not check.allowed:
                raise ValidationError(check.reason)
            whole_room = bool(request.whole_room or requested_seats == capacity)

            reservation_repo = ClassroomReservationRepository(uow)
            teaching_conflicts = reservation_repo.list_teaching_conflicts(
                classroom_id=classroom.classroom_id,
                semester_id=semester.semester_id,
                weekday=weekday,
                week_no=week_no,
                start_period=request.start_period,
                end_period=request.end_period,
            )
            if teaching_conflicts:
                raise ConflictError(
                    "该时段教室有教学任务，优先用于教学班教学，不能预约",
                    {"conflicts": teaching_conflicts},
                )
            active_slot = reservation_repo.list_active_reservations_for_slot(
                classroom_id=classroom.classroom_id,
                reservation_date=request.reservation_date,
                start_period=request.start_period,
                end_period=request.end_period,
            )
            occupied = sum(item.requested_seats for item in active_slot)
            if whole_room and active_slot:
                raise ConflictError(
                    "该时段教室已有预约占用，整间活动只能在完全空闲且无教学任务的时段申请",
                    {
                        "occupied_seats": occupied,
                        "occupied_reservations": len(active_slot),
                    },
                )
            if occupied + requested_seats > capacity:
                raise ConflictError(
                    "该时段教室剩余座位不足",
                    {
                        "capacity": capacity,
                        "occupied_seats": occupied,
                        "remaining_seats": max(capacity - occupied, 0),
                        "requested_seats": requested_seats,
                    },
                )
            reservation_id = reservation_repo.insert(
                classroom_id=classroom.classroom_id,
                semester_id=semester.semester_id,
                reservation_date=request.reservation_date,
                week_no=week_no,
                weekday=weekday,
                start_period=request.start_period,
                end_period=request.end_period,
                requested_seats=requested_seats,
                whole_room=whole_room,
                purpose=purpose,
                requested_by=principal.account_id,
                requested_role=applicant_role,
            )
            audit_id = self._audit.record(
                uow,
                action=_RESERVATION_OPERATION,
                actor=principal,
                target_type="classroom_reservation",
                target_id=reservation_id,
                detail={
                    "classroom_id": classroom.classroom_id,
                    "semester_id": semester.semester_id,
                    "reservation_date": request.reservation_date.isoformat(),
                    "week_no": week_no,
                    "weekday": weekday,
                    "start_period": request.start_period,
                    "end_period": request.end_period,
                    "requested_seats": requested_seats,
                    "whole_room": whole_room,
                    "purpose": purpose,
                    "applicant_role": applicant_role,
                },
            )
            result = OperationResult(
                operation=_RESERVATION_OPERATION,
                resource_type="classroom_reservation",
                resource_id=reservation_id,
                status="pending",
                audit_id=audit_id,
                message="教室预约申请已提交，等待管理员审核",
                data={
                    "classroom_id": classroom.classroom_id,
                    "semester_id": semester.semester_id,
                    "reservation_date": request.reservation_date.isoformat(),
                    "week_no": week_no,
                    "weekday": weekday,
                    "start_period": request.start_period,
                    "end_period": request.end_period,
                    "requested_seats": requested_seats,
                    "whole_room": whole_room,
                },
            )
            store.save(_RESERVATION_OPERATION, key, fingerprint, result)
            return result

    # ------------------------------------------------------------- list / cancel
    def list_my_reservations(
        self,
        token: str,
        request: ClassroomReservationQueryRequest,
        *,
        applicant_role: str,
    ) -> PageResult[ClassroomReservationDTO]:
        principal = self._authorize_applicant(token, applicant_role)
        self._page(request.page)
        scoped = replace(request, requested_by=principal.account_id)
        with self._uow.read() as uow:
            return ClassroomReservationQueryService(uow).list_reservations(scoped)

    def cancel(
        self,
        token: str,
        request: ClassroomReservationCancelRequest,
        *,
        applicant_role: str,
    ) -> OperationResult:
        principal = self._authorize_applicant(token, applicant_role)
        reason = (request.reason or "").strip() or "申请人取消"
        if len(reason) > 200:
            raise ValidationError("取消原因不能超过 200 个字符")
        with self._uow.write() as uow:
            repo = ClassroomReservationRepository(uow)
            reservation = repo.get(request.reservation_id)
            if reservation is None:
                raise NotFoundError(
                    "教室预约不存在", {"reservation_id": request.reservation_id}
                )
            if reservation.requested_by != principal.account_id:
                raise PermissionDeniedError("只能取消本人的教室预约")
            if reservation.status == "cancelled":
                return OperationResult(
                    operation="classroom.reservation.cancel",
                    resource_type="classroom_reservation",
                    resource_id=reservation.reservation_id,
                    status="unchanged",
                    message="教室预约已取消",
                )
            check = teaching_rules.can_cancel_classroom_reservation(
                reservation.status
            )
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            repo.cancel(reservation.reservation_id, reason=reason)
            audit_id = self._audit.record(
                uow,
                action="classroom.reservation.cancel",
                actor=principal,
                target_type="classroom_reservation",
                target_id=reservation.reservation_id,
                detail={"reason": reason},
            )
            return OperationResult(
                operation="classroom.reservation.cancel",
                resource_type="classroom_reservation",
                resource_id=reservation.reservation_id,
                status="cancelled",
                audit_id=audit_id,
                message="教室预约已取消",
            )

    # ------------------------------------------------------------------- admin
    def list_reservations(
        self, token: str, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        self._authorize_manager(token)
        self._page(request.page)
        if (
            request.status is not None
            and request.status.strip().lower()
            not in teaching_rules.CLASSROOM_RESERVATION_STATUSES
        ):
            raise ValidationError("不支持的教室预约状态")
        with self._uow.read() as uow:
            return ClassroomReservationQueryService(uow).list_reservations(request)

    def review(
        self,
        token: str,
        request: ClassroomReservationReviewRequest,
    ) -> OperationResult:
        principal = self._authorize_manager(token)
        decision = (request.decision or "").strip().lower()
        remark = (request.remark or "").strip() or None
        if remark is not None and len(remark) > 200:
            raise ValidationError("审核备注不能超过 200 个字符")
        with self._uow.write() as uow:
            repo = ClassroomReservationRepository(uow)
            reservation = repo.get(request.reservation_id)
            if reservation is None:
                raise NotFoundError(
                    "教室预约不存在", {"reservation_id": request.reservation_id}
                )
            check = teaching_rules.can_review_classroom_reservation(
                reservation.status, decision
            )
            if not check.allowed:
                raise BusinessRuleError(check.reason)
            if decision == "approved":
                conflicts = repo.list_teaching_conflicts(
                    classroom_id=reservation.classroom_id,
                    semester_id=reservation.semester_id,
                    weekday=reservation.weekday,
                    week_no=reservation.week_no,
                    start_period=reservation.start_period,
                    end_period=reservation.end_period,
                )
                if conflicts:
                    raise ConflictError(
                        "该时段教室已有教学任务，不能批准该预约",
                        {"conflicts": conflicts},
                    )
                classroom = TeachingRepository(uow).get_classroom(
                    reservation.classroom_id
                )
                capacity = classroom.capacity if classroom else 0
                active = repo.list_active_reservations_for_slot(
                    classroom_id=reservation.classroom_id,
                    reservation_date=reservation.reservation_date,
                    start_period=reservation.start_period,
                    end_period=reservation.end_period,
                )
                occupied_others = sum(
                    item.requested_seats
                    for item in active
                    if item.reservation_id != reservation.reservation_id
                )
                if occupied_others + reservation.requested_seats > capacity:
                    raise ConflictError(
                        "该时段教室剩余座位不足，不能批准该预约",
                        {
                            "capacity": capacity,
                            "occupied_seats": occupied_others,
                            "remaining_seats": max(capacity - occupied_others, 0),
                            "requested_seats": reservation.requested_seats,
                        },
                    )
            repo.set_review(
                reservation.reservation_id,
                status=decision,
                reviewed_by=principal.account_id,
                remark=remark,
            )
            audit_id = self._audit.record(
                uow,
                action="classroom.reservation.review",
                actor=principal,
                target_type="classroom_reservation",
                target_id=reservation.reservation_id,
                detail={"decision": decision, "remark": remark},
            )
            return OperationResult(
                operation="classroom.reservation.review",
                resource_type="classroom_reservation",
                resource_id=reservation.reservation_id,
                status=decision,
                audit_id=audit_id,
                message="教室预约已批准" if decision == "approved" else "教室预约已拒绝",
            )


def cancel_reservations_for_schedule(
    uow: UnitOfWork,
    *,
    audit: AuditService,
    actor: AuthPrincipal,
    schedule_id: int,
    classroom_id: int,
    semester_id: int,
    weekday: int,
    start_week: int,
    end_week: int,
    start_period: int,
    end_period: int,
) -> int:
    """教学任务优先：新排课冲突时自动取消已申请/已批准的教室预约。"""

    repo = ClassroomReservationRepository(uow)
    conflicts = repo.list_active_reservations_for_schedule(
        classroom_id=classroom_id,
        semester_id=semester_id,
        weekday=weekday,
        start_week=start_week,
        end_week=end_week,
        start_period=start_period,
        end_period=end_period,
    )
    reason = f"教学任务优先：排课 #{schedule_id} 占用该教室，系统自动取消预约"
    for reservation in conflicts:
        repo.cancel(reservation.reservation_id, reason=reason)
        audit.record(
            uow,
            action="classroom.reservation.auto_cancel",
            actor=actor,
            target_type="classroom_reservation",
            target_id=reservation.reservation_id,
            detail={"schedule_id": schedule_id, "reason": "teaching_priority"},
        )
    return len(conflicts)
