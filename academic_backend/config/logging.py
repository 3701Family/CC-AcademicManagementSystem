"""日志配置与基础脱敏。"""

from __future__ import annotations

import logging
import re

_SECRET_PATTERN = re.compile(
    r"(?i)(password|passwd|pwd|secret|token|session_id|authorization)\s*[:=]\s*\S+"
)


class RedactionFilter(logging.Filter):
    """对日志文本做基础脱敏，避免口令/会话标识意外落入日志。"""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = _SECRET_PATTERN.sub(r"\1=[REDACTED]", record.msg)
        if record.args:
            try:
                record.msg = str(record.msg) % record.args
            except (TypeError, ValueError):
                record.msg = "日志参数格式化失败"
            record.args = ()
        return True


def configure_logging(level: str = "INFO") -> None:
    """配置根日志器；重复调用不会叠加处理器。"""

    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    if not getattr(root, "_academic_configured", False):
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        handler.addFilter(RedactionFilter())
        root.addHandler(handler)
        root._academic_configured = True  # type: ignore[attr-defined]
