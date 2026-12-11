"""Custom decorators used across the application."""
from __future__ import annotations

import functools
from typing import Any, Callable, TypeVar

from app import audit

F = TypeVar("F", bound=Callable[..., Any])


def log_action(action: str) -> Callable[[F], F]:
    """Log successful and failed calls of an important operation.

    Usage::

        @log_action("افزودن کاربر")
        def add_user(self, ...):
            ...

    Each call is appended to ``data/logs.txt`` with the current user, action
    name, timestamp and result. Exceptions are logged and re-raised so the
    normal error handling keeps working.
    """

    def decorator(func: F) -> F:
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            try:
                result = func(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 - we log and re-raise
                audit.write_log(action, "failure", f"{type(exc).__name__}: {exc}")
                raise
            audit.write_log(action, "success")
            return result

        return wrapper  # type: ignore[return-value]

    return decorator
