from __future__ import annotations

import os
import secrets
import unittest
from datetime import date, timedelta
from decimal import Decimal

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.academic import (
    DropRequest,
    EnrollRequest,
    StudentCourseQueryRequest,
)
from academic_backend.interfaces.dto.class_assignment import (
    ClassCourseAssignmentQueryRequest,
    ClassCourseAssignmentRequest,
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
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    UpdateOfferingStatusRequest,
    UpdateSemesterStatusRequest,
)
from academic_backend.interfaces.errors import (
    ConflictError,
    PermissionDeniedError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class ClassCourseAssignmentIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        admin_session = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        )
        cls.admin_token = admin_session.session_token
        cls.admin_account_id = admin_session.account_id
        cls.suffix = secrets.token_hex(4)
        cls.today = date.today()
        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.admin_token,
                CreateCollegeRequest(
                    college_code=f"CA{cls.suffix}", college_name="行政班测试学院"
                ),
            ).resource_id
        )
        cls.major_id = int(
            cls.backend.admin.create_major(
                cls.admin_token,
                CreateMajorRequest(
                    college_id=cls.college_id,
                    major_code=f"CM{cls.suffix}",
                    major_name="行政班测试专业",
                ),
            ).resource_id
        )
        cls.class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"CK{cls.suffix}",
                    class_name="行政班一班",
                    grade_year=cls.today.year,
                ),
            ).resource_id
        )
        cls.other_class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"CO{cls.suffix}",
                    class_name="行政班二班",
                    grade_year=cls.today.year,
                ),
            ).resource_id
        )
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.admin_token,
                CreateSemesterRequest(
                    semester_code=f"CA{cls.suffix}",
                    academic_year="2026-2027",
                    term=1,
                    start_date=cls.today - timedelta(days=7),
                    end_date=cls.today + timedelta(days=100),
                    selection_start=cls.today - timedelta(days=5),
                    selection_end=cls.today + timedelta(days=20),
                    is_current=True,
                ),
            ).resource_id
        )
        cls.backend.admin.update_semester_status(
            cls.admin_token,
            UpdateSemesterStatusRequest(semester_id=cls.semester_id, status="active"),
        )
        cls.teacher_a = cls._make_teacher("A")
        cls.teacher_b = cls._make_teacher("B")
        cls.student_one = cls._make_student("s1", cls.class_id)
        cls.student_two = cls._make_student("s2", cls.class_id)
        cls.student_suspended = cls._make_student(
            "s3", cls.class_id, study_status="suspended"
        )
        cls.student_other_class = cls._make_student("s4", cls.other_class_id)
        cls.room_a = int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=f"行政班楼A{cls.suffix}", room_number="101", capacity=30
                ),
            ).resource_id
        )
        cls.room_b = int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=f"行政班楼B{cls.suffix}", room_number="101", capacity=30
                ),
            ).resource_id
        )

    @classmethod
    def _make_teacher(cls, label: str) -> int:
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token,
                CreatePersonRequest(full_name=f"行政班教师{label}"),
            ).resource_id
        )
        return int(
            cls.backend.admin.create_teacher(
                cls.admin_token,
                CreateTeacherRequest(
                    person_id=person_id,
                    employee_no=f"CATE{label}{cls.suffix}",
                    title="讲师",
                ),
            ).resource_id
        )

    @classmethod
    def _make_student(
        cls, label: str, class_id: int, *, study_status: str = "active"
    ) -> dict:
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token,
                CreatePersonRequest(full_name=f"行政班学生{label}"),
            ).resource_id
        )
        student_id = int(
            cls.backend.admin.create_student(
                cls.admin_token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"CAS{label}{cls.suffix}",
                    major_id=cls.major_id,
                    admission_year=cls.today.year,
                    initial_class_id=class_id,
                    study_status=study_status,
                ),
            ).resource_id
        )
        username = f"castu{label}{cls.suffix}"
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="ClassTest123!",
                role_codes=("student",),
            ),
        )
        token = cls.backend.auth.login(
            LoginRequest(username=username, password="ClassTest123!")
        ).session_token
        return {"student_id": student_id, "person_id": person_id, "token": token}

    @classmethod
    def _new_offering(
        cls,
        label: str,
        *,
        capacity: int = 5,
        teacher_id: int | None = None,
    ) -> tuple[int, int]:
        course_id = int(
            cls.backend.admin.create_course(
                cls.admin_token,
                CreateCourseRequest(
                    course_code=f"CCO{label}{cls.suffix}",
                    course_name=f"行政班课程{label}",
                    college_id=cls.college_id,
                    credits=Decimal("3.0"),
                    total_hours=48,
                ),
            ).resource_id
        )
        offering_id = int(
            cls.backend.admin.create_offering(
                cls.admin_token,
                CreateOfferingRequest(
                    semester_id=cls.semester_id,
                    course_id=course_id,
                    section_no=f"S{label}"[:20],
                    capacity=capacity,
                    primary_teacher_id=teacher_id or cls.teacher_a,
                ),
            ).resource_id
        )
        return course_id, offering_id

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _open_offering(self, offering_id: int) -> None:
        self.backend.admin.update_offering_status(
            self.admin_token,
            UpdateOfferingStatusRequest(offering_id=offering_id, status="open"),
        )

    def _selected_ids(self, token: str) -> set[int]:
        page = self.backend.student.selected_courses(
            token,
            StudentCourseQueryRequest(
                page=PageRequest(1, 50), semester_id=self.semester_id
            ),
        )
        return {item.offering_id for item in page.items}

    def _assignments(self, offering_id: int):
        return self.backend.admin.list_class_course_assignments(
            self.admin_token,
            ClassCourseAssignmentQueryRequest(
                offering_id=offering_id, page=PageRequest(1, 20)
            ),
        )

    def test_assign_course_enrolls_all_active_students_of_class(self) -> None:
        _course_id, offering_id = self._new_offering("A")
        result = self.backend.admin.assign_class_courses(
            self.admin_token,
            ClassCourseAssignmentRequest(
                class_id=self.class_id, offering_ids=(offering_id,)
            ),
        )
        self.assertEqual(result.assigned_course_count, 1)
        self.assertEqual(result.existing_assignment_count, 0)
        self.assertEqual(result.newly_enrolled_count, 2)
        self.assertEqual(result.already_enrolled_count, 0)
        self.assertEqual(result.items[0].total_students, 2)
        self.assertEqual(result.items[0].status, "assigned")
        self.assertIsNotNone(result.audit_id)
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_id
            ).enrolled_count,
            2,
        )
        self.assertIn(offering_id, self._selected_ids(self.student_one["token"]))
        self.assertIn(offering_id, self._selected_ids(self.student_two["token"]))
        self.assertNotIn(
            offering_id, self._selected_ids(self.student_suspended["token"])
        )
        self.assertNotIn(
            offering_id, self._selected_ids(self.student_other_class["token"])
        )
        assignments = self._assignments(offering_id)
        self.assertEqual(assignments.total, 1)
        self.assertEqual(assignments.items[0].class_id, self.class_id)
        self.assertEqual(assignments.items[0].assigned_by, self.admin_account_id)

    def test_multiple_offerings_at_once_and_already_enrolled_count(self) -> None:
        _course_a, offering_a = self._new_offering("B1")
        _course_b, offering_b = self._new_offering("B2")
        self._open_offering(offering_a)
        self.backend.student.enroll(
            self.student_one["token"],
            EnrollRequest(
                offering_id=offering_a,
                idempotency_key=f"class-pre-enroll-{self.suffix}",
            ),
        )
        result = self.backend.admin.assign_class_courses(
            self.admin_token,
            ClassCourseAssignmentRequest(
                class_id=self.class_id, offering_ids=(offering_a, offering_b)
            ),
        )
        self.assertEqual(result.assigned_course_count, 2)
        self.assertEqual(result.newly_enrolled_count, 3)
        self.assertEqual(result.already_enrolled_count, 1)
        first, second = result.items
        self.assertEqual((first.newly_enrolled_count, first.already_enrolled_count), (1, 1))
        self.assertEqual((second.newly_enrolled_count, second.already_enrolled_count), (2, 0))
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_a
            ).enrolled_count,
            2,
        )
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_b
            ).enrolled_count,
            2,
        )

    def test_reassign_is_idempotent_and_drop_is_not_undone(self) -> None:
        _course_id, offering_id = self._new_offering("C")
        request = ClassCourseAssignmentRequest(
            class_id=self.class_id, offering_ids=(offering_id,)
        )
        first = self.backend.admin.assign_class_courses(self.admin_token, request)
        self.assertEqual(first.assigned_course_count, 1)
        second = self.backend.admin.assign_class_courses(self.admin_token, request)
        self.assertEqual(second.assigned_course_count, 0)
        self.assertEqual(second.existing_assignment_count, 1)
        self.assertEqual(second.items[0].status, "existing")
        self.assertEqual(second.newly_enrolled_count, 0)
        self.backend.student.drop(
            self.student_one["token"],
            DropRequest(offering_id=offering_id, reason="学生退课"),
        )
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_id
            ).enrolled_count,
            1,
        )
        third = self.backend.admin.assign_class_courses(self.admin_token, request)
        self.assertEqual(third.newly_enrolled_count, 0)
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_id
            ).enrolled_count,
            1,
        )
        self.assertNotIn(offering_id, self._selected_ids(self.student_one["token"]))
        self.assertIn(offering_id, self._selected_ids(self.student_two["token"]))

    def test_insufficient_capacity_rejects_whole_assignment(self) -> None:
        _course_id, offering_id = self._new_offering("D", capacity=1)
        with self.assertRaises(ConflictError) as raised:
            self.backend.admin.assign_class_courses(
                self.admin_token,
                ClassCourseAssignmentRequest(
                    class_id=self.class_id, offering_ids=(offering_id,)
                ),
            )
        self.assertEqual(raised.exception.details.get("remaining_seats"), 1)
        self.assertEqual(self._assignments(offering_id).total, 0)
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_id
            ).enrolled_count,
            0,
        )
        self.assertNotIn(offering_id, self._selected_ids(self.student_one["token"]))
        self.assertNotIn(offering_id, self._selected_ids(self.student_two["token"]))

    def test_assignment_is_admin_only(self) -> None:
        _course_id, offering_id = self._new_offering("E")
        request = ClassCourseAssignmentRequest(
            class_id=self.class_id, offering_ids=(offering_id,)
        )
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.assign_class_courses(
                self.student_one["token"], request
            )
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.list_class_course_assignments(
                self.student_one["token"],
                ClassCourseAssignmentQueryRequest(
                    offering_id=offering_id, page=PageRequest(1, 20)
                ),
            )

    def test_self_enrollment_rejects_timetable_conflict_between_same_time_courses(self) -> None:
        _course_a, offering_a = self._new_offering("F1", teacher_id=self.teacher_a)
        _course_b, offering_b = self._new_offering("F2", teacher_id=self.teacher_b)
        self._open_offering(offering_a)
        self._open_offering(offering_b)
        for offering_id, room_id in ((offering_a, self.room_a), (offering_b, self.room_b)):
            self.backend.admin.create_schedule(
                self.admin_token,
                CreateScheduleRequest(
                    offering_id=offering_id,
                    classroom_id=room_id,
                    weekday=self.today.isoweekday(),
                    start_period=9,
                    end_period=10,
                    start_week=1,
                    end_week=16,
                ),
            )
        self.backend.student.enroll(
            self.student_other_class["token"],
            EnrollRequest(
                offering_id=offering_a,
                idempotency_key=f"conflict-enroll-a-{self.suffix}",
            ),
        )
        with self.assertRaises(ConflictError):
            self.backend.student.enroll(
                self.student_other_class["token"],
                EnrollRequest(
                    offering_id=offering_b,
                    idempotency_key=f"conflict-enroll-b-{self.suffix}",
                ),
            )
        self.assertEqual(
            self.backend.admin.get_offering(
                self.admin_token, offering_b
            ).enrolled_count,
            0,
        )


if __name__ == "__main__":
    unittest.main()
