"""报表、成绩统计、预警与候选查询服务。"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from academic_backend.domain.reporting import rules as reporting_rules
from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.teaching import TeachingRepository
from academic_backend.interfaces.dto.common import PageRequest, PageResult
from academic_backend.interfaces.dto.reporting import (
    ClassGradeStatisticsDTO,
    ClassReportDTO,
    ClassReportRequest,
    ClassStatisticsRequest,
    ClassWarningRequest,
    CourseEnrollmentSummaryDTO,
    CourseSaturationDTO,
    EnrollmentReportRowDTO,
    GradeBandDTO,
    OfferingGradeStatisticsDTO,
    RoomUtilizationDTO,
    RoomUtilizationReportRequest,
    ScholarshipCandidateDTO,
    ScholarshipCandidateRequest,
    SemesterReportRequest,
    TeacherOfferingReportDTO,
    TeacherReportRequest,
    TeacherWorkloadDTO,
    TopCoursesRequest,
    WarningStudentDTO,
)
from academic_backend.interfaces.errors import NotFoundError, ValidationError


class ReportingQueryService(BaseQueryService):
    # --------------------------------------------------------------- classes
    def _class_info(self, class_id: int) -> dict[str, Any]:
        row = self._query_one(
            "SELECT class_code, class_name FROM class_group WHERE class_id = $1",
            (class_id,),
        )
        if row is None:
            raise NotFoundError("班级不存在", {"class_id": class_id})
        return row

    def _class_student_count(self, class_id: int) -> int:
        return int(
            self._scalar(
                "SELECT COUNT(*) FROM student WHERE current_class_id = $1 AND status = 'active'",
                (class_id,),
                0,
            )
        )

    def _class_student_summaries(
        self, class_id: int, semester_id: int
    ) -> list[dict[str, Any]]:
        rows = self._query(
            "SELECT s.student_id, s.student_no, p.full_name, cg.class_code, "
            "o.course_id, g.final_score FROM grade g "
            "JOIN enrollment e ON e.enrollment_id = g.enrollment_id "
            "JOIN course_offering o ON o.offering_id = g.offering_id "
            "JOIN student s ON s.student_id = g.student_id "
            "JOIN person p ON p.person_id = s.person_id "
            "LEFT JOIN class_group cg ON cg.class_id = s.current_class_id "
            "WHERE s.current_class_id = $1 AND o.semester_id = $2 "
            "AND g.status = 'published' AND g.final_score IS NOT NULL "
            "AND e.status IN ('enrolled', 'completed') "
            "ORDER BY s.student_id, o.course_id",
            (class_id, semester_id),
        )
        summaries: dict[int, dict[str, Any]] = {}
        for row in rows:
            student_id = int(row["student_id"])
            item = summaries.get(student_id)
            if item is None:
                item = {
                    "student_id": student_id,
                    "student_no": str(row["student_no"]),
                    "full_name": str(row["full_name"]),
                    "class_code": row.get("class_code"),
                    "scores": [],
                }
                summaries[student_id] = item
            item["scores"].append(Decimal(str(row["final_score"])))
        return list(summaries.values())

    @staticmethod
    def _bands(summary_bands) -> tuple[GradeBandDTO, ...]:
        return tuple(
            GradeBandDTO(
                label=band.label,
                min_score=band.min_score,
                max_score=band.max_score,
                count=band.count,
            )
            for band in summary_bands
        )

    def offering_grade_statistics(
        self, offering_id: int, thresholds: dict[str, Decimal]
    ) -> OfferingGradeStatisticsDTO:
        teaching_repo = TeachingRepository(self._uow)
        if teaching_repo.get_offering(offering_id) is None:
            raise NotFoundError("开课教学班不存在", {"offering_id": offering_id})
        rows = self._query(
            "SELECT g.final_score FROM grade g JOIN enrollment e ON e.enrollment_id = g.enrollment_id "
            "WHERE g.offering_id = $1 AND e.status IN ('enrolled', 'completed') "
            "AND g.final_score IS NOT NULL",
            (offering_id,),
        )
        scores = [Decimal(str(row["final_score"])) for row in rows]
        summary = reporting_rules.summarize_scores(scores, thresholds)
        student_count = int(
            self._scalar(
                "SELECT COUNT(*) FROM enrollment WHERE offering_id = $1 "
                "AND status IN ('enrolled', 'completed')",
                (offering_id,),
                0,
            )
        )
        return OfferingGradeStatisticsDTO(
            offering_id=offering_id,
            student_count=student_count,
            graded_count=summary.count,
            average_score=summary.average_score,
            maximum_score=summary.maximum_score,
            minimum_score=summary.minimum_score,
            pass_rate=summary.pass_rate,
            bands=self._bands(summary.bands),
        )

    def class_grade_statistics(
        self, class_id: int, semester_id: int, thresholds: dict[str, Decimal]
    ) -> ClassGradeStatisticsDTO:
        info = self._class_info(class_id)
        summaries = self._class_student_summaries(class_id, semester_id)
        scores = [score for item in summaries for score in item["scores"]]
        summary = reporting_rules.summarize_scores(scores, thresholds)
        return ClassGradeStatisticsDTO(
            class_id=class_id,
            class_code=str(info["class_code"]),
            class_name=str(info["class_name"]),
            semester_id=semester_id,
            student_count=self._class_student_count(class_id),
            graded_count=summary.count,
            average_score=summary.average_score,
            maximum_score=summary.maximum_score,
            minimum_score=summary.minimum_score,
            pass_rate=summary.pass_rate,
            bands=self._bands(summary.bands),
        )

    @staticmethod
    def _warning_items(
        summaries: list[dict[str, Any]], thresholds: dict[str, Decimal]
    ) -> list[WarningStudentDTO]:
        pass_score = reporting_rules.threshold(thresholds, "pass_score")
        warning_average = reporting_rules.threshold(thresholds, "warning_average_score")
        warning_failed = int(reporting_rules.threshold(thresholds, "warning_failed_courses"))
        items: list[WarningStudentDTO] = []
        for item in summaries:
            scores = item["scores"]
            if not scores:
                continue
            average = reporting_rules.quantize_score(
                sum(scores, Decimal("0")) / Decimal(len(scores))
            )
            failed = sum(1 for score in scores if score < pass_score)
            level = reporting_rules.warning_level(average, failed, thresholds)
            if level is None:
                continue
            reasons: list[str] = []
            if average < warning_average:
                reasons.append("平均分低于预警阈值")
            if failed >= warning_failed:
                reasons.append("不及格课程数达到预警阈值")
            items.append(
                WarningStudentDTO(
                    student_id=int(item["student_id"]),
                    student_no=str(item["student_no"]),
                    full_name=str(item["full_name"]),
                    class_code=item.get("class_code"),
                    average_score=average,
                    failed_courses=failed,
                    total_courses=len(scores),
                    warning_level=level,
                    reasons=tuple(reasons),
                )
            )
        items.sort(key=lambda item: (item.average_score, item.student_no))
        return items

    @staticmethod
    def _scholarship_items(
        summaries: list[dict[str, Any]], thresholds: dict[str, Decimal]
    ) -> list[ScholarshipCandidateDTO]:
        pass_score = reporting_rules.threshold(thresholds, "pass_score")
        items: list[ScholarshipCandidateDTO] = []
        for item in summaries:
            scores = item["scores"]
            if not scores:
                continue
            average = reporting_rules.quantize_score(
                sum(scores, Decimal("0")) / Decimal(len(scores))
            )
            failed = sum(1 for score in scores if score < pass_score)
            if not reporting_rules.is_scholarship_candidate(average, failed, thresholds):
                continue
            items.append(
                ScholarshipCandidateDTO(
                    student_id=int(item["student_id"]),
                    student_no=str(item["student_no"]),
                    full_name=str(item["full_name"]),
                    class_code=item.get("class_code"),
                    average_score=average,
                    total_courses=len(scores),
                    failed_courses=failed,
                )
            )
        items.sort(key=lambda item: (-item.average_score, item.student_no))
        return items

    def warning_students(
        self,
        class_id: int,
        semester_id: int,
        thresholds: dict[str, Decimal],
        page: PageRequest,
    ) -> PageResult[WarningStudentDTO]:
        self._class_info(class_id)
        items = self._warning_items(
            self._class_student_summaries(class_id, semester_id), thresholds
        )
        page_items = items[page.offset : page.offset + page.limit]
        return PageResult.of(page_items, len(items), page)

    def scholarship_candidates(
        self,
        class_id: int,
        semester_id: int,
        thresholds: dict[str, Decimal],
        page: PageRequest,
    ) -> PageResult[ScholarshipCandidateDTO]:
        self._class_info(class_id)
        items = self._scholarship_items(
            self._class_student_summaries(class_id, semester_id), thresholds
        )
        page_items = items[page.offset : page.offset + page.limit]
        return PageResult.of(page_items, len(items), page)

    def class_report(
        self, class_id: int, semester_id: int, thresholds: dict[str, Decimal]
    ) -> ClassReportDTO:
        info = self._class_info(class_id)
        summaries = self._class_student_summaries(class_id, semester_id)
        scores = [score for item in summaries for score in item["scores"]]
        summary = reporting_rules.summarize_scores(scores, thresholds)
        warnings = self._warning_items(summaries, thresholds)
        candidates = self._scholarship_items(summaries, thresholds)
        return ClassReportDTO(
            class_id=class_id,
            class_code=str(info["class_code"]),
            class_name=str(info["class_name"]),
            semester_id=semester_id,
            student_count=self._class_student_count(class_id),
            graded_count=summary.count,
            average_score=summary.average_score,
            pass_rate=summary.pass_rate,
            warning_count=len(warnings),
            scholarship_candidate_count=len(candidates),
            bands=self._bands(summary.bands),
        )

    # -------------------------------------------------------------- offerings
    def _offering_report_rows(
        self, semester_id: int, college_id: int | None
    ) -> list[dict[str, Any]]:
        if TeachingRepository(self._uow).get_semester(semester_id) is None:
            raise NotFoundError("学期不存在", {"semester_id": semester_id})
        conditions = ["o.semester_id = $1", "o.status <> 'cancelled'"]
        params: list[Any] = [semester_id]
        if college_id is not None:
            params.append(college_id)
            conditions.append(f"c.college_id = ${len(params)}")
        return self._query(
            "SELECT o.offering_id, o.semester_id, sem.semester_code, o.course_id, "
            "o.course_code_snapshot, o.course_name_snapshot, o.section_no, o.capacity, "
            "o.enrolled_count, o.status, c.college_id, col.college_name, "
            "pp.full_name AS primary_teacher_name FROM course_offering o "
            "JOIN course c ON c.course_id = o.course_id "
            "JOIN college col ON col.college_id = c.college_id "
            "JOIN semester sem ON sem.semester_id = o.semester_id "
            "LEFT JOIN teacher pt ON pt.teacher_id = o.primary_teacher_id "
            "LEFT JOIN person pp ON pp.person_id = pt.person_id "
            f"WHERE {' AND '.join(conditions)} ORDER BY o.offering_id",
            tuple(params),
        )

    def course_saturation_report(
        self, request: SemesterReportRequest
    ) -> PageResult[CourseSaturationDTO]:
        rows = self._offering_report_rows(request.semester_id, request.college_id)
        items = [
            CourseSaturationDTO(
                offering_id=int(row["offering_id"]),
                semester_id=int(row["semester_id"]),
                semester_code=row.get("semester_code"),
                course_id=int(row["course_id"]),
                course_code=str(row["course_code_snapshot"]),
                course_name=str(row["course_name_snapshot"]),
                section_no=str(row["section_no"]),
                college_id=int(row["college_id"]),
                college_name=row.get("college_name"),
                capacity=int(row["capacity"]),
                enrolled_count=int(row["enrolled_count"]),
                saturation_rate=reporting_rules.saturation_rate(
                    int(row["enrolled_count"]), int(row["capacity"])
                ),
                primary_teacher_name=row.get("primary_teacher_name"),
                status=str(row["status"]),
            )
            for row in rows
        ]
        page = request.page
        return PageResult.of(
            items[page.offset : page.offset + page.limit], len(items), page
        )

    def enrollment_report(
        self, request: SemesterReportRequest
    ) -> PageResult[EnrollmentReportRowDTO]:
        rows = self._offering_report_rows(request.semester_id, request.college_id)
        dropped_rows = self._query(
            "SELECT e.offering_id, COUNT(*) AS dropped_count FROM enrollment e "
            "JOIN course_offering o ON o.offering_id = e.offering_id "
            "WHERE o.semester_id = $1 AND e.status = 'dropped' GROUP BY e.offering_id",
            (request.semester_id,),
        )
        dropped = {int(row["offering_id"]): int(row["dropped_count"]) for row in dropped_rows}
        items = [
            EnrollmentReportRowDTO(
                offering_id=int(row["offering_id"]),
                semester_id=int(row["semester_id"]),
                semester_code=row.get("semester_code"),
                course_id=int(row["course_id"]),
                course_code=str(row["course_code_snapshot"]),
                course_name=str(row["course_name_snapshot"]),
                section_no=str(row["section_no"]),
                college_id=int(row["college_id"]),
                college_name=row.get("college_name"),
                capacity=int(row["capacity"]),
                enrolled_count=int(row["enrolled_count"]),
                dropped_count=dropped.get(int(row["offering_id"]), 0),
                saturation_rate=reporting_rules.saturation_rate(
                    int(row["enrolled_count"]), int(row["capacity"])
                ),
                status=str(row["status"]),
            )
            for row in rows
        ]
        page = request.page
        return PageResult.of(
            items[page.offset : page.offset + page.limit], len(items), page
        )

    def _course_summaries(
        self, semester_id: int, college_id: int | None
    ) -> list[CourseEnrollmentSummaryDTO]:
        rows = self._offering_report_rows(semester_id, college_id)
        grouped: dict[int, dict[str, Any]] = {}
        for row in rows:
            course_id = int(row["course_id"])
            entry = grouped.get(course_id)
            if entry is None:
                entry = {
                    "course_id": course_id,
                    "course_code": str(row["course_code_snapshot"]),
                    "course_name": str(row["course_name_snapshot"]),
                    "college_id": int(row["college_id"]),
                    "college_name": row.get("college_name"),
                    "offering_count": 0,
                    "total_capacity": 0,
                    "total_enrolled": 0,
                }
                grouped[course_id] = entry
            entry["offering_count"] += 1
            entry["total_capacity"] += int(row["capacity"])
            entry["total_enrolled"] += int(row["enrolled_count"])
        items = [
            CourseEnrollmentSummaryDTO(
                course_id=entry["course_id"],
                course_code=entry["course_code"],
                course_name=entry["course_name"],
                college_id=entry["college_id"],
                college_name=entry["college_name"],
                offering_count=entry["offering_count"],
                total_capacity=entry["total_capacity"],
                total_enrolled=entry["total_enrolled"],
                saturation_rate=reporting_rules.saturation_rate(
                    entry["total_enrolled"], entry["total_capacity"]
                ),
            )
            for entry in grouped.values()
        ]
        items.sort(key=lambda item: (-item.total_enrolled, item.course_code))
        return items

    def top_courses(self, request: TopCoursesRequest) -> list[CourseEnrollmentSummaryDTO]:
        if request.limit < 1 or request.limit > 100:
            raise ValidationError("limit 必须在 1-100 之间")
        return self._course_summaries(request.semester_id, request.college_id)[: request.limit]

    # --------------------------------------------------------------- teachers
    def _teacher_offering_rows(
        self,
        semester_id: int,
        college_id: int | None,
        teacher_id: int | None,
    ) -> list[dict[str, Any]]:
        if TeachingRepository(self._uow).get_semester(semester_id) is None:
            raise NotFoundError("学期不存在", {"semester_id": semester_id})
        conditions = ["o.semester_id = $1", "o.status <> 'cancelled'"]
        params: list[Any] = [semester_id]
        if college_id is not None:
            params.append(college_id)
            conditions.append(f"c.college_id = ${len(params)}")
        if teacher_id is not None:
            params.append(teacher_id)
            conditions.append(f"ot.teacher_id = ${len(params)}")
        return self._query(
            "SELECT ot.teacher_id, t.employee_no, p.full_name AS teacher_name, "
            "ot.teaching_role, ot.workload_hours, o.offering_id, o.semester_id, "
            "sem.semester_code, o.course_id, o.course_code_snapshot, o.course_name_snapshot, "
            "o.section_no, o.status, o.enrolled_count, o.capacity "
            "FROM offering_teacher ot "
            "JOIN teacher t ON t.teacher_id = ot.teacher_id "
            "JOIN person p ON p.person_id = t.person_id "
            "JOIN course_offering o ON o.offering_id = ot.offering_id "
            "JOIN course c ON c.course_id = o.course_id "
            "JOIN semester sem ON sem.semester_id = o.semester_id "
            f"WHERE {' AND '.join(conditions)} ORDER BY ot.teacher_id, o.offering_id",
            tuple(params),
        )

    def _schedule_counts(self, semester_id: int) -> dict[int, int]:
        rows = self._query(
            "SELECT sc.offering_id, COUNT(*) AS schedule_count FROM schedule sc "
            "JOIN course_offering o ON o.offering_id = sc.offering_id "
            "WHERE o.semester_id = $1 GROUP BY sc.offering_id",
            (semester_id,),
        )
        return {int(row["offering_id"]): int(row["schedule_count"]) for row in rows}

    def teacher_offering_report(
        self, request: TeacherReportRequest
    ) -> PageResult[TeacherOfferingReportDTO]:
        rows = self._teacher_offering_rows(
            request.semester_id, request.college_id, request.teacher_id
        )
        schedule_counts = self._schedule_counts(request.semester_id)
        items = [
            TeacherOfferingReportDTO(
                teacher_id=int(row["teacher_id"]),
                employee_no=str(row["employee_no"]),
                teacher_name=str(row["teacher_name"]),
                offering_id=int(row["offering_id"]),
                semester_id=int(row["semester_id"]),
                semester_code=row.get("semester_code"),
                course_id=int(row["course_id"]),
                course_code=str(row["course_code_snapshot"]),
                course_name=str(row["course_name_snapshot"]),
                section_no=str(row["section_no"]),
                teaching_role=str(row["teaching_role"]),
                workload_hours=(
                    Decimal(str(row["workload_hours"]))
                    if row.get("workload_hours") is not None
                    else None
                ),
                enrolled_count=int(row["enrolled_count"]),
                capacity=int(row["capacity"]),
                schedule_count=schedule_counts.get(int(row["offering_id"]), 0),
                offering_status=str(row["status"]),
            )
            for row in rows
        ]
        page = request.page
        return PageResult.of(
            items[page.offset : page.offset + page.limit], len(items), page
        )

    def teacher_workload_report(
        self, request: TeacherReportRequest
    ) -> PageResult[TeacherWorkloadDTO]:
        rows = self._teacher_offering_rows(
            request.semester_id, request.college_id, request.teacher_id
        )
        grouped: dict[int, dict[str, Any]] = {}
        for row in rows:
            teacher_id = int(row["teacher_id"])
            entry = grouped.get(teacher_id)
            if entry is None:
                entry = {
                    "teacher_id": teacher_id,
                    "employee_no": str(row["employee_no"]),
                    "teacher_name": str(row["teacher_name"]),
                    "offerings": set(),
                    "hours": Decimal("0"),
                    "total_enrolled": 0,
                }
                grouped[teacher_id] = entry
            entry["offerings"].add(int(row["offering_id"]))
            hours = row.get("workload_hours")
            if hours is not None:
                entry["hours"] += Decimal(str(hours))
            entry["total_enrolled"] += int(row["enrolled_count"])
        items = [
            TeacherWorkloadDTO(
                teacher_id=entry["teacher_id"],
                employee_no=entry["employee_no"],
                teacher_name=entry["teacher_name"],
                offering_count=len(entry["offerings"]),
                total_workload_hours=entry["hours"],
                total_enrolled_count=entry["total_enrolled"],
            )
            for entry in sorted(grouped.values(), key=lambda item: item["teacher_id"])
        ]
        page = request.page
        return PageResult.of(
            items[page.offset : page.offset + page.limit], len(items), page
        )

    # ------------------------------------------------------------- classrooms
    def room_utilization_report(
        self, request: RoomUtilizationReportRequest
    ) -> PageResult[RoomUtilizationDTO]:
        if TeachingRepository(self._uow).get_semester(request.semester_id) is None:
            raise NotFoundError("学期不存在", {"semester_id": request.semester_id})
        params: list[Any] = []
        where = ""
        if request.building:
            params.append(request.building)
            where = " WHERE building = $1"
        classrooms = self._query(
            f"SELECT * FROM classroom{where} ORDER BY classroom_id", tuple(params)
        )
        schedule_rows = self._query(
            "SELECT sc.classroom_id, sc.offering_id, sc.weekday, sc.start_period, "
            "sc.end_period, sc.start_week, sc.end_week FROM schedule sc "
            "JOIN course_offering o ON o.offering_id = sc.offering_id "
            "WHERE o.semester_id = $1 AND o.status <> 'cancelled'",
            (request.semester_id,),
        )
        by_classroom: dict[int, list[dict[str, Any]]] = {}
        for row in schedule_rows:
            by_classroom.setdefault(int(row["classroom_id"]), []).append(row)
        items: list[RoomUtilizationDTO] = []
        for classroom in classrooms:
            classroom_id = int(classroom["classroom_id"])
            schedules = by_classroom.get(classroom_id, [])
            occupancy: dict[int, dict[int, set[int]]] = {}
            offering_ids: set[int] = set()
            for row in schedules:
                offering_ids.add(int(row["offering_id"]))
                weekday = int(row["weekday"])
                week_map = occupancy.setdefault(weekday, {})
                for week in range(int(row["start_week"]), int(row["end_week"]) + 1):
                    periods = week_map.setdefault(week, set())
                    periods.update(
                        range(int(row["start_period"]), int(row["end_period"]) + 1)
                    )
            weekly_periods = sum(
                max((len(periods) for periods in week_map.values()), default=0)
                for week_map in occupancy.values()
            )
            items.append(
                RoomUtilizationDTO(
                    classroom_id=classroom_id,
                    building=str(classroom["building"]),
                    room_number=str(classroom["room_number"]),
                    capacity=int(classroom["capacity"]),
                    room_type=classroom.get("room_type"),
                    status=str(classroom["status"]),
                    offering_count=len(offering_ids),
                    scheduled_weekly_periods=weekly_periods,
                    available_weekly_slots=reporting_rules.ROOM_WEEKLY_SLOTS,
                    utilization_rate=reporting_rules.utilization_rate(weekly_periods),
                )
            )
        page = request.page
        return PageResult.of(
            items[page.offset : page.offset + page.limit], len(items), page
        )
