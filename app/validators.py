"""Input validation helpers based on regular expressions.

Every public ``validate_*`` function either returns a normalized value or
raises :class:`~app.exceptions.ValidationError` with a user-friendly
Persian message.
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
NAME_PATTERN = re.compile(r"^[A-Za-z\u0600-\u06FF\u200c\s]{2,50}$")
TITLE_PATTERN = re.compile(r"^[\w\u0600-\u06FF\u200c\s\-]{2,60}$")

INT_PATTERN = re.compile(r"^\d+$")
TIME_PATTERN = re.compile(r"^([01]?[0-9]|2[0-3]):[0-5][0-9]$")
SHEBA_PATTERN = re.compile(r"^IR\d{24}$", re.IGNORECASE)


def validate_username(value: str) -> str:
    """Usernames must be unique (checked by services) and match the regex."""
    value = value.strip()
    if not USERNAME_PATTERN.fullmatch(value):
        raise ValidationError(
            "نام کاربری باید ۳ تا ۲۰ کاراکتر باشد، با حرف انگلیسی شروع شود و فقط شامل حروف انگلیسی، عدد و _ باشد."
        )
    return value


def validate_password(value: str) -> str:
    if len(value) < 3 or len(value) > 64:
        raise ValidationError("رمز عبور باید بین ۳ تا ۶۴ کاراکتر باشد.")
    if re.search(r"\s", value):
        raise ValidationError("رمز عبور نباید فاصله داشته باشد.")
    if not re.search(r"[A-Za-z]", value):
        raise ValidationError("رمز عبور باید حداقل شامل یک حرف انگلیسی باشد.")
    if not re.search(r"\d", value):
        raise ValidationError("رمز عبور باید حداقل شامل یک عدد باشد.")
    if not re.search(r"[@&]", value):
        raise ValidationError("رمز عبور باید حداقل شامل یکی از کاراکترهای @ یا & باشد.")
    if not PASSWORD_PATTERN.fullmatch(value):
        raise ValidationError(
            "رمز عبور باید حداقل یک حرف انگلیسی، یک عدد و یکی از @ یا & داشته باشد."
        )
    return value


def validate_email(value: str) -> str:
    value = value.strip()
    if "@" not in value or "." not in value.split("@")[-1]:
        raise ValidationError("ایمیل باید شامل @ و دامنه‌ای دارای . باشد (مثال: name@example.com).")
    if not EMAIL_PATTERN.fullmatch(value):
        raise ValidationError("قالب ایمیل معتبر نیست (مثال صحیح: name@example.com).")
    return value


def validate_name(value: str, field_label: str = "نام") -> str:
    value = value.strip()
    if not NAME_PATTERN.fullmatch(value):
        raise ValidationError(
            f"{field_label} باید بین ۲ تا ۵۰ کاراکتر و فقط شامل حروف باشد."
        )
    return value


def validate_title(value: str, field_label: str = "عنوان") -> str:
    value = value.strip()
    if not TITLE_PATTERN.fullmatch(value):
        raise ValidationError(
            f"{field_label} باید بین ۲ تا ۶۰ کاراکتر باشد (حروف، عدد، فاصله و خط تیره مجاز است)."
        )
    return value


def validate_positive_int(value: str | int, field_label: str = "مقدار") -> int:
    text = str(value).strip()
    if not INT_PATTERN.fullmatch(text):
        raise ValidationError(f"{field_label} باید یک عدد صحیح مثبت باشد.")
    number = int(text)
    if number <= 0:
        raise ValidationError(f"{field_label} باید بزرگ‌تر از صفر باشد.")
    return number


def validate_non_negative_int(value: str | int, field_label: str = "مقدار") -> int:
    text = str(value).strip()
    if not INT_PATTERN.fullmatch(text):
        raise ValidationError(f"{field_label} باید یک عدد صحیح نامنفی باشد.")
    return int(text)


def validate_day(value: str) -> str:
    value = value.strip()
    if value not in WEEK_DAYS:
        raise ValidationError(
            "روز هفته معتبر نیست. روزهای مجاز: " + "، ".join(WEEK_DAYS)
        )
    return value


def validate_time(value: str) -> str:
    value = value.strip()
    match = TIME_PATTERN.fullmatch(value)
    if not match:
        raise ValidationError("ساعت باید در قالب HH:MM باشد (مثال: 18:30).")
    hour, minute = value.split(":")
    return f"{int(hour):02d}:{int(minute):02d}"


def validate_equipment(value: str) -> list[str]:
    """Parse a comma-separated equipment string into a clean list."""
    parts = re.split(r"[,،\n]", value)
    items = [part.strip() for part in parts if part.strip()]
    if not items:
        raise ValidationError("حداقل یک تجهیز وارد کنید (با کاما جدا کنید).")
    cleaned: list[str] = []
    for item in items:
        if not TITLE_PATTERN.fullmatch(item):
            raise ValidationError(
                f"نام تجهیز «{item}» معتبر نیست؛ فقط حروف، عدد، فاصله و خط تیره مجاز است."
            )
        cleaned.append(item)
    return cleaned


def validate_non_empty_text(value: str, field_label: str = "توضیح") -> str:
    value = value.strip()
    if not value:
        raise ValidationError(f"{field_label} نمی‌تواند خالی باشد.")
    if len(value) > 200:
        raise ValidationError(f"{field_label} حداکثر می‌تواند ۲۰۰ کاراکتر باشد.")
    return value
