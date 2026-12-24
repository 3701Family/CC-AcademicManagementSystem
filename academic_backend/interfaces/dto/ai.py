"""AI 学情/教学总结 DTO。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class StudentAiSummaryRequest(Dto):
    semester_id: int | None = None
    focus: str | None = None


@dataclass(frozen=True)
class TeacherAiSummaryRequest(Dto):
    offering_id: int
    focus: str | None = None


@dataclass(frozen=True)
class CounselorAiSummaryRequest(Dto):
    class_id: int
    semester_id: int | None = None
    focus: str | None = None


@dataclass(frozen=True)
class AiSummaryDTO(Dto):
    audience: str
    report_type: str
    target_id: int | None
    semester_id: int | None
    title: str
    summary: str
    model: str
    generated_at: datetime
    audit_id: int | None = None
