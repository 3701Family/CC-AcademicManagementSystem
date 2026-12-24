from __future__ import annotations

import os
import secrets
import unittest

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import (
    AssignCounselorRequest,
    ChangeStudentClassRequest,
    ClassQueryRequest,
    CreateClassRequest,
    CreateCollegeRequest,
    CreateCounselorRequest,
    CreateMajorRequest,
    CreateStudentRequest,
    CreateTeacherRequest,
    StudentQueryRequest,
    TeacherQueryRequest,
    UpdateStudentStatusRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    NotFoundError,
    ValidationError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class OrganizationIntegrationTestCase(unittest.TestCase):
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
                    college_code=f"IT{cls.suffix}", college_name="信息学院"
                ),
            ).resource_id
        )
        cls.major_id = int(
            cls.backend.admin.create_major(
                cls.token,
                CreateMajorRequest(
                    college_id=cls.college_id,
                    major_code=f"CS{cls.suffix}",
                    major_name="计算机科学与技术",
                    degree="工学学士",
                    duration_years=4,
                ),
            ).resource_id
        )
        cls.class_a = int(
            cls.backend.admin.create_class(
                cls.token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"A{cls.suffix}",
                    class_name="计科一班",
                    grade_year=2024,
                ),
            ).resource_id
        )
        cls.class_b = int(
            cls.backend.admin.create_class(
                cls.token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"B{cls.suffix}",
                    class_name="计科二班",
                    grade_year=2024,
                ),
            ).resource_id
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _person(self, name: str) -> int:
        return int(
            self.backend.admin.create_person(
                self.token, CreatePersonRequest(full_name=name)
            ).resource_id
        )

    def test_college_major_class_and_student_flow(self) -> None:
        person_id = self._person("组织测试学生")
        student = self.backend.admin.create_student(
            self.token,
            CreateStudentRequest(
                person_id=person_id,
                student_no=f"S{self.suffix}01",
                major_id=self.major_id,
                admission_year=2024,
                initial_class_id=self.class_a,
            ),
        )
        student_id = int(student.resource_id)
        detail = self.backend.admin.get_student(self.token, student_id)
        self.assertEqual(detail.class_code, f"A{self.suffix}")
        profile = self.backend.admin.get_student_profile(self.token, student_id)
        self.assertEqual(profile.full_name, "组织测试学生")
        changed = self.backend.admin.change_student_class(
            self.token,
            ChangeStudentClassRequest(
                student_id=student_id, class_id=self.class_b, reason="调整班级"
            ),
        )
        self.assertEqual(changed.status, "updated")
        memberships = self.backend.admin.list_student_memberships(self.token, student_id)
        self.assertEqual(len(memberships), 2)
        self.assertEqual(sum(1 for item in memberships if item.is_current), 1)
        self.assertEqual(memberships[0].class_id, self.class_b)
        listing = self.backend.admin.list_students(
            self.token,
            StudentQueryRequest(page=PageRequest(1, 20), class_id=self.class_b, keyword="组织测试"),
        )
        self.assertGreaterEqual(listing.total, 1)
        classes = self.backend.admin.list_classes(
            self.token, ClassQueryRequest(page=PageRequest(1, 20), major_id=self.major_id)
        )
        self.assertEqual({item.class_id for item in classes.items}, {self.class_a, self.class_b})

    def test_study_status_transition(self) -> None:
        person_id = self._person("学籍状态学生")
        student_id = int(
            self.backend.admin.create_student(
                self.token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"S{self.suffix}02",
                    major_id=self.major_id,
                    admission_year=2024,
                ),
            ).resource_id
        )
        self.backend.admin.update_student_status(
            self.token,
            UpdateStudentStatusRequest(student_id=student_id, study_status="leave", reason="休学"),
        )
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.update_student_status(
                self.token,
                UpdateStudentStatusRequest(
                    student_id=student_id, study_status="unknown", reason="非法"
                ),
            )
        self.backend.admin.update_student_status(
            self.token,
            UpdateStudentStatusRequest(
                student_id=student_id, study_status="active", reason="复学"
            ),
        )

    def test_teacher_counselor_and_assignment(self) -> None:
        teacher_person = self._person("测试教师")
        teacher_id = int(
            self.backend.admin.create_teacher(
                self.token,
                CreateTeacherRequest(
                    person_id=teacher_person,
                    employee_no=f"T{self.suffix}",
                    title="讲师",
                    college_id=self.college_id,
                ),
            ).resource_id
        )
        self.assertGreater(teacher_id, 0)
        teachers = self.backend.admin.list_teachers(
            self.token, TeacherQueryRequest(keyword=f"T{self.suffix}")
        )
        self.assertEqual(teachers.total, 1)
        teacher = teachers.items[0]
        self.assertEqual(teacher.college_id, self.college_id)
        self.assertEqual(teacher.college_name, "信息学院")
        self.assertEqual(teacher.department, "信息学院")
        by_college = self.backend.admin.list_teachers(
            self.token,
            TeacherQueryRequest(
                page=PageRequest(1, 50), college_id=self.college_id
            ),
        )
        self.assertIn(teacher_id, {item.teacher_id for item in by_college.items})
        counselor_person = self._person("测试辅导员")
        counselor_id = int(
            self.backend.admin.create_counselor(
                self.token,
                CreateCounselorRequest(
                    person_id=counselor_person, employee_no=f"C{self.suffix}", title="助教"
                ),
            ).resource_id
        )
        self.backend.admin.assign_counselor(
            self.token,
            AssignCounselorRequest(
                counselor_id=counselor_id, class_id=self.class_a, reason="分配负责班级"
            ),
        )
        classes = self.backend.admin.list_classes(
            self.token,
            ClassQueryRequest(page=PageRequest(1, 20), keyword=f"A{self.suffix}"),
        )
        target = next(item for item in classes.items if item.class_id == self.class_a)
        self.assertEqual(target.counselor_name, "测试辅导员")
        assignments = self.backend.admin.list_counselor_assignments(self.token, self.class_a)
        self.assertEqual(len(assignments), 1)
        self.assertTrue(assignments[0].is_current)

    def test_teacher_college_fk_validation_and_legacy_text_resolution(self) -> None:
        with self.assertRaises(NotFoundError):
            self.backend.admin.create_teacher(
                self.token,
                CreateTeacherRequest(
                    person_id=self._person("无效学院教师"),
                    employee_no=f"TFK{self.suffix}",
                    college_id=999999999,
                ),
            )

        legacy_person = self._person("旧文本院系教师")
        legacy_id = int(
            self.backend.admin.create_teacher(
                self.token,
                CreateTeacherRequest(
                    person_id=legacy_person,
                    employee_no=f"TLEG{self.suffix}",
                    department="信息学院",
                ),
            ).resource_id
        )
        legacy = self.backend.admin.list_teachers(
            self.token, TeacherQueryRequest(keyword=f"TLEG{self.suffix}")
        ).items[0]
        self.assertEqual(legacy.college_id, self.college_id)
        self.assertEqual(legacy.department, "信息学院")

        with self.assertRaises(ValidationError):
            self.backend.admin.create_teacher(
                self.token,
                CreateTeacherRequest(
                    person_id=self._person("不存在院系教师"),
                    employee_no=f"TBAD{self.suffix}",
                    department="不存在的学院",
                ),
            )
        by_college_name = self.backend.admin.list_teachers(
            self.token,
            TeacherQueryRequest(keyword="信息学院", page=PageRequest(1, 50)),
        )
        self.assertIn(legacy_id, {item.teacher_id for item in by_college_name.items})

    def test_student_account_role(self) -> None:
        person_id = self._person("学生账号")
        student_id = int(
            self.backend.admin.create_student(
                self.token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"S{self.suffix}03",
                    major_id=self.major_id,
                    admission_year=2024,
                    initial_class_id=self.class_a,
                ),
            ).resource_id
        )
        username = f"os{self.suffix}"
        self.backend.admin.create_account(
            self.token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="Student123!",
                role_codes=("student",),
            ),
        )
        session = self.backend.auth.login(
            LoginRequest(username=username, password="Student123!")
        )
        profile = self.backend.admin.get_student_profile(self.token, student_id)
        self.assertEqual(profile.student_id, student_id)
        self.assertIn("student.self", self.backend.auth.get_permissions(session.session_token).permissions)


if __name__ == "__main__":
    unittest.main()
