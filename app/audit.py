"""Activity audit log used by the :func:`app.decorators.log_action` decorator.

The log file is configured once at startup (``data/logs.txt``). Logging must
never crash the application, therefore I/O errors are silently ignored.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

_log_path: Path | None = None
_current_actor: str = "-"


def configure(log_path: str | Path) -> None:
    """Set the file where activity logs are appended."""
    global _log_path
    _log_path = Path(log_path)


def set_actor(username: str | None) -> None:
    """Set the username that is currently logged in (``None`` to clear)."""
    global _current_actor
    _current_actor = username or "-"


def get_actor() -> str:
    return _current_actor


def write_log(action: str, result: str, details: str = "") -> None:
    if _log_path is None:
        return
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{timestamp}] user={_current_actor} action={action} result={result}"
    if details:
        line += f" details={details}"
    try:
        _log_path.parent.mkdir(parents=True, exist_ok=True)
        with _log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(line + "\n")
    except OSError:
        # Audit logging is best-effort and must never break a user operation.
        pass
