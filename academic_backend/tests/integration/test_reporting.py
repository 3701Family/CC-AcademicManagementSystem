from __future__ import annotations

import os
import secrets
import tempfile
import unittest
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.academic import (
    EnterGradesRequest,
    EnrollRequest,
    GradeEntryItem,
    OfferingGradeActionRequest,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import (
    AssignCounselorRequest,
    ClassQueryRequest,
    CreateClassRequest,
    CreateCollegeRequest,
    CreateCounselorRequest,
    CreateMajorRequest,
    CreateStudentRequest,
    CreateTeacherRequest,
)
from academic_backend.interfaces.dto.reporting import (
    ClassReportRequest,
    ClassStatisticsRequest,
    ClassWarningRequest,
    ReportExportRequest,
    RoomUtilizationReportRequest,
    ScholarshipCandidateRequest,
    SemesterReportRequest,
    TeacherReportRequest,
    TopCoursesRequest,
)
from academic_backend.interfaces.dto.system import ExportTaskQueryRequest
from academic_backend.interfaces.dto.teaching import (
    AssignOfferingTeacherRequest,
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    UpdateOfferingStatusRequest,
    UpdateSemesterStatusRequest,
)
from academic_backend.interfaces.errors import PermissionDeniedError

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class ReportingIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.admin_token = cls.admin.session_token
        cls.suffix = secrets.token_hex(3)
        today = date.today()
        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.admin_token,
                CreateCollegeRequest(
                    college_code=f"RC{cls.suffix}", college_name="报表测试学院"
                ),
            ).resource_id
        )
        cls.major_id = int(
            cls.backend.admin.create_major(
                cls.admin_token,
                CreateMajorRequest(
                    college_id=cls.college_id,
                    major_code=f"RM{cls.suffix}",
                    major_name="数据科学",
                    duration_years=4,
                ),
            ).resource_id
        )
        cls.class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"R1{cls.suffix}",
                    class_name="数据一班",
                    grade_year=today.year,
                ),
            ).resource_id
        )
        cls.other_class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"R2{cls.suffix}",
                    class_name="数据二班",
                    grade_year=today.year,
                ),
            ).resource_id
        )
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.admin_token,
                CreateSemesterRequest(
                    semester_code=f"RS{cls.suffix}",
                    academic_year="2026-2027",
                    term=2,
                    start_date=today - timedelta(days=30),
                    end_date=today + timedelta(days=90),
                    selection_start=today - timedelta(days=5),
                    selection_end=today + timedelta(days=10),
                    grade_entry_start=today - timedelta(days=5),
                    grade_entry_end=today + timedelta(days=60),
                    is_current=True,
                ),
            ).resource_id
        )
        cls.backend.admin.update_semester_status(
            cls.admin_token,
            UpdateSemesterStatusRequest(semester_id=cls.semester_id, status="active"),
        )
        cls.building = f"报表楼{cls.suffix}"
        cls.classroom_id = int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=cls.building, room_number="201", capacity=60
                ),
            ).resource_id
        )
        cls.teacher_id, cls.teacher_token = cls._make_teacher()
        cls.student_one = cls._make_student("s1")
        cls.student_two = cls._make_student("s2")
        cls.counselor_id, cls.counselor_token = cls._make_counselor()
        cls.backend.admin.assign_counselor(
            cls.admin_token,
            AssignCounselorRequest(
                counselor_id=cls.counselor_id, class_id=cls.class_id
            ),
        )
        cls.course_a = cls._course("A")
        cls.course_b = cls._course("B")
        cls.offering_a = cls._offering(cls.course_a)
        cls.offering_b = cls._offering(cls.course_b)
        for offering_id in (cls.offering_a, cls.offering_b):
            cls.backend.admin.assign_offering_teacher(
                cls.admin_token,
                AssignOfferingTeacherRequest(
                    offering_id=offering_id,
                    teacher_id=cls.teacher_id,
                    teaching_role="lecturer",
                    workload_hours=Decimal("32"),
                ),
            )
        cls.backend.admin.create_schedule(
            cls.admin_token,
            CreateScheduleRequest(
                offering_id=cls.offering_a,
                classroom_id=cls.classroom_id,
                weekday=1,
                start_period=1,
                end_period=2,
                start_week=1,
                end_week=16,
            ),
        )
        cls.backend.admin.create_schedule(
            cls.admin_token,
            CreateScheduleRequest(
                offering_id=cls.offering_b,
                classroom_id=cls.classroom_id,
                weekday=2,
                start_period=3,
                end_period=4,
                start_week=1,
                end_week=16,
            ),
        )
        cls.enrollments = {}
        for label, student in (("s1", cls.student_one), ("s2", cls.student_two)):
            for offering_id in (cls.offering_a, cls.offering_b):
                cls.enrollments[(label, offering_id)] = int(
                    cls.backend.student.enroll(
                        student["session"].session_token,
                        EnrollRequest(
                            offering_id,
                            idempotency_key=f"report-enroll-{label}-{offering_id}-{cls.suffix}",
                        ),
                    ).resource_id
                )
        cls._publish_grades()

    @classmethod
    def _make_person(cls, name: str) -> int:
        return int(
            cls.backend.admin.create_person(
                cls.admin_token, CreatePersonRequest(full_name=name)
            ).resource_id
        )

    @classmethod
    def _make_teacher(cls):
        person_id = cls._make_person("报表教师")
        teacher_id = int(
            cls.backend.admin.create_teacher(
                cls.admin_token,
                CreateTeacherRequest(
                    person_id=person_id, employee_no=f"RT{cls.suffix}", title="讲师"
                ),
            ).resource_id
        )
        username = f"rteacher{cls.suffix}"
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Teacher123!",
                role_codes=("teacher",),
            ),
        )
        session = cls.backend.auth.login(
            LoginRequest(username=username, password="Teacher123!")
        )
        return teacher_id, session.session_token

    @classmethod
    def _make_student(cls, label: str) -> dict:
        person_id = cls._make_person(f"报表学生{label}")
        student_id = int(
            cls.backend.admin.create_student(
                cls.admin_token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"RS{cls.suffix}{label}",
                    major_id=cls.major_id,
                    admission_year=date.today().year,
                    initial_class_id=cls.class_id,
                ),
            ).resource_id
        )
        username = f"rstu{label}{cls.suffix}"
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Student123!",
                role_codes=("student",),
            ),
        )
        session = cls.backend.auth.login(
            LoginRequest(username=username, password="Student123!")
        )
        return {"student_id": student_id, "session": session}

    @classmethod
    def _make_counselor(cls):
        person_id = cls._make_person("报表辅导员")
        counselor_id = int(
            cls.backend.admin.create_counselor(
                cls.admin_token,
                CreateCounselorRequest(
                    person_id=person_id, employee_no=f"RC{cls.suffix}", title="辅导员"
                ),
            ).resource_id
        )
        username = f"rcoun{cls.suffix}"
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Counselor123!",
                role_codes=("counselor",),
            ),
        )
        session = cls.backend.auth.login(
            LoginRequest(username=username, password="Counselor123!")
        )
        return counselor_id, session.session_token

    @classmethod
    def _course(cls, label: str) -> int:
        return int(
            cls.backend.admin.create_course(
                cls.admin_token,
                CreateCourseRequest(
                    course_code=f"R{label}{cls.suffix}",
                    course_name=f"报表课程{label}",
                    college_id=cls.college_id,
                    credits=Decimal("3.0"),
                    total_hours=48,
                ),
            ).resource_id
        )

    @classmethod
    def _offering(cls, course_id: int) -> int:
        offering_id = int(
            cls.backend.admin.create_offering(
                cls.admin_token,
                CreateOfferingRequest(
                    semester_id=cls.semester_id,
                    course_id=course_id,
                    section_no="01",
                    capacity=10,
                    primary_teacher_id=cls.teacher_id,
                ),
            ).resource_id
        )
        cls.backend.admin.update_offering_status(
            cls.admin_token,
            UpdateOfferingStatusRequest(offering_id=offering_id, status="open"),
        )
        return offering_id

    @classmethod
    def _publish_grades(cls) -> None:
        scores = {
            cls.offering_a: {"s1": "90", "s2": "50"},
            cls.offering_b: {"s1": "90", "s2": "55"},
        }
        for offering_id, by_student in scores.items():
            entries = tuple(
                GradeEntryItem(
                    enrollment_id=cls.enrollments[(label, offering_id)],
                    usual_score=Decimal(score),
                    exam_score=Decimal(score),
                )
                for label, score in by_student.items()
            )
            cls.backend.teacher.enter_grades(
                cls.teacher_token,
                EnterGradesRequest(
                    offering_id=offering_id,
                    entries=entries,
                    idempotency_key=f"report-grade-{offering_id}-{cls.suffix}",
                ),
            )
            cls.backend.teacher.submit_grades(
                cls.teacher_token,
                SubmitGradesRequest(
                    offering_id=offering_id,
                    idempotency_key=f"report-submit-{offering_id}-{cls.suffix}",
                ),
            )
            cls.backend.admin.lock_grades(
                cls.admin_token,
                OfferingGradeActionRequest(
                    offering_id=offering_id,
                    idempotency_key=f"report-lock-{offering_id}-{cls.suffix}",
                ),
            )
            cls.backend.admin.publish_grades(
                cls.admin_token,
                OfferingGradeActionRequest(
                    offering_id=offering_id,
                    idempotency_key=f"report-publish-{offering_id}-{cls.suffix}",
                ),
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def test_teacher_grade_statistics(self) -> None:
        stats = self.backend.teacher.grade_statistics(
            self.teacher_token, self.offering_a
        )
        self.assertEqual(stats.student_count, 2)
        self.assertEqual(stats.graded_count, 2)
        self.assertEqual(stats.average_score, Decimal("70.00"))
        self.assertEqual(stats.maximum_score, Decimal("90"))
        self.assertEqual(stats.minimum_score, Decimal("50"))
        self.assertEqual(stats.pass_rate, Decimal("0.5000"))
        self.assertEqual(
            {band.label: band.count for band in stats.bands},
            {"优秀": 1, "良好": 0, "及格": 0, "不及格": 1},
        )

    def test_reporting_facade_reports(self) -> None:
        request = SemesterReportRequest(
            semester_id=self.semester_id, page=PageRequest(1, 50)
        )
        enrollment = self.backend.reporting.enrollment_report(
            self.admin_token, request
        )
        self.assertEqual(enrollment.total, 2)
        admin_enrollment = self.backend.admin.enrollment_report(
            self.admin_token, request
        )
        self.assertEqual(admin_enrollment.total, enrollment.total)
        row = next(item for item in enrollment.items if item.offering_id == self.offering_a)
        self.assertEqual(row.enrolled_count, 2)
        self.assertEqual(row.dropped_count, 0)
        self.assertEqual(row.saturation_rate, Decimal("0.2000"))
        saturation = self.backend.reporting.course_saturation(
            self.admin_token, request
        )
        self.assertEqual(saturation.total, 2)
        self.assertTrue(all(item.status == "open" for item in saturation.items))

        teacher_request = TeacherReportRequest(
            semester_id=self.semester_id, page=PageRequest(1, 50)
        )
        teaching = self.backend.reporting.teacher_teaching_report(
            self.admin_token, teacher_request
        )
        self.assertEqual(teaching.total, 2)
        self.assertTrue(all(item.schedule_count == 1 for item in teaching.items))
        workload = self.backend.reporting.teacher_workload(
            self.admin_token, teacher_request
        )
        self.assertEqual(workload.total, 1)
        self.assertEqual(workload.items[0].offering_count, 2)
        self.assertEqual(workload.items[0].total_workload_hours, Decimal("64"))
        self.assertEqual(workload.items[0].total_enrolled_count, 4)

        room = self.backend.reporting.room_utilization(
            self.admin_token,
            RoomUtilizationReportRequest(
                semester_id=self.semester_id,
                building=self.building,
                page=PageRequest(1, 50),
            ),
        )
        self.assertEqual(room.total, 1)
        self.assertEqual(room.items[0].scheduled_weekly_periods, 4)
        self.assertEqual(room.items[0].available_weekly_slots, 140)
        self.assertEqual(room.items[0].utilization_rate, Decimal("0.0286"))
        top = self.backend.reporting.top_courses(
            self.admin_token,
            TopCoursesRequest(semester_id=self.semester_id, limit=1),
        )
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0].total_enrolled, 2)

    def test_counselor_class_scope_and_reports(self) -> None:
        classes = self.backend.counselor.list_classes(
            self.counselor_token,
            ClassQueryRequest(page=PageRequest(1, 50)),
        )
        self.assertEqual(classes.total, 1)
        self.assertEqual(classes.items[0].class_id, self.class_id)
        students = self.backend.counselor.list_class_students(
            self.counselor_token, self.class_id, PageRequest(1, 50)
        )
        self.assertEqual(students.total, 2)

        statistics = self.backend.counselor.class_grade_statistics(
            self.counselor_token,
            ClassStatisticsRequest(
                class_id=self.class_id, semester_id=self.semester_id
            ),
        )
        self.assertEqual(statistics.graded_count, 4)
        self.assertEqual(statistics.average_score, Decimal("71.25"))
        self.assertEqual(statistics.pass_rate, Decimal("0.5000"))

        warnings = self.backend.counselor.warning_students(
            self.counselor_token,
            ClassWarningRequest(
                class_id=self.class_id,
                semester_id=self.semester_id,
                page=PageRequest(1, 50),
            ),
        )
        self.assertEqual(warnings.total, 1)
        self.assertEqual(warnings.items[0].student_no, f"RS{self.suffix}s2")
        self.assertEqual(warnings.items[0].warning_level, "serious")
        candidates = self.backend.counselor.scholarship_candidates(
            self.counselor_token,
            ScholarshipCandidateRequest(
                class_id=self.class_id,
                semester_id=self.semester_id,
                page=PageRequest(1, 50),
            ),
        )
        self.assertEqual(candidates.total, 1)
        self.assertEqual(candidates.items[0].student_no, f"RS{self.suffix}s1")

        report = self.backend.counselor.class_report(
            self.counselor_token,
            ClassReportRequest(class_id=self.class_id, semester_id=self.semester_id),
        )
        self.assertEqual(report.warning_count, 1)
        self.assertEqual(report.scholarship_candidate_count, 1)
        self.assertEqual(report.average_score, Decimal("71.25"))

        with self.assertRaises(PermissionDeniedError):
            self.backend.counselor.warning_students(
                self.counselor_token,
                ClassWarningRequest(
                    class_id=self.other_class_id,
                    semester_id=self.semester_id,
                    page=PageRequest(1, 10),
                ),
            )

    def test_reporting_requires_report_view_permission(self) -> None:
        request = SemesterReportRequest(
            semester_id=self.semester_id, page=PageRequest(1, 10)
        )
        with self.assertRaises(PermissionDeniedError):
            self.backend.reporting.enrollment_report(self.teacher_token, request)
        with self.assertRaises(PermissionDeniedError):
            self.backend.reporting.enrollment_report(self.counselor_token, request)

    def test_report_export_creates_csv_and_task(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            config = replace(
                self.backend.config, export_dir=Path(temp)
            )
            backend = create_backend(config)
            try:
                session = backend.auth.login(
                    LoginRequest(username="it_admin", password="ItAdmin123!")
                )
                result = backend.reporting.export_report(
                    session.session_token,
                    ReportExportRequest(
                        report_type="enrollment", semester_id=self.semester_id
                    ),
                )
                self.assertEqual(result.status, "completed")
                self.assertEqual(result.row_count, 2)
                csv_path = Path(result.file_path)
                self.assertTrue(csv_path.is_file())
                content = csv_path.read_text(encoding="utf-8-sig")
                self.assertIn("offering_id", content.splitlines()[0])
                tasks = backend.system.list_export_tasks(
                    session.session_token,
                    ExportTaskQueryRequest(page=PageRequest(1, 20)),
                )
                self.assertTrue(any(item.task_id == result.task_id for item in tasks.items))
            finally:
                backend.close()


if __name__ == "__main__":
    unittest.main()
