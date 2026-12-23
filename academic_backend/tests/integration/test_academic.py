from __future__ import annotations

import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from decimal import Decimal

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.academic import (
    DropRequest,
    EnterGradesRequest,
    EnrollRequest,
    EvaluationRequest,
    GradeChangeQueryRequest,
    GradeChangeRequest,
    GradeChangeReviewRequest,
    GradeEntryItem,
    OfferingGradeActionRequest,
    RosterQueryRequest,
    StudentCourseQueryRequest,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import (
    CreateClassRequest,
    CreateCollegeRequest,
    CreateMajorRequest,
    CreateStudentRequest,
    CreateTeacherRequest,
)
from academic_backend.interfaces.dto.teaching import (
    AddPrerequisiteRequest,
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    OfferingQueryRequest,
    UpdateOfferingStatusRequest,
    UpdateSemesterStatusRequest,
)
from academic_backend.interfaces.dto.timetable import (
    ClassroomTimetableRequest,
    TimetableQueryRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    PermissionDeniedError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class AcademicIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin_session = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.admin_token = cls.admin_session.session_token
        cls.suffix = secrets.token_hex(3)
        today = date.today()
        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.admin_token,
                CreateCollegeRequest(
                    college_code=f"AC{cls.suffix}", college_name="学业测试学院"
                ),
            ).resource_id
        )
        cls.major_id = int(
            cls.backend.admin.create_major(
                cls.admin_token,
                CreateMajorRequest(
                    college_id=cls.college_id,
                    major_code=f"AM{cls.suffix}",
                    major_name="软件工程",
                    duration_years=4,
                ),
            ).resource_id
        )
        cls.class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"AK{cls.suffix}",
                    class_name="软件一班",
                    grade_year=today.year,
                ),
            ).resource_id
        )
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.admin_token,
                CreateSemesterRequest(
                    semester_code=f"AS{cls.suffix}",
                    academic_year="2026-2027",
                    term=1,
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
        cls.classroom_id = int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=f"学业楼{cls.suffix}",
                    room_number="101",
                    capacity=60,
                ),
            ).resource_id
        )

        cls.teacher = cls._make_teacher()
        cls.student_one = cls._make_student("s1")
        cls.student_two = cls._make_student("s2")

    @classmethod
    def _make_person(cls, name: str) -> int:
        return int(
            cls.backend.admin.create_person(
                cls.admin_token, CreatePersonRequest(full_name=name)
            ).resource_id
        )

    @classmethod
    def _make_teacher(cls):
        person_id = cls._make_person("学业教师")
        teacher_id = int(
            cls.backend.admin.create_teacher(
                cls.admin_token,
                CreateTeacherRequest(
                    person_id=person_id,
                    employee_no=f"AT{cls.suffix}",
                    title="副教授",
                ),
            ).resource_id
        )
        username = f"ateacher{cls.suffix}"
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
        return {"teacher_id": teacher_id, "person_id": person_id, "session": session}

    @classmethod
    def _make_student(cls, label: str):
        person_id = cls._make_person(f"学业学生{label}")
        student_id = int(
            cls.backend.admin.create_student(
                cls.admin_token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"AS{cls.suffix}{label}",
                    major_id=cls.major_id,
                    admission_year=date.today().year,
                    initial_class_id=cls.class_id,
                ),
            ).resource_id
        )
        username = f"astu{label}{cls.suffix}"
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
        return {
            "student_id": student_id,
            "person_id": person_id,
            "account_id": session.account_id,
            "session": session,
        }

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _course(self, label: str) -> int:
        return int(
            self.backend.admin.create_course(
                self.admin_token,
                CreateCourseRequest(
                    course_code=f"{label}{self.suffix}",
                    course_name=f"学业课程{label}",
                    college_id=self.college_id,
                    credits=Decimal("2.0"),
                    total_hours=32,
                ),
            ).resource_id
        )

    def _offering(self, course_id: int, section: str = "01", capacity: int = 10) -> int:
        offering_id = int(
            self.backend.admin.create_offering(
                self.admin_token,
                CreateOfferingRequest(
                    semester_id=self.semester_id,
                    course_id=course_id,
                    section_no=section,
                    capacity=capacity,
                    primary_teacher_id=self.teacher["teacher_id"],
                ),
            ).resource_id
        )
        self.backend.admin.update_offering_status(
            self.admin_token,
            UpdateOfferingStatusRequest(offering_id=offering_id, status="open"),
        )
        return offering_id

    def _offering_row(self, offering_id: int):
        return self.backend.admin.get_offering(self.admin_token, offering_id)

    def _student_available_ids(self, session) -> set[int]:
        page = self.backend.student.available_courses(
            session.session_token,
            StudentCourseQueryRequest(page=PageRequest(1, 200), semester_id=self.semester_id),
        )
        return {item.offering_id for item in page.items}

    def test_concurrent_enrollment_does_not_exceed_capacity(self) -> None:
        course_id = self._course("W")
        offering_id = self._offering(course_id, capacity=1)

        def attempt(student):
            try:
                result = self.backend.student.enroll(
                    student["session"].session_token,
                    EnrollRequest(
                        offering_id,
                        idempotency_key=f"concurrent-{self.suffix}-{student['student_id']}",
                    ),
                )
                return ("enrolled", result)
            except BusinessRuleError as error:
                return ("rejected", str(error))

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(attempt, (self.student_one, self.student_two)))
        statuses = sorted(status for status, _ in outcomes)
        self.assertEqual(statuses, ["enrolled", "rejected"])
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 1)

    def test_available_enroll_drop_and_idempotency(self) -> None:
        course_id = self._course("X")
        offering_id = self._offering(course_id, capacity=2)
        token = self.student_one["session"].session_token
        self.assertIn(offering_id, self._student_available_ids(self.student_one["session"]))
        key = f"enroll-{self.suffix}-x"
        first = self.backend.student.enroll(token, EnrollRequest(offering_id, key))
        second = self.backend.student.enroll(token, EnrollRequest(offering_id, key))
        self.assertEqual(first.resource_id, second.resource_id)
        self.assertEqual(first.status, "enrolled")
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 1)
        self.assertNotIn(offering_id, self._student_available_ids(self.student_one["session"]))
        drop_key = f"drop-{self.suffix}-x"
        dropped = self.backend.student.drop(
            token, DropRequest(offering_id=offering_id, reason="时间冲突", idempotency_key=drop_key)
        )
        repeated = self.backend.student.drop(
            token, DropRequest(offering_id=offering_id, reason="时间冲突", idempotency_key=drop_key)
        )
        self.assertEqual(dropped.resource_id, repeated.resource_id)
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 0)
        self.backend.student.enroll(token, EnrollRequest(offering_id))
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 1)

    def test_capacity_limit_with_two_students(self) -> None:
        course_id = self._course("Y")
        offering_id = self._offering(course_id, capacity=1)
        self.backend.student.enroll(
            self.student_one["session"].session_token,
            EnrollRequest(offering_id, idempotency_key=f"cap-{self.suffix}-1"),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.student.enroll(
                self.student_two["session"].session_token,
                EnrollRequest(offering_id, idempotency_key=f"cap-{self.suffix}-2"),
            )
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 1)
        self.backend.student.drop(
            self.student_one["session"].session_token,
            DropRequest(offering_id=offering_id, reason="让出名额"),
        )
        result = self.backend.student.enroll(
            self.student_two["session"].session_token,
            EnrollRequest(offering_id, idempotency_key=f"cap-{self.suffix}-3"),
        )
        self.assertEqual(result.status, "enrolled")
        self.assertEqual(self._offering_row(offering_id).enrolled_count, 1)

    def test_prerequisite_grade_pipeline_change_and_evaluation(self) -> None:
        course_a = self._course("P")
        course_b = self._course("Q")
        self.backend.admin.add_prerequisite(
            self.admin_token,
            AddPrerequisiteRequest(
                course_id=course_b,
                prerequisite_course_id=course_a,
                min_score=Decimal("60"),
            ),
        )
        offering_a = self._offering(course_a)
        offering_b = self._offering(course_b)
        student_token = self.student_one["session"].session_token
        teacher_token = self.teacher["session"].session_token

        available_before = self._student_available_ids(self.student_one["session"])
        self.assertIn(offering_a, available_before)
        self.assertNotIn(offering_b, available_before)
        with self.assertRaises(BusinessRuleError):
            self.backend.student.enroll(
                student_token, EnrollRequest(offering_b, idempotency_key=f"prq-{self.suffix}-0")
            )

        enrollment_a = self.backend.student.enroll(
            student_token, EnrollRequest(offering_a, idempotency_key=f"prq-{self.suffix}-1")
        )
        self.assertEqual(enrollment_a.status, "enrolled")

        teacher_offerings = self.backend.teacher.list_offerings(
            teacher_token, OfferingQueryRequest(page=PageRequest(1, 50), semester_id=self.semester_id)
        )
        self.assertIn(offering_a, {item.offering_id for item in teacher_offerings.items})
        roster = self.backend.teacher.roster(
            teacher_token, RosterQueryRequest(offering_id=offering_a, page=PageRequest(1, 50))
        )
        target = next(item for item in roster.items if item.student_id == self.student_one["student_id"])
        self.assertEqual(target.enrollment_id, int(enrollment_a.resource_id))

        self.backend.teacher.enter_grades(
            teacher_token,
            EnterGradesRequest(
                offering_id=offering_a,
                entries=(
                    GradeEntryItem(
                        enrollment_id=target.enrollment_id,
                        usual_score=Decimal("80"),
                        exam_score=Decimal("90"),
                    ),
                ),
                idempotency_key=f"grade-{self.suffix}-a",
            ),
        )
        before_publish = self.backend.student.grades(
            student_token,
            StudentCourseQueryRequest(page=PageRequest(1, 100), semester_id=self.semester_id),
        )
        self.assertFalse(any(item.offering_id == offering_a for item in before_publish.items))
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.lock_grades(
                self.admin_token,
                OfferingGradeActionRequest(offering_id=offering_a),
            )
        self.backend.teacher.submit_grades(
            teacher_token,
            SubmitGradesRequest(
                offering_id=offering_a, idempotency_key=f"submit-{self.suffix}-a"
            ),
        )
        self.backend.admin.lock_grades(
            self.admin_token,
            OfferingGradeActionRequest(
                offering_id=offering_a, idempotency_key=f"lock-{self.suffix}-a"
            ),
        )
        self.backend.admin.publish_grades(
            self.admin_token,
            OfferingGradeActionRequest(
                offering_id=offering_a, idempotency_key=f"publish-{self.suffix}-a"
            ),
        )
        after_publish = self.backend.student.grades(
            student_token,
            StudentCourseQueryRequest(page=PageRequest(1, 100), semester_id=self.semester_id),
        )
        grade_a = next(item for item in after_publish.items if item.offering_id == offering_a)
        self.assertEqual(grade_a.final_score, Decimal("86.00"))
        self.assertEqual(grade_a.grade_point, Decimal("3.70"))

        available_after = self._student_available_ids(self.student_one["session"])
        self.assertIn(offering_b, available_after)
        enrollment_b = self.backend.student.enroll(
            student_token, EnrollRequest(offering_b, idempotency_key=f"prq-{self.suffix}-2")
        )
        self.backend.student.evaluate(
            student_token,
            EvaluationRequest(
                offering_id=offering_b,
                teaching_score=5,
                content_score=4,
                workload_score=3,
                comment="课程充实",
            ),
        )
        with self.assertRaises(ConflictError):
            self.backend.student.evaluate(
                student_token,
                EvaluationRequest(
                    offering_id=offering_b,
                    teaching_score=5,
                    content_score=4,
                    workload_score=3,
                ),
            )
        self.backend.teacher.enter_grades(
            teacher_token,
            EnterGradesRequest(
                offering_id=offering_b,
                entries=(
                    GradeEntryItem(
                        enrollment_id=int(enrollment_b.resource_id),
                        usual_score=Decimal("70"),
                        exam_score=Decimal("80"),
                    ),
                ),
                idempotency_key=f"grade-{self.suffix}-b",
            ),
        )
        self.backend.teacher.submit_grades(
            teacher_token,
            SubmitGradesRequest(
                offering_id=offering_b, idempotency_key=f"submit-{self.suffix}-b"
            ),
        )
        self.backend.admin.lock_grades(
            self.admin_token,
            OfferingGradeActionRequest(
                offering_id=offering_b, idempotency_key=f"lock-{self.suffix}-b"
            ),
        )
        self.backend.admin.publish_grades(
            self.admin_token,
            OfferingGradeActionRequest(
                offering_id=offering_b, idempotency_key=f"publish-{self.suffix}-b"
            ),
        )
        grades_b = self.backend.student.grades(
            student_token,
            StudentCourseQueryRequest(page=PageRequest(1, 100), semester_id=self.semester_id),
        )
        grade_b = next(item for item in grades_b.items if item.offering_id == offering_b)
        self.assertEqual(grade_b.final_score, Decimal("76.00"))

        change = self.backend.teacher.request_grade_change(
            teacher_token,
            GradeChangeRequest(
                grade_id=grade_b.grade_id,
                new_score=Decimal("90"),
                reason="复核平时成绩登记错误",
                idempotency_key=f"change-{self.suffix}-b",
            ),
        )
        self.assertEqual(change.status, "pending")
        change_list = self.backend.admin.list_grade_changes(
            self.admin_token,
            GradeChangeQueryRequest(
                page=PageRequest(1, 50), offering_id=offering_b, status="pending"
            ),
        )
        self.assertTrue(any(item.change_id == change.resource_id for item in change_list.items))
        self.backend.admin.review_grade_change(
            self.admin_token,
            GradeChangeReviewRequest(
                change_id=int(change.resource_id),
                approved=True,
                remark="同意",
                idempotency_key=f"review-{self.suffix}",
            ),
        )
        final_grades = self.backend.student.grades(
            student_token,
            StudentCourseQueryRequest(page=PageRequest(1, 100), semester_id=self.semester_id),
        )
        changed = next(item for item in final_grades.items if item.offering_id == offering_b)
        self.assertEqual(changed.final_score, Decimal("90.00"))

    def test_student_cannot_use_teacher_operations(self) -> None:
        course_id = self._course("Z")
        offering_id = self._offering(course_id)
        with self.assertRaises(PermissionDeniedError):
            self.backend.teacher.roster(
                self.student_one["session"].session_token,
                RosterQueryRequest(offering_id=offering_id, page=PageRequest(1, 10)),
            )

    def test_timetables_and_current_affiliation(self) -> None:
        course_id = self._course("T")
        offering_id = self._offering(course_id)
        schedule = self.backend.admin.create_schedule(
            self.admin_token,
            CreateScheduleRequest(
                offering_id=offering_id,
                classroom_id=self.classroom_id,
                weekday=3,
                start_period=3,
                end_period=4,
                start_week=1,
                end_week=16,
            ),
        )
        schedule_id = int(schedule.resource_id)
        student_token = self.student_one["session"].session_token
        self.backend.student.enroll(
            student_token,
            EnrollRequest(offering_id, idempotency_key=f"timetable-{self.suffix}"),
        )
        student_timetable = self.backend.student.timetable(
            student_token, TimetableQueryRequest(semester_id=self.semester_id)
        )
        self.assertIn(schedule_id, {item.schedule_id for item in student_timetable})
        teacher_timetable = self.backend.teacher.timetable(
            self.teacher["session"].session_token,
            TimetableQueryRequest(semester_id=self.semester_id),
        )
        self.assertIn(schedule_id, {item.schedule_id for item in teacher_timetable})
        classroom_timetable = self.backend.admin.classroom_timetable(
            self.admin_token,
            ClassroomTimetableRequest(
                classroom_id=self.classroom_id, semester_id=self.semester_id
            ),
        )
        self.assertIn(schedule_id, {item.schedule_id for item in classroom_timetable})
        filtered = self.backend.student.timetable(
            student_token,
            TimetableQueryRequest(semester_id=self.semester_id, weekday=3),
        )
        self.assertIn(schedule_id, {item.schedule_id for item in filtered})
        empty = self.backend.student.timetable(
            student_token,
            TimetableQueryRequest(semester_id=self.semester_id, weekday=5),
        )
        self.assertNotIn(schedule_id, {item.schedule_id for item in empty})

        affiliation = self.backend.student.affiliation(student_token)
        self.assertEqual(affiliation.class_id, self.class_id)
        self.assertEqual(affiliation.major_id, self.major_id)
        self.assertEqual(affiliation.college_id, self.college_id)
        self.assertEqual(affiliation.grade_year, date.today().year)
        admin_affiliation = self.backend.admin.get_student_affiliation(
            self.admin_token, self.student_one["student_id"]
        )
        self.assertEqual(admin_affiliation.student_id, self.student_one["student_id"])
        profile = self.backend.student.profile(student_token)
        self.assertEqual(profile.grade_year, date.today().year)
        self.assertIsNotNone(profile.expected_graduation_year)


if __name__ == "__main__":
    unittest.main()
