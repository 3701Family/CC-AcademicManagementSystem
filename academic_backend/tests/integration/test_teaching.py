from __future__ import annotations

import os
import secrets
import unittest
from datetime import date
from decimal import Decimal

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import (
    CreateCollegeRequest,
    CreateTeacherRequest,
)
from academic_backend.interfaces.dto.teaching import (
    AddPrerequisiteRequest,
    AssignOfferingTeacherRequest,
    ClassroomQueryRequest,
    CourseQueryRequest,
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    OfferingQueryRequest,
    SemesterQueryRequest,
    SetCurrentSemesterRequest,
    UpdateOfferingStatusRequest,
    UpdateSemesterStatusRequest,
)
from academic_backend.interfaces.errors import BusinessRuleError

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class TeachingIntegrationTestCase(unittest.TestCase):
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
        cls.token = cls.admin.session_token
        cls.suffix = secrets.token_hex(3)
        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.token,
                CreateCollegeRequest(
                    college_code=f"TC{cls.suffix}", college_name="教学测试学院"
                ),
            ).resource_id
        )
        cls.teacher_ids = []
        for index in range(2):
            person_id = int(
                cls.backend.admin.create_person(
                    cls.token, CreatePersonRequest(full_name=f"教学教师{index}")
                ).resource_id
            )
            cls.teacher_ids.append(
                int(
                    cls.backend.admin.create_teacher(
                        cls.token,
                        CreateTeacherRequest(
                            person_id=person_id,
                            employee_no=f"TT{cls.suffix}{index}",
                            title="讲师",
                        ),
                    ).resource_id
                )
            )
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.token,
                CreateSemesterRequest(
                    semester_code=f"S{cls.suffix}",
                    academic_year="2026-2027",
                    term=1,
                    start_date=date(2026, 9, 1),
                    end_date=date(2027, 1, 15),
                    selection_start=date(2026, 8, 20),
                    selection_end=date(2026, 9, 10),
                    grade_entry_start=date(2027, 1, 10),
                    grade_entry_end=date(2027, 1, 31),
                    is_current=True,
                ),
            ).resource_id
        )
        cls.classroom_ids = []
        for index in range(2):
            cls.classroom_ids.append(
                int(
                    cls.backend.admin.create_classroom(
                        cls.token,
                        CreateClassroomRequest(
                            building=f"教{cls.suffix}",
                            room_number=f"10{index}",
                            capacity=60,
                            room_type="normal",
                        ),
                    ).resource_id
                )
            )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _course(self, suffix: str, code: str) -> int:
        return int(
            self.backend.admin.create_course(
                self.token,
                CreateCourseRequest(
                    course_code=f"{code}{self.suffix}",
                    course_name=f"课程{suffix}",
                    college_id=self.college_id,
                    credits=Decimal("3.0"),
                    total_hours=48,
                    course_type="专业必修",
                ),
            ).resource_id
        )

    def _offering(
        self,
        course_id: int,
        section: str,
        teacher_id: int | None = None,
        capacity: int = 40,
    ) -> int:
        return int(
            self.backend.admin.create_offering(
                self.token,
                CreateOfferingRequest(
                    semester_id=self.semester_id,
                    course_id=course_id,
                    section_no=section,
                    capacity=capacity,
                    primary_teacher_id=teacher_id,
                ),
            ).resource_id
        )

    def test_course_prerequisite_and_semester_management(self) -> None:
        course_id = self._course("A", "CA")
        prerequisite_id = self._course("B", "CB")
        self.backend.admin.add_prerequisite(
            self.token,
            AddPrerequisiteRequest(
                course_id=course_id,
                prerequisite_course_id=prerequisite_id,
                min_score=Decimal("60"),
            ),
        )
        prerequisites = self.backend.admin.list_prerequisites(self.token, course_id)
        self.assertEqual(len(prerequisites), 1)
        courses = self.backend.admin.list_courses(
            self.token,
            CourseQueryRequest(page=PageRequest(1, 50), keyword=f"课程A", college_id=self.college_id),
        )
        self.assertGreaterEqual(courses.total, 1)
        semesters = self.backend.admin.list_semesters(
            self.token, SemesterQueryRequest(page=PageRequest(1, 50), is_current=True)
        )
        self.assertEqual(semesters.items[0].semester_id, self.semester_id)
        classrooms = self.backend.admin.list_classrooms(
            self.token, ClassroomQueryRequest(page=PageRequest(1, 50), keyword=f"教{self.suffix}")
        )
        self.assertEqual(classrooms.total, 2)

    def test_offering_teacher_and_status(self) -> None:
        course_id = self._course("C", "CC")
        offering_id = self._offering(course_id, "01", self.teacher_ids[0])
        offering = self.backend.admin.get_offering(self.token, offering_id)
        self.assertEqual(offering.primary_teacher_id, self.teacher_ids[0])
        self.assertEqual(offering.course_code, f"CC{self.suffix}")
        teachers = self.backend.admin.list_offering_teachers(self.token, offering_id)
        self.assertTrue(any(item.teacher_id == self.teacher_ids[0] and item.is_primary for item in teachers))
        self.backend.admin.assign_offering_teacher(
            self.token,
            AssignOfferingTeacherRequest(
                offering_id=offering_id,
                teacher_id=self.teacher_ids[1],
                teaching_role="assistant",
                workload_hours=Decimal("16"),
            ),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.update_offering_status(
                self.token,
                UpdateOfferingStatusRequest(offering_id=offering_id, status="finished"),
            )
        self.backend.admin.update_offering_status(
            self.token,
            UpdateOfferingStatusRequest(offering_id=offering_id, status="open"),
        )
        detail = self.backend.admin.get_offering_detail(self.token, offering_id)
        self.assertEqual(detail.offering.status, "open")
        self.assertEqual(len(detail.teachers), 2)

    def test_schedule_conflicts_are_rejected(self) -> None:
        course_a = self._course("D", "CD")
        course_b = self._course("E", "CE")
        offering_a = self._offering(course_a, "01", self.teacher_ids[0])
        offering_b = self._offering(course_b, "01", self.teacher_ids[1])
        self.backend.admin.update_offering_status(
            self.token, UpdateOfferingStatusRequest(offering_id=offering_a, status="open")
        )
        self.backend.admin.update_offering_status(
            self.token, UpdateOfferingStatusRequest(offering_id=offering_b, status="open")
        )
        self.backend.admin.create_schedule(
            self.token,
            CreateScheduleRequest(
                offering_id=offering_a,
                classroom_id=self.classroom_ids[0],
                weekday=1,
                start_period=1,
                end_period=2,
                start_week=1,
                end_week=16,
            ),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.create_schedule(
                self.token,
                CreateScheduleRequest(
                    offering_id=offering_b,
                    classroom_id=self.classroom_ids[0],
                    weekday=1,
                    start_period=2,
                    end_period=3,
                    start_week=8,
                    end_week=16,
                ),
            )
        # 换教室但仍然与 offering_a 的教师冲突
        self.backend.admin.assign_offering_teacher(
            self.token,
            AssignOfferingTeacherRequest(
                offering_id=offering_b,
                teacher_id=self.teacher_ids[0],
                teaching_role="lecturer",
            ),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.create_schedule(
                self.token,
                CreateScheduleRequest(
                    offering_id=offering_b,
                    classroom_id=self.classroom_ids[1],
                    weekday=1,
                    start_period=2,
                    end_period=3,
                    start_week=8,
                    end_week=16,
                ),
            )
        self.backend.admin.create_schedule(
            self.token,
            CreateScheduleRequest(
                offering_id=offering_b,
                classroom_id=self.classroom_ids[1],
                weekday=2,
                start_period=1,
                end_period=2,
                start_week=1,
                end_week=16,
            ),
        )
        schedules = self.backend.admin.list_schedules(self.token, offering_a)
        self.assertEqual(len(schedules), 1)
        offerings = self.backend.admin.list_offerings(
            self.token, OfferingQueryRequest(page=PageRequest(1, 50), teacher_id=self.teacher_ids[0])
        )
        self.assertGreaterEqual(offerings.total, 1)

    def test_semester_status_and_current(self) -> None:
        self.backend.admin.update_semester_status(
            self.token,
            UpdateSemesterStatusRequest(semester_id=self.semester_id, status="active"),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.update_semester_status(
                self.token,
                UpdateSemesterStatusRequest(semester_id=self.semester_id, status="planned"),
            )
        self.backend.admin.set_current_semester(
            self.token, SetCurrentSemesterRequest(semester_id=self.semester_id)
        )
        current = self.backend.admin.get_current_semester(self.token)
        self.assertIsNotNone(current)
        self.assertEqual(current.semester_id, self.semester_id)


if __name__ == "__main__":
    unittest.main()
