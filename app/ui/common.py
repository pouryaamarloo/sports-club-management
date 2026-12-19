"""Shared console UI helpers: colors, tables, prompts and menu utilities."""
from __future__ import annotations

import os
import re
import sys
from typing import Callable, Sequence

from app.exceptions import BackSignal, ClubError, ValidationError

BACK_VALUE = "0"


# ---------------------------------------------------------------------------
# Colors (enabled only on interactive terminals that support ANSI)
# ---------------------------------------------------------------------------


def _enable_ansi() -> bool:
    if os.environ.get("NO_COLOR"):
        return False
    try:
        if not sys.stdout.isatty():
            return False
    except Exception:  # pragma: no cover - exotic stdout replacements
        return False
    if os.name == "nt":
        try:
            import ctypes

            kernel32 = ctypes.windll.kernel32
            handle = kernel32.GetStdHandle(-11)
            mode = ctypes.c_ulong()
            if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
                kernel32.SetConsoleMode(handle, mode.value | 0x0004)
                return True
            return False
        except Exception:  # pragma: no cover
            return False
    return True


_COLOR = _enable_ansi()


def _wrap(text: str, code: str) -> str:
    if not _COLOR:
        return text
    return f"\033[{code}m{text}\033[0m"


def success_text(text: str) -> str:
    return _wrap(text, "32")


def error_text(text: str) -> str:
    return _wrap(text, "31")


def warning_text(text: str) -> str:
    return _wrap(text, "33")


def info_text(text: str) -> str:
    return _wrap(text, "36")


def bold_text(text: str) -> str:
    return _wrap(text, "1")


def dim_text(text: str) -> str:
    return _wrap(text, "2")


# ---------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------


def show_header(title: str) -> None:
    print()
    print(bold_text(info_text(f"=== {title} ===")))


def show_success(text: str) -> None:
    print(success_text(f"✔ {text}"))


def show_error(text: str) -> None:
    print(error_text(f"✘ {text}"))


def show_warning(text: str) -> None:
    print(warning_text(f"! {text}"))


def show_message(text: str) -> None:
    print(text)


def pause() -> None:
    try:
        input("\nPress Enter to continue...")
    except EOFError:
        pass


def print_table(headers: Sequence[str], rows: Sequence[Sequence[object]]) -> None:
    """Print a simple aligned pipe-separated table."""
    if not rows:
        print("  (No items to display)")
        return
    str_rows = [[str(cell) for cell in row] for row in rows]
    widths = [len(str(header)) for header in headers]
    for row in str_rows:
        for index, cell in enumerate(row):
            if index < len(widths):
                widths[index] = max(widths[index], len(cell))

    def format_row(cells: Sequence[str]) -> str:
        padded: list[str] = []
        for index, cell in enumerate(cells):
            width = widths[index] if index < len(widths) else len(cell)
            padded.append(cell + " " * max(width - len(cell), 0))
        return " | ".join(padded)

    print(format_row([str(header) for header in headers]))
    print("-+-".join("-" * width for width in widths))
    for row in str_rows:
        print(format_row(row))


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------


def read_line(
    label: str, *, allow_back: bool = True, show_back_hint: bool = True
) -> str:
    """Read a trimmed line; raise BackSignal when the user enters 0."""
    hint = ""
    if allow_back and show_back_hint:
        hint = " " + dim_text("(0 = Back)")
    raw = input(f"{label}{hint}: ")
    value = raw.strip()
    if allow_back and value == BACK_VALUE:
        raise BackSignal()
    return value


def read_menu_choice(prompt: str = "Your choice") -> str:
    """Read a menu selection (EOFError propagates to the main loop)."""
    return input(f"{prompt}: ").strip()


def ask_text(
    label: str,
    *,
    validator: Callable[[str], str] | None = None,
    allow_back: bool = True,
    allow_empty: bool = False,
    empty_message: str | None = None,
    show_back_hint: bool = True,
) -> str:
    """Prompt until a valid (non-empty) value is entered."""
    while True:
        value = read_line(label, allow_back=allow_back, show_back_hint=show_back_hint)
        if value == "":
            if allow_empty:
                return ""
            show_error(empty_message or "This value cannot be empty.")
            continue
        if validator is None:
            return value
        try:
            return validator(value)
        except ValidationError as exc:
            show_error(str(exc))
            continue


