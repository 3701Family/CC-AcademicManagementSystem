from __future__ import annotations

import os
import secrets
import unittest
from datetime import date, timedelta
from decimal import Decimal

from academic_backend.app import create_backend
from academic_backend.config.settings import AppConfig
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomAvailabilityRequest,
    ClassroomReservationApplyRequest,
    ClassroomReservationCancelRequest,
    ClassroomReservationQueryRequest,
    ClassroomReservationReviewRequest,
)
from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.identity import (
    CreateAccountRequest,
    CreatePersonRequest,
    LoginRequest,
)
from academic_backend.interfaces.dto.organization import CreateCollegeRequest
from academic_backend.interfaces.dto.teaching import (
    CreateClassroomRequest,
    CreateCourseRequest,
    CreateOfferingRequest,
    CreateScheduleRequest,
    CreateSemesterRequest,
    UpdateSemesterStatusRequest,
)
from academic_backend.interfaces.errors import (
    BusinessRuleError,
    ConflictError,
    PermissionDeniedError,
    ValidationError,
)

RUN_INTEGRATION = os.environ.get("ACADEMIC_RUN_INTEGRATION") == "1"


@unittest.skipUnless(RUN_INTEGRATION, "设置 ACADEMIC_RUN_INTEGRATION=1 后运行 WKGDB 集成测试")
class ClassroomReservationIntegrationTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        config = AppConfig.from_env()
        config.validate()
        cls.backend = create_backend(config)
        cls.backend.initialize_database(
            admin_username="it_admin", admin_password="ItAdmin123!"
        )
        cls.admin_token = cls.backend.auth.login(
            LoginRequest(username="it_admin", password="ItAdmin123!")
        ).session_token
        cls.suffix = secrets.token_hex(4)
        cls.today = date.today()
        cls.booking_date = cls.today + timedelta(days=1)
        cls.semester_start = cls.today - timedelta(days=7)
        cls.semester_id = int(
            cls.backend.admin.create_semester(
                cls.admin_token,
                CreateSemesterRequest(
                    semester_code=f"RS{cls.suffix}",
                    academic_year="2026-2027",
                    term=1,
                    start_date=cls.semester_start,
                    end_date=cls.today + timedelta(days=100),
                    is_current=True,
                ),
            ).resource_id
        )
        cls.backend.admin.update_semester_status(
            cls.admin_token,
            UpdateSemesterStatusRequest(semester_id=cls.semester_id, status="active"),
        )
        cls.college_id = int(
            cls.backend.admin.create_college(
                cls.admin_token,
                CreateCollegeRequest(
                    college_code=f"RC{cls.suffix}", college_name="预约测试学院"
                ),
            ).resource_id
        )
        cls.teacher = cls._make_applicant("teacher")
        cls.student = cls._make_applicant("student")
        cls.counselor = cls._make_applicant("counselor")

    @classmethod
    def _make_applicant(cls, role: str) -> dict:
        person_id = int(
            cls.backend.admin.create_person(
                cls.admin_token,
                CreatePersonRequest(full_name=f"预约{role}"),
            ).resource_id
        )
        username = f"res{role}{cls.suffix}"
        cls.backend.admin.create_account(
            cls.admin_token,
            CreateAccountRequest(
                person_id=person_id,
                username=username,
                password="ResTest123!",
                role_codes=(role,),
            ),
        )
        session = cls.backend.auth.login(
            LoginRequest(username=username, password="ResTest123!")
        )
        return {
            "person_id": person_id,
            "account_id": session.account_id,
            "token": session.session_token,
        }

    @classmethod
    def _new_classroom(cls, label: str, capacity: int = 10) -> int:
        return int(
            cls.backend.admin.create_classroom(
                cls.admin_token,
                CreateClassroomRequest(
                    building=f"预约楼{label}{cls.suffix}",
                    room_number="101",
                    capacity=capacity,
                ),
            ).resource_id
        )

    @classmethod
    def _add_teaching_schedule(
        cls,
        *,
        label: str,
        classroom_id: int,
        reservation_date: date,
        start_period: int,
        end_period: int,
    ) -> int:
        week_no = (reservation_date - cls.semester_start).days // 7 + 1
        course_id = int(
            cls.backend.admin.create_course(
                cls.admin_token,
                CreateCourseRequest(
                    course_code=f"RCO{label}{cls.suffix}",
                    course_name=f"预约教学课程{label}",
                    college_id=cls.college_id,
                    credits=Decimal("2.0"),
                    total_hours=32,
                ),
            ).resource_id
        )
        offering_id = int(
            cls.backend.admin.create_offering(
                cls.admin_token,
                CreateOfferingRequest(
                    semester_id=cls.semester_id,
                    course_id=course_id,
                    section_no="01",
                    capacity=30,
                ),
            ).resource_id
        )
        schedule = cls.backend.admin.create_schedule(
            cls.admin_token,
            CreateScheduleRequest(
                offering_id=offering_id,
                classroom_id=classroom_id,
                weekday=reservation_date.isoweekday(),
                start_period=start_period,
                end_period=end_period,
                start_week=week_no,
                end_week=week_no,
            ),
        )
        return int(schedule.resource_id)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.backend.close()

    def _availability(
        self,
        token: str,
        role: str,
        classroom_id: int,
        requested_seats: int | None,
        *,
        start_period: int = 3,
        end_period: int = 4,
    ):
        request = ClassroomAvailabilityRequest(
            semester_id=self.semester_id,
            reservation_date=self.booking_date,
            start_period=start_period,
            end_period=end_period,
            requested_seats=requested_seats,
        )
        if role == "student":
            rows = self.backend.student.available_classrooms(token, request)
        elif role == "teacher":
            rows = self.backend.teacher.available_classrooms(token, request)
        else:
            rows = self.backend.counselor.available_classrooms(token, request)
        return next(row for row in rows if row.classroom_id == classroom_id)

    def _admin_reservation(self, reservation_id: int):
        page = self.backend.admin.list_classroom_reservations(
            self.admin_token,
            ClassroomReservationQueryRequest(
                reservation_id=reservation_id, page=PageRequest(1, 20)
            ),
        )
        self.assertEqual(page.total, 1)
        return page.items[0]

    def test_seat_capacity_whole_room_idempotency_and_availability(self) -> None:
        room = self._new_classroom("A", capacity=6)
        token = self.student["token"]
        request = ClassroomReservationApplyRequest(
            classroom_id=room,
            semester_id=self.semester_id,
            reservation_date=self.booking_date,
            start_period=3,
            end_period=4,
            purpose="自习",
            requested_seats=4,
            idempotency_key=f"res-room-{self.suffix}-a",
        )
        first = self.backend.student.apply_classroom_reservation(token, request)
        second = self.backend.student.apply_classroom_reservation(token, request)
        self.assertEqual(first.status, "pending")
        self.assertEqual(first.resource_id, second.resource_id)
        self.assertEqual(first.data.get("requested_seats"), 4)
        self.assertFalse(first.data.get("whole_room"))
        self.assertTrue(self._availability(token, "student", room, 2).available)
        self.assertFalse(self._availability(token, "student", room, 3).available)
        self.assertEqual(
            self._availability(token, "student", room, 2).remaining_seats, 2
        )

        teacher_result = self.backend.teacher.apply_classroom_reservation(
            self.teacher["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=3,
                end_period=4,
                purpose="教师答疑",
                requested_seats=2,
            ),
        )
        self.assertEqual(teacher_result.status, "pending")
        self.assertFalse(self._availability(token, "student", room, 1).available)

        room2 = self._new_classroom("B", capacity=4)
        with self.assertRaises(ValidationError):
            self.backend.student.apply_classroom_reservation(
                token,
                ClassroomReservationApplyRequest(
                    classroom_id=room2,
                    semester_id=self.semester_id,
                    reservation_date=self.booking_date,
                    start_period=3,
                    end_period=4,
                    purpose="只占一半",
                    requested_seats=3,
                    whole_room=True,
                ),
            )
        whole = self.backend.counselor.apply_classroom_reservation(
            self.counselor["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room2,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=3,
                end_period=4,
                purpose="班级活动，使用整间教室",
                whole_room=True,
            ),
        )
        self.assertEqual(whole.status, "pending")
        self.assertEqual(whole.data.get("requested_seats"), 4)
        self.assertTrue(whole.data.get("whole_room"))
        self.assertFalse(self._availability(token, "student", room2, 1).available)

    def test_teaching_schedule_blocks_new_request(self) -> None:
        room = self._new_classroom("C", capacity=10)
        # 已有教学安排的口令/节次不能再被预约。
        self._add_teaching_schedule(
            label="T1",
            classroom_id=room,
            reservation_date=self.booking_date,
            start_period=1,
            end_period=2,
        )
        with self.assertRaises(ConflictError):
            self.backend.teacher.apply_classroom_reservation(
                self.teacher["token"],
                ClassroomReservationApplyRequest(
                    classroom_id=room,
                    semester_id=self.semester_id,
                    reservation_date=self.booking_date,
                    start_period=1,
                    end_period=2,
                    purpose="与教学冲突的答疑",
                    requested_seats=1,
                ),
            )
        occupied = self._availability(
            self.student["token"],
            "student",
            room,
            1,
            start_period=1,
            end_period=2,
        )
        self.assertTrue(occupied.teaching_occupied)
        self.assertEqual(occupied.remaining_seats, 0)
        self.assertFalse(occupied.available)

    def test_whole_room_needs_empty_slot_and_uses_actual_capacity(self) -> None:
        # 容量由教室数据的 capacity 决定：后端不设 100 等硬性上限。
        room = self._new_classroom("F", capacity=250)
        first = self.backend.student.apply_classroom_reservation(
            self.student["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=15,
                end_period=16,
                purpose="先到先得的自习座位",
                requested_seats=1,
            ),
        )
        with self.assertRaises(ConflictError) as raised:
            self.backend.counselor.apply_classroom_reservation(
                self.counselor["token"],
                ClassroomReservationApplyRequest(
                    classroom_id=room,
                    semester_id=self.semester_id,
                    reservation_date=self.booking_date,
                    start_period=15,
                    end_period=16,
                    purpose="占用已有预约教室的整间活动",
                    whole_room=True,
                ),
            )
        self.assertGreaterEqual(
            int(raised.exception.details.get("occupied_reservations")), 1
        )
        self.backend.student.cancel_classroom_reservation(
            self.student["token"],
            ClassroomReservationCancelRequest(reservation_id=int(first.resource_id)),
        )
        whole = self.backend.counselor.apply_classroom_reservation(
            self.counselor["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=15,
                end_period=16,
                purpose="教室完全空闲后的整间活动",
                whole_room=True,
            ),
        )
        self.assertEqual(whole.status, "pending")
        self.assertEqual(whole.data.get("requested_seats"), 250)
        self.assertTrue(whole.data.get("whole_room"))

    def test_new_teaching_schedule_auto_cancels_reservation_priority(self) -> None:
        room = self._new_classroom("D", capacity=12)
        applied = self.backend.teacher.apply_classroom_reservation(
            self.teacher["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=5,
                end_period=6,
                purpose="教研活动",
                whole_room=True,
            ),
        )
        reservation_id = int(applied.resource_id)
        self.backend.admin.review_classroom_reservation(
            self.admin_token,
            ClassroomReservationReviewRequest(
                reservation_id=reservation_id, decision="approved"
            ),
        )
        schedule = self._add_teaching_schedule(
            label="T2",
            classroom_id=room,
            reservation_date=self.booking_date,
            start_period=5,
            end_period=6,
        )
        self.assertGreater(int(schedule), 0)
        reservation = self._admin_reservation(reservation_id)
        self.assertEqual(reservation.status, "cancelled")
        self.assertIn("教学任务优先", reservation.cancel_reason or "")
        rows = self.backend.admin.list_classroom_reservations(
            self.admin_token,
            ClassroomReservationQueryRequest(
                classroom_id=room,
                status="cancelled",
                page=PageRequest(1, 20),
            ),
        )
        self.assertGreaterEqual(rows.total, 1)
        # 取消后空出的容量不能覆盖已经生效的教学任务。
        self.assertTrue(
            self._availability(
                self.student["token"],
                "student",
                room,
                1,
                start_period=5,
                end_period=6,
            ).teaching_occupied
        )

    def test_review_cancel_role_scope_and_capacity_conflict(self) -> None:
        room = self._new_classroom("E", capacity=5)
        student_reservation = self.backend.student.apply_classroom_reservation(
            self.student["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=7,
                end_period=8,
                purpose="学生自习",
                requested_seats=3,
            ),
        )
        student_id = int(student_reservation.resource_id)
        teacher_reservation = self.backend.teacher.apply_classroom_reservation(
            self.teacher["token"],
            ClassroomReservationApplyRequest(
                classroom_id=room,
                semester_id=self.semester_id,
                reservation_date=self.booking_date,
                start_period=7,
                end_period=8,
                purpose="教师答疑",
                requested_seats=2,
            ),
        )
        teacher_id = int(teacher_reservation.resource_id)
        with self.assertRaises(ConflictError):
            self.backend.student.apply_classroom_reservation(
                self.student["token"],
                ClassroomReservationApplyRequest(
                    classroom_id=room,
                    semester_id=self.semester_id,
                    reservation_date=self.booking_date,
                    start_period=7,
                    end_period=8,
                    purpose="超出容量",
                    requested_seats=1,
                ),
            )
        my_student = self.backend.student.list_my_classroom_reservations(
            self.student["token"],
            ClassroomReservationQueryRequest(
                page=PageRequest(1, 20), classroom_id=room
            ),
        )
        self.assertEqual([item.reservation_id for item in my_student.items], [student_id])
        my_teacher = self.backend.teacher.list_my_classroom_reservations(
            self.teacher["token"],
            ClassroomReservationQueryRequest(
                page=PageRequest(1, 20), classroom_id=room
            ),
        )
        self.assertEqual([item.reservation_id for item in my_teacher.items], [teacher_id])
        self.assertEqual(my_student.items[0].applicant_role, "student")
        self.assertEqual(my_teacher.items[0].applicant_role, "teacher")
        with self.assertRaises(PermissionDeniedError):
            self.backend.admin.list_classroom_reservations(self.student["token"], ClassroomReservationQueryRequest())
        with self.assertRaises(PermissionDeniedError):
            self.backend.student.available_classrooms(
                self.admin_token,
                ClassroomAvailabilityRequest(
                    semester_id=self.semester_id,
                    reservation_date=self.booking_date,
                    start_period=7,
                    end_period=8,
                ),
            )
        with self.assertRaises(PermissionDeniedError):
            self.backend.student.cancel_classroom_reservation(
                self.student["token"],
                ClassroomReservationCancelRequest(reservation_id=teacher_id),
            )

        approved = self.backend.admin.review_classroom_reservation(
            self.admin_token,
            ClassroomReservationReviewRequest(
                reservation_id=student_id, decision="approved", remark="同意"
            ),
        )
        self.assertEqual(approved.status, "approved")
        with self.assertRaises(BusinessRuleError):
            self.backend.admin.review_classroom_reservation(
                self.admin_token,
                ClassroomReservationReviewRequest(
                    reservation_id=student_id, decision="rejected"
                ),
            )
        rejected = self.backend.admin.review_classroom_reservation(
            self.admin_token,
            ClassroomReservationReviewRequest(
                reservation_id=teacher_id, decision="rejected", remark="安排冲突"
            ),
        )
        self.assertEqual(rejected.status, "rejected")
        self.assertEqual(self._admin_reservation(teacher_id).status, "rejected")
        cancelled = self.backend.student.cancel_classroom_reservation(
            self.student["token"],
            ClassroomReservationCancelRequest(reservation_id=student_id, reason="行程变化"),
        )
        self.assertEqual(cancelled.status, "cancelled")
        self.assertTrue(
            self._availability(self.student["token"], "student", room, 5).available
        )


if __name__ == "__main__":
    unittest.main()
