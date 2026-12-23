"""CSV 导出文件写入。"""

from __future__ import annotations

import csv
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any, Mapping, Sequence

from academic_backend.interfaces.errors import ServiceUnavailableError


class ExportService:
    def __init__(self, export_dir: Path | None) -> None:
        self._export_dir = export_dir

    def write_csv(
        self, report_type: str, columns: Sequence[str], rows: Sequence[Mapping[str, Any]]
    ) -> tuple[Path, int]:
        if self._export_dir is None:
            raise ServiceUnavailableError("未配置 ACADEMIC_EXPORT_DIR")
        directory = self._export_dir.resolve()
        if not directory.exists():
            directory.mkdir(parents=True, exist_ok=True)
        name = (
            f"{report_type}-{datetime.now().strftime('%Y%m%d-%H%M%S')}-"
            f"{secrets.token_hex(3)}.csv"
        )
        target = directory / name
        staging = directory / f"{name}.partial"
        try:
            with staging.open("w", encoding="utf-8-sig", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(columns), extrasaction="ignore")
                writer.writeheader()
                for row in rows:
                    writer.writerow({column: row.get(column) for column in columns})
            staging.replace(target)
        except OSError:
            if staging.exists():
                staging.unlink(missing_ok=True)
            raise ServiceUnavailableError("导出文件写入失败") from None
        return target, len(rows)
