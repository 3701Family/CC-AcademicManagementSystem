"""Logging setup shared by desktop GUI and standalone backend entries."""

from __future__ import annotations

import logging
import sys
from pathlib import Path


def setup_logging(log_path: Path, *, console_stream: bool = False) -> None:
    """Send logs to a UTF-8 file; windowed builds have no console stdout/stderr."""
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    if not console_stream and (sys.stdout is None or sys.stderr is None):
        stream = log_path.open("a", encoding="utf-8", buffering=1)
        sys.stdout = stream
        sys.stderr = stream
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    formatter = logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
    existing = {getattr(handler, "baseFilename", None) for handler in root.handlers}
    if str(log_path.resolve()) not in existing:
        handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(formatter)
        root.addHandler(handler)
    if console_stream and sys.stderr is not None and not any(isinstance(item, logging.StreamHandler) and not isinstance(item, logging.FileHandler) for item in root.handlers):
        stream_handler = logging.StreamHandler()
        stream_handler.setFormatter(formatter)
        root.addHandler(stream_handler)
    # Keep academic_backend.configure_logging() from attaching a duplicate
    # StreamHandler when it runs after this desktop setup.
    try:
        setattr(root, "_academic_configured", True)
    except Exception:
        pass
