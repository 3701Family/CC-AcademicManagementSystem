"""CSV 批量导入/导出 DTO。"""

from __future__ import annotations

from dataclasses import dataclass, field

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


@dataclass(frozen=True)
class CsvArchiveImportRequest(Dto):
    """管理员上传的 CSV 压缩包（当前支持 ZIP）。"""

    archive: bytes = field(metadata={"sensitive": True})
    mode: str = "skip_existing"


@dataclass(frozen=True)
class CsvArchiveFileResultDTO(Dto):
    """压缩包内一个 CSV 文件的独立导入结果。"""

    file_name: str
    dataset: str
    status: str
    result: CsvImportResultDTO | None = None
    error_code: str | None = None
    error: str | None = None


@dataclass(frozen=True)
class CsvArchiveImportResultDTO(Dto):
    """一次 CSV 压缩包批量导入的汇总结果。"""

    mode: str
    total_files: int
    completed_files: int
    failed_files: int
    total_rows: int
    created_rows: int
    skipped_rows: int
    error_rows: int
    files: tuple[CsvArchiveFileResultDTO, ...]
    ignored_files: tuple[str, ...] = ()
    audit_id: int | None = None
