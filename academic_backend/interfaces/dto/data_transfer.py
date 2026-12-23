"""CSV 批量导入/导出 DTO。"""

from __future__ import annotations

from dataclasses import dataclass

from academic_backend.interfaces.dto.serialize import Dto


@dataclass(frozen=True)
class CsvDatasetDTO(Dto):
    name: str
    title: str
    description: str
    export_columns: tuple[str, ...]
    import_columns: tuple[str, ...]
    required_columns: tuple[str, ...]


@dataclass(frozen=True)
class CsvExportRequest(Dto):
    dataset: str
    template: bool = False


@dataclass(frozen=True)
class CsvExportDTO(Dto):
    dataset: str
    file_name: str
    columns: tuple[str, ...]
    row_count: int
    content: str


@dataclass(frozen=True)
class CsvImportRequest(Dto):
    dataset: str
    content: str
    mode: str = "skip_existing"


@dataclass(frozen=True)
class CsvImportErrorDTO(Dto):
    row: int
    field: str | None
    message: str


@dataclass(frozen=True)
class CsvImportResultDTO(Dto):
    dataset: str
    mode: str
    total_rows: int
    created_rows: int
    skipped_rows: int
    error_rows: int
    errors: tuple[CsvImportErrorDTO, ...]
    errors_truncated: bool = False
