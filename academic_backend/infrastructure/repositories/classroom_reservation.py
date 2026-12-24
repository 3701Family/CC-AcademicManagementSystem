"""教室预约 Repository：写入、审核、容量/教学占用查询。"""

from __future__ import annotations

from typing import Any

from academic_backend.domain.teaching.entities import ClassroomReservation
from academic_backend.infrastructure.repositories.base import BaseRepository
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_date,
    to_datetime,
    to_int,
)


def _reservation(row: dict[str, Any]) -> ClassroomReservation:
    return ClassroomReservation(
        reservation_id=int(row["reservation_id"]),
        classroom_id=int(row["classroom_id"]),
        semester_id=int(row["semester_id"]),
        reservation_date=to_date(row["reservation_date"]),
        week_no=int(row["week_no"]),
        weekday=int(row["weekday"]),
        start_period=int(row["start_period"]),
        end_period=int(row["end_period"]),
        requested_seats=int(row["requested_seats"]),
        whole_room=to_bool(row.get("whole_room")),
        purpose=str(row["purpose"]),
        status=str(row["status"]),
        requested_by=int(row["requested_by"]),
        requested_role=str(row["requested_role"]),
        reviewed_by=to_int(row.get("reviewed_by")),
        reviewed_at=to_datetime(row.get("reviewed_at")),
        review_remark=row.get("review_remark"),
        cancel_reason=row.get("cancel_reason"),
        created_at=to_datetime(row.get("created_at")),
        updated_at=to_datetime(row.get("updated_at")),
    )


class ClassroomReservationRepository(BaseRepository):
    """预约持久化与冲突查询。

    ``pending`` 和 ``approved`` 都视作占用座位，防止多个待审核申请累计
    超出租用教室的容量；被拒绝、取消的记录不占用。
    """

    ACTIVE_STATUSES = ("pending", "approved")

    def insert(
        self,
        *,
        classroom_id: int,
        semester_id: int,
        reservation_date,
        week_no: int,
        weekday: int,
        start_period: int,
        end_period: int,
        requested_seats: int,
        whole_room: bool,
        purpose: str,
        requested_by: int,
        requested_role: str,
    ) -> int:
        return int(
            self._uow.scalar(
                "INSERT INTO classroom_reservation "
                "(classroom_id, semester_id, reservation_date, week_no, weekday, "
                " start_period, end_period, requested_seats, whole_room, purpose, "
                " requested_by, requested_role) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12) "
                "RETURNING reservation_id",
                (
                    classroom_id,
                    semester_id,
                    reservation_date,
                    week_no,
                    weekday,
                    start_period,
                    end_period,
                    requested_seats,
                    whole_room,
                    purpose,
                    requested_by,
                    requested_role,
                ),
            )
        )

    def get(self, reservation_id: int) -> ClassroomReservation | None:
        row = self._query_one(
            "SELECT * FROM classroom_reservation WHERE reservation_id = $1",
            (reservation_id,),
        )
        return _reservation(row) if row else None

    def list_teaching_conflicts(
        self,
        *,
        classroom_id: int,
        semester_id: int,
        weekday: int,
        week_no: int,
        start_period: int,
        end_period: int,
    ) -> list[dict[str, Any]]:
        """查询同一教室同一周次的重叠教学任务（取消除外的教学班均占用教室）。"""

        return self._query(
            "SELECT sc.schedule_id, sc.offering_id, sc.weekday, sc.start_period, "
            "       sc.end_period, sc.start_week, sc.end_week, sc.classroom_id, "
            "       o.course_name_snapshot, o.section_no, o.status AS offering_status "
            "FROM schedule sc "
            "JOIN course_offering o ON o.offering_id = sc.offering_id "
            "WHERE sc.classroom_id = $1 AND o.semester_id = $2 AND sc.weekday = $3 "
            "  AND sc.start_week <= $4 AND sc.end_week >= $4 "
            "  AND sc.start_period <= $6 AND sc.end_period >= $5 "
            "  AND o.status <> 'cancelled' "
            "ORDER BY sc.schedule_id",
            (classroom_id, semester_id, weekday, week_no, start_period, end_period),
        )

    def list_active_reservations_for_slot(
        self,
        *,
        classroom_id: int,
        reservation_date,
        start_period: int,
        end_period: int,
    ) -> list[ClassroomReservation]:
        rows = self._query(
            "SELECT * FROM classroom_reservation "
            "WHERE classroom_id = $1 AND reservation_date = $2 "
            "  AND status IN ('pending', 'approved') "
            "  AND start_period <= $4 AND end_period >= $3 "
            "ORDER BY reservation_id",
            (classroom_id, reservation_date, start_period, end_period),
        )
        return [_reservation(row) for row in rows]

    def list_active_reservations_for_schedule(
        self,
        *,
        classroom_id: int,
        semester_id: int,
        weekday: int,
        start_week: int,
        end_week: int,
        start_period: int,
        end_period: int,
    ) -> list[ClassroomReservation]:
        rows = self._query(
            "SELECT * FROM classroom_reservation "
            "WHERE classroom_id = $1 AND semester_id = $2 AND weekday = $3 "
            "  AND status IN ('pending', 'approved') "
            "  AND week_no BETWEEN $4 AND $5 "
            "  AND start_period <= $7 AND end_period >= $6 "
            "ORDER BY reservation_id",
            (
                classroom_id,
                semester_id,
                weekday,
                start_week,
                end_week,
                start_period,
                end_period,
            ),
        )
        return [_reservation(row) for row in rows]

    def set_review(
        self,
        reservation_id: int,
        *,
        status: str,
        reviewed_by: int,
        remark: str | None,
    ) -> None:
        self._execute(
            "UPDATE classroom_reservation SET status = $1, reviewed_by = $2, "
            "reviewed_at = CURRENT_TIMESTAMP, review_remark = $3, "
            "updated_at = CURRENT_TIMESTAMP WHERE reservation_id = $4",
            (status, reviewed_by, remark, reservation_id),
        )

    def cancel(self, reservation_id: int, *, reason: str | None) -> None:
        self._execute(
            "UPDATE classroom_reservation SET status = 'cancelled', "
            "cancel_reason = $1, updated_at = CURRENT_TIMESTAMP "
            "WHERE reservation_id = $2",
            (reason, reservation_id),
        )
