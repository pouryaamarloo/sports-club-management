"""Input validation helpers based on regular expressions.

Every public ``validate_*`` function either returns a normalized value or
raises :class:`~app.exceptions.ValidationError` with a user-friendly
message.
"""
from __future__ import annotations

import re

from app.exceptions import ValidationError
from app.models import WEEK_DAYS

# Usernames start with an English letter and may contain letters, digits or "_".
USERNAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]{2,19}$")

# Password: at least one English letter, one digit and one of @ or &, no spaces.
PASSWORD_PATTERN = re.compile(r"^(?=.*[A-Za-z])(?=.*\d)(?=.*[@&])\S{3,64}$")

# Email: ASCII local part, "@" and a domain that contains at least one dot.
EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$")

# Names and titles: English/Persian letters, digits (for titles), spaces, ZWNJ and dash.
# Titles must contain at least one letter (pure numbers or symbols are rejected).
NAME_PATTERN = re.compile(r"^[A-Za-z\u0600-\u06FF\u200c\s]{2,50}$")
TITLE_PATTERN = re.compile(r"^(?=.*[^\W\d_])[\w\u200c\s\-]{2,60}$")

INT_PATTERN = re.compile(r"^\d+$")
TIME_PATTERN = re.compile(r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
SHEBA_PATTERN = re.compile(r"^IR\d{24}$", re.IGNORECASE)


def validate_username(value: str) -> str:
    """Usernames must be unique (checked by services) and match the regex."""
    value = value.strip()
    if not USERNAME_PATTERN.fullmatch(value):
        raise ValidationError(
            "Username must be 3 to 20 characters long, start with an English letter, "
            "and contain only English letters, digits, and _."
        )
    return value


def validate_password(value: str) -> str:
    if len(value) < 3 or len(value) > 64:
        raise ValidationError("Password must be between 3 and 64 characters long.")
    if re.search(r"\s", value):
        raise ValidationError("Password must not contain spaces.")
    if not re.search(r"[A-Za-z]", value):
        raise ValidationError("Password must contain at least one English letter.")
    if not re.search(r"\d", value):
        raise ValidationError("Password must contain at least one digit.")
    if not re.search(r"[@&]", value):
        raise ValidationError("Password must contain at least one of the characters @ or &.")
    if not PASSWORD_PATTERN.fullmatch(value):
        raise ValidationError(
            "Password must contain at least one English letter, one digit, and one of @ or &."
        )
    return value


def validate_email(value: str) -> str:
    value = value.strip()
    if "@" not in value or "." not in value.split("@")[-1]:
        raise ValidationError(
            "Email must contain @ and a domain with a dot (example: name@example.com)."
        )
    if not EMAIL_PATTERN.fullmatch(value):
        raise ValidationError("Invalid email format (valid example: name@example.com).")
    return value


def validate_name(value: str, field_label: str = "Name") -> str:
    value = value.strip()
    if not NAME_PATTERN.fullmatch(value):
        raise ValidationError(
            f"{field_label} must be between 2 and 50 characters and contain only letters."
        )
    return value


def validate_title(value: str, field_label: str = "Title") -> str:
    value = value.strip()
    if not TITLE_PATTERN.fullmatch(value):
        raise ValidationError(
            f"{field_label} must be between 2 and 60 characters, contain only "
            "letters, digits, spaces, and dashes, and include at least one letter."
        )
    return value


def validate_positive_int(value: str | int, field_label: str = "Value") -> int:
    text = str(value).strip()
    if not INT_PATTERN.fullmatch(text):
        raise ValidationError(f"{field_label} must be a positive integer.")
    number = int(text)
    if number <= 0:
        raise ValidationError(f"{field_label} must be greater than zero.")
    return number


def validate_non_negative_int(value: str | int, field_label: str = "Value") -> int:
    text = str(value).strip()
    if not INT_PATTERN.fullmatch(text):
        raise ValidationError(f"{field_label} must be a non-negative integer.")
    return int(text)


def validate_day(value: str) -> str:
    value = value.strip()
    if value not in WEEK_DAYS:
        raise ValidationError(
            "Invalid day of the week. Valid days: " + ", ".join(WEEK_DAYS)
        )
    return value


def validate_time(value: str) -> str:
    value = value.strip()
    match = TIME_PATTERN.fullmatch(value)
    if not match:
        raise ValidationError("Time must be in HH:MM format (example: 18:30).")
    hour, minute = value.split(":")
    return f"{int(hour):02d}:{int(minute):02d}"


def validate_equipment_item(item: str) -> str:
    """Validate a single equipment name."""
    item = item.strip()
    if not TITLE_PATTERN.fullmatch(item):
        raise ValidationError(
            f"Equipment name '{item}' is invalid; it must be 2 to 60 characters, "
            "contain only letters, digits, spaces, or dashes, and include at least one letter."
        )
    return item


def validate_equipment(value: str) -> list[str]:
    """Parse a comma-separated equipment string into a clean list."""
    parts = re.split(r"[,،\n]", value)
    items = [part.strip() for part in parts if part.strip()]
    if not items:
        raise ValidationError("Please enter at least one equipment item (separated by commas).")
    return [validate_equipment_item(item) for item in items]


def validate_non_empty_text(value: str, field_label: str = "Description") -> str:
    value = value.strip()
    if not value:
        raise ValidationError(f"{field_label} cannot be empty.")
    if len(value) > 200:
        raise ValidationError(f"{field_label} can be at most 200 characters long.")
    return value
