"""管理员 CSV 压缩包批量导入服务。

压缩包只负责打包与文件调度：每个 CSV 仍逐文件调用现有
``CsvTransferService.import_csv``，因此自然键、引用、逐行校验、权限和
审计语义与单表导入保持一致。当前仅支持 ZIP，并按数据集依赖顺序处理，
不依赖压缩包内的文件排列顺序。
"""

from __future__ import annotations

import io
import re
import zipfile
import zlib
from dataclasses import dataclass
from pathlib import PurePosixPath

from academic_backend.application.admin.csv_service import (
    CSV_DATASET_ORDER,
    CsvTransferService,
)
from academic_backend.application.auth.service import AuthService
from academic_backend.infrastructure.audit import AuditService
from academic_backend.infrastructure.security.rbac import (
    AuthPrincipal,
    Authorizer,
    PermissionCode,
)
from academic_backend.infrastructure.unit_of_work import UnitOfWorkFactory
from academic_backend.interfaces.dto.data_transfer import (
    CsvArchiveFileResultDTO,
    CsvArchiveImportRequest,
    CsvArchiveImportResultDTO,
    CsvImportRequest,
)
from academic_backend.interfaces.errors import ErrorCode, ValidationError

# 压缩包是管理员上传的不可信输入：限制条目数与解压后的体积，避免
# 解压炸弹或意外选错整个目录的压缩包。上限以压缩后的 HTTP 请求体
# 限制为第一道门，这里是解压阶段的第二道门。
MAX_ARCHIVE_ENTRIES = 256
MAX_ARCHIVE_MEMBER_BYTES = 16 * 1024 * 1024
MAX_ARCHIVE_TOTAL_BYTES = 64 * 1024 * 1024
_IMPORT_MODES = {"skip_existing", "fail_existing"}
_EXPORTED_STEM_SUFFIX = re.compile(r"^(.+)-(?:template|\d{8}-\d{6})$")

# 文件名大小写不敏感；同时接受常见英文单数文件名，避免用户手工
# 打包 students.csv / Student.csv 时因为命名差异而整包失败。
_SINGULAR_DATASET_ALIASES = {
    "college": "colleges",
    "major": "majors",
    "class": "classes",
    "person": "persons",
    "account": "accounts",
    "counselor": "counselors",
    "teacher": "teachers",
    "student": "students",
    "course": "courses",
    "prerequisite": "prerequisites",
    "semester": "semesters",
    "classroom": "classrooms",
    "offering": "offerings",
    "offering_teacher": "offering_teachers",
    "schedule": "schedules",
}


@dataclass(frozen=True)
class CsvArchiveMember:
    """压缩包中一个已识别的 CSV 文件（仍为原始字节，等待逐文件解析）。"""

    dataset: str
    file_name: str
    content: bytes


@dataclass(frozen=True)
class CsvArchiveContents:
    """一次 ZIP 解包的结果；成员已经按依赖顺序排列。"""

    members: tuple[CsvArchiveMember, ...]
    ignored_files: tuple[str, ...]


def _dataset_for_stem(stem: str, dataset_order: tuple[str, ...]) -> str | None:
    normalized = stem.strip().lower()
    candidates = [normalized]
    exported_match = _EXPORTED_STEM_SUFFIX.fullmatch(normalized)
    if exported_match:
        candidates.insert(0, exported_match.group(1))
    for candidate in candidates:
        if candidate in dataset_order:
            return candidate
        alias = _SINGULAR_DATASET_ALIASES.get(candidate)
        if alias in dataset_order:
            return alias
    return None


def _normalise_member_name(info: zipfile.ZipInfo) -> str:
    """把 ZIP 内路径规范化为相对 POSIX 路径并拒绝可疑路径。"""

    name = info.filename.replace("\\", "/")
    path = PurePosixPath(name)
    if (
        not name
        or path.is_absolute()
        or any(part in {"..", ""} for part in path.parts)
        or any(":" in part for part in path.parts)
    ):
        raise ValidationError("压缩包包含非法文件路径", {"file_name": info.filename})
    return path.as_posix()


