"""按行政班分配教学班课程，并为班级全体在籍在读学生自动选课。

这是“强制预置”的一次性快照：首次建立某行政班与某教学班的分配时，为该班
当前所有 active/active 学生创建选课、草稿成绩和状态变更；学生之后仍可正常
退课。已经存在的分配不重复选课，也不会覆盖学生已经做出的退课决定。
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_backend.application.auth.service import AuthService
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.query_services.class_assignment_queries import (
    ClassCourseAssignmentQueryService,
)
from academic_backend.infrastructure.repositories.academic import AcademicRepository
from academic_backend.infrastructure.repositories.class_assignment import (
    ClassCourseAssignmentRepository,
)
from academic_backend.infrastructure.repositories.organization import OrganizationRepository
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.class_assignment import (
    ClassCourseAssignmentDTO,
    ClassCourseAssignmentItemDTO,
    ClassCourseAssignmentQueryRequest,
    ClassCourseAssignmentRequest,
    ClassCourseAssignmentResultDTO,
)
from academic_backend.interfaces.dto.common import PageResult
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    NotFoundError,
    ValidationError,
)

_ASSIGNMENT_OPERATION = "teaching.class_course.assign"
_ASSIGNMENT_REASON = "行政班课程分配自动选课"


@dataclass
class _OfferingPlan:
    offering_id: int
    course_id: int
    course_code: str
    course_name: str
    section_no: str
    assignment_id: int | None
    status: str
    total_students: int
    newly_enrolled_count: int
    already_enrolled_count: int
    skipped_completed_count: int
    skipped_other_count: int


class ClassCourseAssignmentService:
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

    def _authorize(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.OFFERING_MANAGE)
        return principal

    def _page(self, page) -> None:
        if page.page_size > self._config.max_page_size:
            raise ValidationError(
                f"page_size 不能超过 {self._config.max_page_size}"
            )

    def assign_class_courses(
        self, token: str, request: ClassCourseAssignmentRequest
    ) -> ClassCourseAssignmentResultDTO:
        principal = self._authorize(token)
        offering_ids = tuple(int(value) for value in request.offering_ids)
        if not offering_ids:
            raise ValidationError("offering_ids 不能为空")
        if len(set(offering_ids)) != len(offering_ids):
            raise ValidationError("offering_ids 不能包含重复值")

        with self._uow.write() as uow:
            organization_repo = OrganizationRepository(uow)
            class_group = organization_repo.get_class(request.class_id)
            if class_group is None:
                raise NotFoundError("班级不存在", {"class_id": request.class_id})
            if class_group.status != "active":
                raise BusinessRuleError("班级已停用，不能分配课程")
            students = organization_repo.list_active_students_by_class(
                class_group.class_id
            )
            teaching_repo = TeachingRepository(uow)
            academic_repo = AcademicRepository(uow)
            assignment_repo = ClassCourseAssignmentRepository(uow)
            plans: list[_OfferingPlan] = []

            for offering_id in offering_ids:
                offering = teaching_repo.get_offering(offering_id)
                if offering is None:
                    raise NotFoundError(
                        "开课教学班不存在", {"offering_id": offering_id}
                    )
                if offering.status in {"cancelled", "finished"}:
                    raise BusinessRuleError(
                        "不能向已取消或已结束的教学班分配课程",
                        {"offering_id": offering_id, "status": offering.status},
                    )
                semester = teaching_repo.get_semester(offering.semester_id)
                if semester is None:
                    raise NotFoundError("学期不存在")
                if semester.status == "archived":
                    raise BusinessRuleError(
                        "不能向已归档学期分配课程",
                        {"offering_id": offering_id, "semester_id": semester.semester_id},
                    )
                existing_assignment = assignment_repo.get_for_class_offering(
                    class_group.class_id, offering_id
                )
                if existing_assignment is not None:
                    plans.append(
                        _OfferingPlan(
                            offering_id=offering.offering_id,
                            course_id=offering.course_id,
                            course_code=offering.course_code_snapshot,
                            course_name=offering.course_name_snapshot,
                            section_no=offering.section_no,
                            assignment_id=int(existing_assignment["assignment_id"]),
                            status="existing",
                            total_students=len(students),
                            newly_enrolled_count=0,
                            already_enrolled_count=0,
                            skipped_completed_count=0,
                            skipped_other_count=0,
                        )
                    )
                    continue

                to_enroll: list[tuple[int, object | None]] = []
                already_enrolled = 0
                skipped_completed = 0
                skipped_other = 0
                for student in students:
                    existing = academic_repo.get_enrollment_by_student_offering(
                        student.student_id, offering.offering_id
                    )
                    if existing is None or existing.status == "dropped":
                        to_enroll.append((student.student_id, existing))
                    elif existing.status == "enrolled":
                        already_enrolled += 1
                    elif existing.status == "completed":
                        skipped_completed += 1
                    else:
                        skipped_other += 1

                remaining_seats = offering.capacity - offering.enrolled_count
                if len(to_enroll) > remaining_seats:
                    raise ConflictError(
                        "教学班剩余容量不足，无法为班级全体学生自动选课",
                        {
                            "offering_id": offering.offering_id,
                            "requested_seats": len(to_enroll),
                            "remaining_seats": max(remaining_seats, 0),
                            "capacity": offering.capacity,
                            "enrolled_count": offering.enrolled_count,
                        },
                    )

                for student_id, existing in to_enroll:
                    if teaching_repo.increment_offering_enrolled(offering.offering_id) != 1:
                        raise ConflictError(
                            "教学班剩余容量不足，自动选课已回滚",
                            {"offering_id": offering.offering_id},
                        )
                    if existing is None:
                        enrollment_id = academic_repo.insert_enrollment(
                            student_id, offering.offering_id
                        )
                        prior_status = None
                    else:
                        enrollment_id = existing.enrollment_id
                        prior_status = existing.status
                        academic_repo.update_enrollment_status(
                            enrollment_id, "enrolled"
                        )
                    academic_repo.insert_enrollment_status_change(
                        enrollment_id,
                        prior_status,
                        "enrolled",
                        _ASSIGNMENT_REASON,
                        principal.account_id,
                    )
                    if academic_repo.get_grade_by_enrollment(enrollment_id) is None:
                        academic_repo.insert_grade(
                            enrollment_id, student_id, offering.offering_id
                        )
                assignment_id = assignment_repo.insert(
                    class_id=class_group.class_id,
                    offering_id=offering.offering_id,
                    assigned_by=principal.account_id,
                )
                plans.append(
                    _OfferingPlan(
                        offering_id=offering.offering_id,
                        course_id=offering.course_id,
                        course_code=offering.course_code_snapshot,
                        course_name=offering.course_name_snapshot,
                        section_no=offering.section_no,
                        assignment_id=assignment_id,
                        status="assigned",
                        total_students=len(students),
                        newly_enrolled_count=len(to_enroll),
                        already_enrolled_count=already_enrolled,
                        skipped_completed_count=skipped_completed,
                        skipped_other_count=skipped_other,
                    )
                )

            items = tuple(
                ClassCourseAssignmentItemDTO(
                    offering_id=plan.offering_id,
                    course_id=plan.course_id,
                    course_code=plan.course_code,
                    course_name=plan.course_name,
                    section_no=plan.section_no,
                    assignment_id=plan.assignment_id,
                    status=plan.status,
                    total_students=plan.total_students,
                    newly_enrolled_count=plan.newly_enrolled_count,
                    already_enrolled_count=plan.already_enrolled_count,
                    skipped_completed_count=plan.skipped_completed_count,
                    skipped_other_count=plan.skipped_other_count,
                )
                for plan in plans
            )
            assigned_count = sum(1 for item in items if item.status == "assigned")
            existing_count = sum(1 for item in items if item.status == "existing")
            newly_enrolled = sum(item.newly_enrolled_count for item in items)
            already_enrolled = sum(item.already_enrolled_count for item in items)
            skipped_completed = sum(item.skipped_completed_count for item in items)
            skipped_other = sum(item.skipped_other_count for item in items)
            audit_id = self._audit.record(
                uow,
                action=_ASSIGNMENT_OPERATION,
                actor=principal,
                target_type="class_group",
                target_id=class_group.class_id,
                detail={
                    "class_id": class_group.class_id,
                    "offering_ids": list(offering_ids),
                    "assigned_course_count": assigned_count,
                    "existing_assignment_count": existing_count,
                    "newly_enrolled_count": newly_enrolled,
                    "already_enrolled_count": already_enrolled,
                    "skipped_completed_count": skipped_completed,
                    "skipped_other_count": skipped_other,
                    "items": [
                        {
                            "offering_id": item.offering_id,
                            "assignment_id": item.assignment_id,
                            "status": item.status,
                            "newly_enrolled_count": item.newly_enrolled_count,
                        }
                        for item in items
                    ],
                },
            )
            return ClassCourseAssignmentResultDTO(
                class_id=class_group.class_id,
                class_code=class_group.class_code,
                class_name=class_group.class_name,
                items=items,
                assigned_course_count=assigned_count,
                existing_assignment_count=existing_count,
                newly_enrolled_count=newly_enrolled,
                already_enrolled_count=already_enrolled,
                skipped_completed_count=skipped_completed,
                skipped_other_count=skipped_other,
                audit_id=audit_id,
            )

    def list_assignments(
        self, token: str, request: ClassCourseAssignmentQueryRequest
    ) -> PageResult[ClassCourseAssignmentDTO]:
        self._authorize(token)
        self._page(request.page)
        with self._uow.read() as uow:
            return ClassCourseAssignmentQueryService(uow).list_assignments(request)
