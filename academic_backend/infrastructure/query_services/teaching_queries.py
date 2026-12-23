"""教学资源只读查询服务。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import to_date, to_decimal
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.interfaces.dto.common import PageResult
from academic_backend.interfaces.dto.teaching import (
    ClassroomDTO,
    ClassroomQueryRequest,
    CourseDTO,
    CourseQueryRequest,
    OfferingDTO,
    OfferingDetailDTO,
    OfferingQueryRequest,
    OfferingTeacherDTO,
    PrerequisiteDTO,
    ScheduleDTO,
    SemesterDTO,
    SemesterQueryRequest,
)
from academic_backend.interfaces.errors import NotFoundError


def _offering_dto(row: dict[str, Any]) -> OfferingDTO:
    return OfferingDTO(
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
        credits=to_decimal(row["credits_snapshot"]),
        course_type=row.get("course_type_snapshot"),
        remark=row.get("remark"),
    )


def _schedule_dto(row: dict[str, Any]) -> ScheduleDTO:
    return ScheduleDTO(
        schedule_id=int(row["schedule_id"]),
        offering_id=int(row["offering_id"]),
        course_code=row.get("course_code_snapshot"),
        course_name=row.get("course_name_snapshot"),
        classroom_id=int(row["classroom_id"]),
        building=row.get("building"),
        room_number=row.get("room_number"),
        weekday=int(row["weekday"]),
        start_period=int(row["start_period"]),
        end_period=int(row["end_period"]),
        start_week=int(row["start_week"]),
        end_week=int(row["end_week"]),
        schedule_type=row.get("schedule_type"),
    )


def _offering_teacher_dto(row: dict[str, Any]) -> OfferingTeacherDTO:
    return OfferingTeacherDTO(
        offering_teacher_id=int(row["offering_teacher_id"]),
        offering_id=int(row["offering_id"]),
        teacher_id=int(row["teacher_id"]),
        teacher_name=row.get("teacher_name"),
        employee_no=row.get("employee_no"),
        teaching_role=str(row["teaching_role"]),
        workload_hours=to_decimal(row.get("workload_hours")),
        is_primary=(
            row.get("primary_teacher_id") is not None
            and int(row["primary_teacher_id"]) == int(row["teacher_id"])
        ),
    )


class TeachingQueryService(BaseQueryService):
    def list_courses(self, request: CourseQueryRequest) -> PageResult[CourseDTO]:
        rows, total = TeachingRepository(self._uow).list_course_rows(
            request.page, request.keyword, request.college_id, request.status
        )
        items = []
        for row in rows:
            items.append(
                CourseDTO(
                    course_id=int(row["course_id"]),
                    course_code=str(row["course_code"]),
                    course_name=str(row["course_name"]),
                    college_id=int(row["college_id"]),
                    college_name=row.get("college_name"),
                    credits=to_decimal(row["credits"]),
                    total_hours=int(row["total_hours"]),
                    course_type=row.get("course_type"),
                    description=row.get("description"),
                    status=str(row["status"]),
                )
            )
        return PageResult.of(items, total, request.page)

    def get_course(self, course_id: int) -> CourseDTO:
        row = TeachingRepository(self._uow).get_course_row(course_id)
        if row is None:
            raise NotFoundError("课程不存在", {"course_id": course_id})
        return CourseDTO(
            course_id=int(row["course_id"]),
            course_code=str(row["course_code"]),
            course_name=str(row["course_name"]),
            college_id=int(row["college_id"]),
            college_name=row.get("college_name"),
            credits=to_decimal(row["credits"]),
            total_hours=int(row["total_hours"]),
            course_type=row.get("course_type"),
            description=row.get("description"),
            status=str(row["status"]),
        )

    def list_prerequisites(self, course_id: int) -> list[PrerequisiteDTO]:
        rows = TeachingRepository(self._uow).list_prerequisite_rows(course_id)
        return [
            PrerequisiteDTO(
                prerequisite_id=int(row["prerequisite_id"]),
                course_id=int(row["course_id"]),
                course_code=row.get("course_code"),
                course_name=row.get("course_name"),
                prerequisite_course_id=int(row["prerequisite_course_id"]),
                prerequisite_course_code=row.get("prerequisite_course_code"),
                prerequisite_course_name=row.get("prerequisite_course_name"),
                min_score=to_decimal(row["min_score"]),
            )
            for row in rows
        ]

    def list_semesters(self, request: SemesterQueryRequest) -> PageResult[SemesterDTO]:
        rows, total = TeachingRepository(self._uow).list_semester_rows(
            request.page, request.status, request.is_current
        )
        return PageResult.of([self._semester_dto(row) for row in rows], total, request.page)

    def get_semester(self, semester_id: int) -> SemesterDTO:
        semester = TeachingRepository(self._uow).get_semester(semester_id)
        if semester is None:
            raise NotFoundError("学期不存在", {"semester_id": semester_id})
        return SemesterDTO.from_entity(semester)

    def get_current_semester(self) -> SemesterDTO | None:
        semester = TeachingRepository(self._uow).get_current_semester()
        return SemesterDTO.from_entity(semester) if semester else None

    def list_classrooms(self, request: ClassroomQueryRequest) -> PageResult[ClassroomDTO]:
        rows, total = TeachingRepository(self._uow).list_classroom_rows(
            request.page, request.keyword, request.status
        )
        return PageResult.of(
            [
                ClassroomDTO(
                    classroom_id=int(row["classroom_id"]),
                    building=str(row["building"]),
                    room_number=str(row["room_number"]),
                    capacity=int(row["capacity"]),
                    room_type=row.get("room_type"),
                    status=str(row["status"]),
                )
                for row in rows
            ],
            total,
            request.page,
        )

    def list_offerings(self, request: OfferingQueryRequest) -> PageResult[OfferingDTO]:
        rows, total = TeachingRepository(self._uow).list_offering_rows(
            request.page,
            request.semester_id,
            request.course_id,
            request.teacher_id,
            request.status,
            request.keyword,
        )
        return PageResult.of([_offering_dto(row) for row in rows], total, request.page)

    def get_offering(self, offering_id: int) -> OfferingDTO:
        row = TeachingRepository(self._uow).get_offering_row(offering_id)
        if row is None:
            raise NotFoundError("开课教学班不存在", {"offering_id": offering_id})
        return _offering_dto(row)

    def get_offering_detail(self, offering_id: int) -> OfferingDetailDTO:
        repo = TeachingRepository(self._uow)
        row = repo.get_offering_row(offering_id)
        if row is None:
            raise NotFoundError("开课教学班不存在", {"offering_id": offering_id})
        teachers = tuple(
            _offering_teacher_dto(item) for item in repo.list_offering_teacher_rows(offering_id)
        )
        schedules = tuple(
            _schedule_dto(item) for item in repo.list_schedule_rows(offering_id)
        )
        return OfferingDetailDTO(
            offering=_offering_dto(row),
            teachers=teachers,
            schedules=schedules,
        )

    def list_schedules(self, offering_id: int) -> list[ScheduleDTO]:
        rows = TeachingRepository(self._uow).list_schedule_rows(offering_id)
        return [_schedule_dto(row) for row in rows]

    def list_offering_teachers(self, offering_id: int) -> list[OfferingTeacherDTO]:
        rows = TeachingRepository(self._uow).list_offering_teacher_rows(offering_id)
        return [_offering_teacher_dto(row) for row in rows]

    @staticmethod
    def _semester_dto(row: dict[str, Any]) -> SemesterDTO:
        return SemesterDTO(
            semester_id=int(row["semester_id"]),
            semester_code=str(row["semester_code"]),
            academic_year=str(row["academic_year"]),
            term=int(row["term"]),
            start_date=to_date(row["start_date"]),
            end_date=to_date(row["end_date"]),
            selection_start=to_date(row.get("selection_start")),
            selection_end=to_date(row.get("selection_end")),
            grade_entry_start=to_date(row.get("grade_entry_start")),
            grade_entry_end=to_date(row.get("grade_entry_end")),
            status=str(row["status"]),
            is_current=bool(row.get("is_current")),
        )