def read_csv_archive(
    archive: bytes,
    dataset_order: tuple[str, ...] = CSV_DATASET_ORDER,
) -> CsvArchiveContents:
    """读取并校验 ZIP，只做打包层解析，不写数据库。

    - 只把文件名以 ``.csv`` 结尾（不区分大小写）的条目视为数据文件；
    - 文件名取路径的 basename，支持压缩包内多一层目录；
    - 非 CSV 文件、以点开头的隐藏文件和 ``__MACOSX`` 元数据会被忽略；
    - 不支持的 CSV 文件名、同一数据集出现多次、加密文件、非法路径和超限
      压缩包都会在导入任何数据前整体拒绝；
    - 结果按 ``dataset_order``（当前是 15 个数据集的依赖顺序）排列。
    """

    if isinstance(archive, bytearray):
        archive = bytes(archive)
    if not isinstance(archive, bytes):
        raise ValidationError("压缩包内容必须是 bytes")
    if not archive:
        raise ValidationError("压缩包内容为空")

    try:
        with zipfile.ZipFile(io.BytesIO(archive)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ARCHIVE_ENTRIES:
                raise ValidationError(
                    "压缩包条目过多",
                    {"max_entries": MAX_ARCHIVE_ENTRIES, "actual_entries": len(infos)},
                )

            unknown_files: list[str] = []
            ignored_files: list[str] = []
            by_dataset: dict[str, tuple[str, zipfile.ZipInfo]] = {}
            for info in infos:
                if info.is_dir():
                    continue
                file_name = _normalise_member_name(info)
                path = PurePosixPath(file_name)
                if (
                    any(part == "__MACOSX" for part in path.parts)
                    or path.name.startswith(".")
                ):
                    ignored_files.append(file_name)
                    continue
                if path.suffix.lower() != ".csv":
                    ignored_files.append(file_name)
                    continue
                dataset = _dataset_for_stem(path.stem.strip().lower(), dataset_order)
                if dataset is None:
                    unknown_files.append(file_name)
                    continue
                if dataset in by_dataset:
                    raise ValidationError(
                        "压缩包内同一数据集出现多个 CSV 文件",
                        {
                            "dataset": dataset,
                            "files": [by_dataset[dataset][0], file_name],
                        },
                    )
                if info.flag_bits & 0x1:
                    raise ValidationError(
                        "压缩包包含加密文件，暂不支持",
                        {"file_name": file_name},
                    )
                if info.file_size > MAX_ARCHIVE_MEMBER_BYTES:
                    raise ValidationError(
                        "压缩包内 CSV 文件过大",
                        {
                            "file_name": file_name,
                            "max_bytes": MAX_ARCHIVE_MEMBER_BYTES,
                        },
                    )
                by_dataset[dataset] = (file_name, info)

            if unknown_files:
                raise ValidationError(
                    "压缩包包含不支持或无法识别的 CSV 文件: "
                    + ", ".join(sorted(unknown_files)),
                    {"files": sorted(unknown_files)},
                )
            if not by_dataset:
                raise ValidationError("压缩包中没有可识别的 CSV 文件")

            members: list[CsvArchiveMember] = []
            total_bytes = 0
            ordered = sorted(
                by_dataset.items(),
                key=lambda item: dataset_order.index(item[0]),
            )
            for dataset, (file_name, info) in ordered:
                try:
                    with zf.open(info) as handle:
                        content = handle.read(MAX_ARCHIVE_MEMBER_BYTES + 1)
                except (
                    zipfile.BadZipFile,
                    zipfile.LargeZipFile,
                    NotImplementedError,
                    RuntimeError,
                    OSError,
                    EOFError,
                    zlib.error,
                ) as error:
                    raise ValidationError(
                        "压缩包内 CSV 文件读取失败",
                        {"file_name": file_name},
                    ) from error
                if len(content) > MAX_ARCHIVE_MEMBER_BYTES:
                    raise ValidationError(
                        "压缩包内 CSV 文件过大",
                        {
                            "file_name": file_name,
                            "max_bytes": MAX_ARCHIVE_MEMBER_BYTES,
                        },
                    )
                total_bytes += len(content)
                if total_bytes > MAX_ARCHIVE_TOTAL_BYTES:
                    raise ValidationError(
                        "压缩包解压后总大小过大",
                        {"max_bytes": MAX_ARCHIVE_TOTAL_BYTES},
                    )
                members.append(
                    CsvArchiveMember(
                        dataset=dataset,
                        file_name=file_name,
                        content=content,
                    )
                )
            return CsvArchiveContents(
                members=tuple(members),
                ignored_files=tuple(sorted(ignored_files)),
            )
    except ValidationError:
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, OSError) as error:
        raise ValidationError("压缩包不是合法的 ZIP 文件") from error