def ask_optional_text(
    label: str,
    current: str = "",
    *,
    validator: Callable[[str], str] | None = None,
) -> str | None:
    """Ask for a value where an empty input keeps the current one (returns None)."""
    if current:
        prompt_text = f"{label} (current: {current}; Enter = keep unchanged)"
    else:
        prompt_text = f"{label} (Enter = keep unchanged)"
    while True:
        value = read_line(prompt_text)
        if value == "":
            return None
        if validator is None:
            return value
        try:
            return validator(value)
        except ValidationError as exc:
            show_error(str(exc))
            continue


def ask_optional_int(
    label: str,
    current: int,
    *,
    minimum: int = 1,
    allow_back: bool = True,
) -> int | None:
    """Ask for a new integer; empty input returns None (keep current)."""
    while True:
        value = read_line(
            f"{label} (current: {current}; Enter = keep unchanged)", allow_back=allow_back
        )
        if value == "":
            return None
        if re.fullmatch(r"\d+", value):
            number = int(value)
            if number >= minimum:
                return number
        show_error(f"Please enter an integer greater than or equal to {minimum}.")


def ask_int(
    label: str,
    *,
    positive: bool = True,
    allow_zero: bool = False,
    min_value: int | None = None,
    max_value: int | None = None,
    default_zero: bool = False,
    allow_back: bool = True,
) -> int:
    """Ask for an integer with optional range checks."""
    hint = " (empty = 0)" if default_zero else ""
    while True:
        value = read_line(label + hint, allow_back=allow_back)
        if value == "" and default_zero:
            return 0
        if not re.fullmatch(r"\d+", value):
            show_error("Please enter a non-negative integer.")
            continue
        number = int(value)
        if positive and not allow_zero and number == 0:
            show_error("The number must be greater than zero.")
            continue
        if min_value is not None and number < min_value:
            show_error(f"The number must be at least {min_value}.")
            continue
        if max_value is not None and number > max_value:
            show_error(f"The number must be at most {max_value}.")
            continue
        return number


def ask_amount(label: str, default: int | None = None) -> int:
    """Ask for a positive amount; an empty input uses ``default`` when given."""
    hint = f" (Enter = {default:,})" if default is not None else ""
    while True:
        value = read_line(f"{label}{hint}")
        if value == "" and default is not None:
            return default
        if not re.fullmatch(r"\d+", value):
            show_error("Amount must be a positive integer.")
            continue
        number = int(value)
        if number <= 0:
            show_error("Amount must be greater than zero.")
            continue
        return number


def _parse_yes_no(value: str) -> bool | None:
    lowered = value.strip().lower()
    if lowered in ("y", "yes", "true"):
        return True
    if lowered in ("n", "no", "false"):
        return False
    return None


def ask_yes_no(
    label: str,
    *,
    default: bool | None = None,
    allow_back: bool = True,
) -> bool:
    default_hint = ""
    if default is not None:
        default_hint = ", Enter = " + ("Yes" if default else "No")
    while True:
        value = read_line(
            f"{label} (y/n{default_hint})", allow_back=allow_back
        )
        if value == "" and default is not None:
            return default
        parsed = _parse_yes_no(value)
        if parsed is not None:
            return parsed
        show_error("Please enter y or n (yes or no).")


def ask_optional_bool(label: str, current: bool) -> bool | None:
    current_label = "Active" if current else "Inactive"
    while True:
        value = read_line(
            f"{label} (current: {current_label}; y/n or Enter = keep unchanged)"
        )
        if value == "":
            return None
        parsed = _parse_yes_no(value)
        if parsed is not None:
            return parsed
        show_error("Please enter y or n (or Enter to keep unchanged).")


def ask_choice(
    prompt_text: str,
    options: Sequence[tuple[str, str]],
    *,
    allow_back: bool = True,
) -> str:
    """Print numbered options and return the selected key."""
    for key, label in options:
        print(f"  {key}) {label}")
    if allow_back:
        print(f"  {BACK_VALUE}) Back")
    keys = {key for key, _ in options}
    while True:
        value = read_line(prompt_text, allow_back=allow_back, show_back_hint=False)
        if value in keys:
            return value
        show_error("Invalid option; please choose one of the displayed options.")


# ---------------------------------------------------------------------------
# Flow runner
# ---------------------------------------------------------------------------


def run_flow(flow: Callable[..., None], *args: object) -> None:
    """Run a UI flow, turning BackSignal / domain errors into friendly messages."""
    try:
        flow(*args)
    except BackSignal:
        show_warning("Operation cancelled.")
    except ClubError as exc:
        show_error(str(exc))
