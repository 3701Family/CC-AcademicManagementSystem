"""教室预约只读列表查询。"""

from __future__ import annotations

from typing import Any

from academic_backend.infrastructure.query_services.base import BaseQueryService
from academic_backend.infrastructure.repositories.mapping import (
    to_bool,
    to_date,
    to_datetime,
    to_int,
)
from academic_backend.interfaces.dto.classroom_reservation import (
    ClassroomReservationDTO,
    ClassroomReservationQueryRequest,
)
from academic_backend.interfaces.dto.common import PageResult


def _reservation_dto(row: dict[str, Any]) -> ClassroomReservationDTO:
    return ClassroomReservationDTO(
        reservation_id=int(row["reservation_id"]),
        classroom_id=int(row["classroom_id"]),
        building=str(row["building"]),
        room_number=str(row["room_number"]),
        classroom_capacity=int(row["classroom_capacity"]),
        semester_id=int(row["semester_id"]),
        semester_code=row.get("semester_code"),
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
        applicant_username=row.get("applicant_username"),
        applicant_role=str(row["requested_role"]),
        reviewed_by=to_int(row.get("reviewed_by")),
        reviewed_at=to_datetime(row.get("reviewed_at")),
        review_remark=row.get("review_remark"),
        cancel_reason=row.get("cancel_reason"),
        created_at=to_datetime(row.get("created_at")),
        updated_at=to_datetime(row.get("updated_at")),
    )


class ClassroomReservationQueryService(BaseQueryService):
    def list_reservations(
        self, request: ClassroomReservationQueryRequest
    ) -> PageResult[ClassroomReservationDTO]:
        conditions: list[str] = []
        params: list[Any] = []
        if request.reservation_id is not None:
            params.append(int(request.reservation_id))
            conditions.append(f"r.reservation_id = ${len(params)}")
        if request.status:
            params.append(request.status.strip().lower())
            conditions.append(f"r.status = ${len(params)}")
        if request.classroom_id is not None:
            params.append(int(request.classroom_id))
            conditions.append(f"r.classroom_id = ${len(params)}")
        if request.semester_id is not None:
            params.append(int(request.semester_id))
            conditions.append(f"r.semester_id = ${len(params)}")
        if request.reservation_date is not None:
            params.append(request.reservation_date)
            conditions.append(f"r.reservation_date = ${len(params)}")
        if request.requested_by is not None:
            params.append(int(request.requested_by))
            conditions.append(f"r.requested_by = ${len(params)}")
        where = f" WHERE {' AND '.join(conditions)}" if conditions else ""
        total = int(
            self._scalar(
                f"SELECT COUNT(*) FROM classroom_reservation r{where}",
                tuple(params),
                0,
            )
        )
        rows = self._query(
            "SELECT r.*, c.building, c.room_number, c.capacity AS classroom_capacity, "
            "       s.semester_code, a.username AS applicant_username "
            "FROM classroom_reservation r "
            "JOIN classroom c ON c.classroom_id = r.classroom_id "
            "JOIN semester s ON s.semester_id = r.semester_id "
            "LEFT JOIN user_account a ON a.account_id = r.requested_by"
            f"{where} ORDER BY r.reservation_id DESC "
            f"LIMIT {request.page.limit} OFFSET {request.page.offset}",
            tuple(params),
        )
        return PageResult.of(
            [_reservation_dto(row) for row in rows], total, request.page
        )
