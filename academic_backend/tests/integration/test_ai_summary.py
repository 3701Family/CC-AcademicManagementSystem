from __future__ import annotations

import os
import secrets
import unittest
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.infrastructure.ai.openai_compatible import AiChatResult
from academic_backend.interfaces.dto.academic import (
    EnterGradesRequest,
    EnrollRequest,
    GradeEntryItem,
    OfferingGradeActionRequest,
    SubmitGradesRequest,
)
from academic_backend.interfaces.dto.ai import (
    CounselorAiSummaryRequest,
    StudentAiSummaryRequest,
    TeacherAiSummaryRequest,
)
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import (
    AssignCounselorRequest,
    CreateClassRequest,
    CreateCollegeRequest,
    CreateCounselorRequest,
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
from academic_backend.interfaces.errors import PermissionDeniedError, ValidationError

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


class _FakeChatClient:
    def __init__(self) -> None:
        self.calls: list[list[dict[str, str]]] = []

    def complete(self, messages) -> AiChatResult:
        self.calls.append([dict(message) for message in messages])
        return AiChatResult(content="这是测试模型生成的总结。", model="fake-model")


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class AiSummaryIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        base = AppConfig.from_env()
        base.validate()
        config = replace(
            base,
            ai_enabled=True,
            ai_base_url="https://ai.invalid/v1",
            ai_model="fake-model",
        )
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin_token = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        ).session_token
        cls.fake_chat = _FakeChatClient()
        cls.backend._ai_summary_service._chat = cls.fake_chat
        cls.suffix = secrets.token_hex(4)
        today = date.today()

        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.admin_token,
                CreateCollegeRequest(
                    college_code=f"AI{cls.suffix}", college_name="AI 分析学院"
                ),
            ).resource_id
        )
        cls.major_id = int(
            cls.backend.admin.create_major(
                cls.admin_token,
                CreateMajorRequest(
                    college_id=cls.college_id,
                    major_code=f"AMI{cls.suffix}",
                    major_name="数据分析",
                ),
            ).resource_id
        )
        cls.class_id = int(
            cls.backend.admin.create_class(
                cls.admin_token,
                CreateClassRequest(
                    major_id=cls.major_id,
                    class_code=f"AIK{cls.suffix}",
                    class_name="数据分析一班",
                    grade_year=today.year,
                ),
            ).resource_id
        )
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.admin_token,
                CreateSemesterRequest(
                    semester_code=f"AI{cls.suffix}",
                    academic_year="2026-2027",
                    term=1,
                    start_date=today - timedelta(days=14),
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

        cls.course_id = int(
            cls.backend.admin.create_course(
                cls.admin_token,
                CreateCourseRequest(
                    course_code=f"AIC{cls.suffix}",
                    course_name="AI 分析测试课程",
                    college_id=cls.college_id,
                    credits=Decimal("3.0"),
                    total_hours=48,
                ),
            ).resource_id
        )
        cls.offering_id = int(
            cls.backend.admin.create_offering(
                cls.admin_token,
                CreateOfferingRequest(
                    semester_id=cls.semester_id,
                    course_id=cls.course_id,
                    section_no="AI01",
                    capacity=10,
                    primary_teacher_id=cls.teacher_id,
                ),
            ).resource_id
        )
        cls.backend.admin.update_offering_status(
            cls.admin_token,
            UpdateOfferingStatusRequest(offering_id=cls.offering_id, status="open"),
        )
        cls.classroom_id = int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=f"AI楼{cls.suffix}", room_number="101", capacity=30
                ),
            ).resource_id
        )
        cls.backend.admin.create_schedule(
            cls.admin_token,
            CreateScheduleRequest(
                offering_id=cls.offering_id,
                classroom_id=cls.classroom_id,
                weekday=today.isoweekday(),
                start_period=1,
                end_period=2,
                start_week=1,
                end_week=16,
            ),
        )

        cls.enrollment_one = int(
            cls.backend.student.enroll(
                cls.student_one["token"],
                EnrollRequest(
                    offering_id=cls.offering_id,
                    idempotency_key=f"ai-enroll-{cls.suffix}-1",
                ),
            ).resource_id
        )
        cls.enrollment_two = int(
            cls.backend.student.enroll(
                cls.student_two["token"],
                EnrollRequest(
                    offering_id=cls.offering_id,
                    idempotency_key=f"ai-enroll-{cls.suffix}-2",
                ),
            ).resource_id
        )
        cls.backend.teacher.enter_grades(
            cls.teacher_token,
            EnterGradesRequest(
                offering_id=cls.offering_id,
                entries=(
                    GradeEntryItem(
                        enrollment_id=cls.enrollment_one,
                        usual_score=Decimal("55"),
                        exam_score=Decimal("55"),
                    ),
                    GradeEntryItem(
                        enrollment_id=cls.enrollment_two,
                        usual_score=Decimal("90"),
                        exam_score=Decimal("92"),
                    ),
                ),
            ),
        )
        cls.backend.teacher.submit_grades(
            cls.teacher_token, SubmitGradesRequest(offering_id=cls.offering_id)
        )
        cls.backend.admin.lock_grades(
            cls.admin_token, OfferingGradeActionRequest(offering_id=cls.offering_id)
        )
        cls.backend.admin.publish_grades(
            cls.admin_token, OfferingGradeActionRequest(offering_id=cls.offering_id)
        )

    @classmethod
    def _make_person_account(cls, name: str, prefix: str, role: str) -> str:
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token, CreatePersonRequest(full_name=name)
            ).resource_id
        )
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=f"{prefix}{cls.suffix}",
                password="AiTest123!",
                role_codes=(role,),
            ),
        )
        return cls.backend.auth.login(
            LoginRequest(username=f"{prefix}{cls.suffix}", password="AiTest123!")
        ).session_token

    @classmethod
    def _make_teacher(cls):
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token, CreatePersonRequest(full_name="AI 测试教师")
            ).resource_id
        )
        teacher_id = int(
            cls.backend.admin.create_teacher(
                cls.admin_token,
                CreateTeacherRequest(
                    person_id=person_id,
                    employee_no=f"AIT{cls.suffix}",
                    title="讲师",
                ),
            ).resource_id
        )
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=f"aiteach{cls.suffix}",
                password="AiTest123!",
                role_codes=("teacher",),
            ),
        )
        token = cls.backend.auth.login(
            LoginRequest(username=f"aiteach{cls.suffix}", password="AiTest123!")
        ).session_token
        return teacher_id, token

    @classmethod
    def _make_student(cls, label: str) -> dict:
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token,
                CreatePersonRequest(
                    full_name=f"AI 测试学生{label}",
                    phone="13800000000",
                    id_number=f"AIID{cls.suffix}{label}",
                ),
            ).resource_id
        )
        student_id = int(
            cls.backend.admin.create_student(
                cls.admin_token,
                CreateStudentRequest(
                    person_id=person_id,
                    student_no=f"AIS{cls.suffix}{label}",
                    major_id=cls.major_id,
                    admission_year=date.today().year,
                    initial_class_id=cls.class_id,
                ),
            ).resource_id
        )
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=f"aistu{label}{cls.suffix}",
                password="AiTest123!",
                role_codes=("student",),
            ),
        )
        token = cls.backend.auth.login(
            LoginRequest(username=f"aistu{label}{cls.suffix}", password="AiTest123!")
        ).session_token
        return {"person_id": person_id, "student_id": student_id, "token": token}

    @classmethod
    def _make_counselor(cls):
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token, CreatePersonRequest(full_name="AI 测试辅导员")
            ).resource_id
        )
        counselor_id = int(
            cls.backend.admin.create_counselor(
                cls.admin_token,
                CreateCounselorRequest(
                    person_id=person_id, employee_no=f"AIC{cls.suffix}"
                ),
            ).resource_id
        )
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=f"aicoun{cls.suffix}",
                password="AiTest123!",
                role_codes=("counselor",),
            ),
        )
        token = cls.backend.auth.login(
            LoginRequest(username=f"aicoun{cls.suffix}", password="AiTest123!")
        ).session_token
        return counselor_id, token

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def test_student_summary_returns_model_text_and_audit(self) -> None:
        result = self.backend.student.ai_summary(
            self.student_one["token"],
            StudentAiSummaryRequest(semester_id=self.semester_id, focus="给出学习建议"),
        )
        self.assertEqual(result.audience, "student")
        self.assertEqual(result.report_type, "student_learning")
        self.assertEqual(result.target_id, self.student_one["student_id"])
        self.assertEqual(result.summary, "这是测试模型生成的总结。")
        self.assertEqual(result.model, "fake-model")
        self.assertIsNotNone(result.audit_id)
        messages = self.fake_chat.calls[-1]
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("AI 分析测试课程", messages[1]["content"])
        self.assertIn("给出学习建议", messages[1]["content"])
        self.assertNotIn("13800000000", messages[1]["content"])
        self.assertNotIn(f"AIID{self.suffix}s1", messages[1]["content"])

    def test_teacher_summary_uses_own_offering_grade_report(self) -> None:
        result = self.backend.teacher.ai_summary(
            self.teacher_token,
            TeacherAiSummaryRequest(offering_id=self.offering_id),
        )
        self.assertEqual(result.audience, "teacher")
        self.assertEqual(result.report_type, "teacher_offering_grade")
        self.assertEqual(result.target_id, self.offering_id)
        messages = self.fake_chat.calls[-1]
        self.assertIn("AI 分析测试课程", messages[1]["content"])
        self.assertIn("grade_statistics", messages[1]["content"])
        self.assertNotIn("13800000000", messages[1]["content"])
        with self.assertRaises(PermissionDeniedError):
            self.backend.teacher.ai_summary(
                self.student_one["token"],
                TeacherAiSummaryRequest(offering_id=self.offering_id),
            )

    def test_counselor_summary_uses_class_report(self) -> None:
        result = self.backend.counselor.ai_summary(
            self.counselor_token,
            CounselorAiSummaryRequest(class_id=self.class_id),
        )
        self.assertEqual(result.audience, "counselor")
        self.assertEqual(result.target_id, self.class_id)
        messages = self.fake_chat.calls[-1]
        self.assertIn("class_report", messages[1]["content"])
        self.assertIn("数据分析一班", messages[1]["content"])
        with self.assertRaises(PermissionDeniedError):
            self.backend.counselor.ai_summary(
                self.teacher_token,
                CounselorAiSummaryRequest(class_id=self.class_id),
            )

    def test_admin_token_cannot_call_role_ai_facade(self) -> None:
        with self.assertRaises(PermissionDeniedError):
            self.backend.student.ai_summary(
                self.admin_token, StudentAiSummaryRequest()
            )

    def test_focus_length_is_bounded(self) -> None:
        with self.assertRaises(ValidationError):
            self.backend.student.ai_summary(
                self.student_one["token"],
                StudentAiSummaryRequest(focus="x" * 501),
            )


if __name__ == "__main__":
    unittest.main()