class CsvArchiveImportService:
    """一次导入多个 CSV 数据集的管理员应用服务。"""

    def __init__(
        self,
        csv_service: CsvTransferService,
        auth_service: AuthService,
        audit_service: AuditService,
        uow_factory: UnitOfWorkFactory,
    ) -> None:
        self._csv = csv_service
        self._auth = auth_service
        self._audit = audit_service
        self._uow = uow_factory

    def _authorize(self, token: str) -> AuthPrincipal:
        principal = self._auth.authenticate(token)
        Authorizer.require(principal, PermissionCode.ADMIN_ALL)
        return principal

    @staticmethod
    def _mode(mode: str) -> str:
        value = (mode or "skip_existing").strip().lower()
        if value not in _IMPORT_MODES:
            raise ValidationError("mode 只能是 skip_existing 或 fail_existing")
        return value

    def import_csv_archive(
        self, token: str, request: CsvArchiveImportRequest
    ) -> CsvArchiveImportResultDTO:
        """解包并逐个调用单表导入，返回每个文件的独立结果和汇总。"""

        principal = self._authorize(token)
        mode = self._mode(request.mode)
        contents = read_csv_archive(request.archive)

        file_results: list[CsvArchiveFileResultDTO] = []
        for member in contents.members:
            try:
                content = member.content.decode("utf-8-sig")
            except UnicodeDecodeError:
                file_results.append(
                    CsvArchiveFileResultDTO(
                        file_name=member.file_name,
                        dataset=member.dataset,
                        status="failed",
                        error_code=ErrorCode.INVALID_ARGUMENT.value,
                        error="CSV 文件不是合法的 UTF-8",
                    )
                )
                continue
            try:
                result = self._csv.import_csv(
                    token,
                    CsvImportRequest(
                        dataset=member.dataset,
                        content=content,
                        mode=mode,
                    ),
                )
            except ValidationError as error:
                file_results.append(
                    CsvArchiveFileResultDTO(
                        file_name=member.file_name,
                        dataset=member.dataset,
                        status="failed",
                        error_code=error.code.value,
                        error=error.message,
                    )
                )
                continue
            file_results.append(
                CsvArchiveFileResultDTO(
                    file_name=member.file_name,
                    dataset=member.dataset,
                    status="completed_with_errors" if result.error_rows else "completed",
                    result=result,
                )
            )

        completed_files = sum(1 for item in file_results if item.result is not None)
        failed_files = len(file_results) - completed_files
        total_rows = sum(
            item.result.total_rows for item in file_results if item.result is not None
        )
        created_rows = sum(
            item.result.created_rows for item in file_results if item.result is not None
        )
        skipped_rows = sum(
            item.result.skipped_rows for item in file_results if item.result is not None
        )
        error_rows = sum(
            item.result.error_rows for item in file_results if item.result is not None
        )

        with self._uow.write() as uow:
            audit_id = self._audit.record(
                uow,
                action="data.csv.archive.import",
                actor=principal,
                target_type="csv_archive",
                detail={
                    "mode": mode,
                    "total_files": len(file_results),
                    "completed_files": completed_files,
                    "failed_files": failed_files,
                    "total_rows": total_rows,
                    "created_rows": created_rows,
                    "skipped_rows": skipped_rows,
                    "error_rows": error_rows,
                    "files": [
                        {
                            "file_name": item.file_name,
                            "dataset": item.dataset,
                            "status": item.status,
                        }
                        for item in file_results
                    ],
                },
            )
        return CsvArchiveImportResultDTO(
            mode=mode,
            total_files=len(file_results),
            completed_files=completed_files,
            failed_files=failed_files,
            total_rows=total_rows,
            created_rows=created_rows,
            skipped_rows=skipped_rows,
            error_rows=error_rows,
            files=tuple(file_results),
            ignored_files=contents.ignored_files,
            audit_id=audit_id,
        )
