"""教室预约 DTO：教学空档中的按座位自习与整间活动申请。"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime

from academic_backend.interfaces.dto.common import PageRequest
from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class ClassroomAvailabilityRequest(Dto):
    semester_id: int
    reservation_date: date
    start_period: int
    end_period: int
    requested_seats: int | None = None


@dataclass(frozen=True)
class ClassroomAvailabilityDTO(Dto):
    classroom_id: int
    building: str
    room_number: str
    capacity: int
    room_type: str | None
    teaching_occupied: bool
    reserved_seats: int
    remaining_seats: int
    available: bool


@dataclass(frozen=True)
class ClassroomReservationApplyRequest(Dto):
    classroom_id: int
    semester_id: int
    reservation_date: date
    start_period: int
    end_period: int
    purpose: str
    requested_seats: int | None = None
    whole_room: bool = False
    idempotency_key: str | None = None


@dataclass(frozen=True)
class ClassroomReservationCancelRequest(Dto):
    reservation_id: int
    reason: str | None = None


@dataclass(frozen=True)
class ClassroomReservationReviewRequest(Dto):
    reservation_id: int
    decision: str
    remark: str | None = None


@dataclass(frozen=True)
class ClassroomReservationQueryRequest(Dto):
    page: PageRequest = field(default_factory=PageRequest)
    reservation_id: int | None = None
    status: str | None = None
    classroom_id: int | None = None
    semester_id: int | None = None
    reservation_date: date | None = None
    requested_by: int | None = None


@dataclass(frozen=True)
class ClassroomReservationDTO(Dto):
    reservation_id: int
    classroom_id: int
    building: str
    room_number: str
    classroom_capacity: int
    semester_id: int
    semester_code: str | None
    reservation_date: date
    week_no: int
    weekday: int
    start_period: int
    end_period: int
    requested_seats: int
    whole_room: bool
    purpose: str
    status: str
    requested_by: int
    applicant_username: str | None
    applicant_role: str
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_remark: str | None
    cancel_reason: str | None
    created_at: datetime | None
    updated_at: datetime | None
