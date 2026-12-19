"""Tests for regex-based validators."""
from __future__ import annotations

import unittest

from app import validators
from app.exceptions import ValidationError


class ValidatorTests(unittest.TestCase):
    # Username ---------------------------------------------------------

    def test_username_accepts_valid_values(self) -> None:
        for value in ("ali", "ali_123", "A12", "user_name_2026"):
            self.assertEqual(validators.validate_username(value), value)

    def test_username_strips_spaces(self) -> None:
        self.assertEqual(validators.validate_username("  ali  "), "ali")

    def test_username_rejects_invalid_values(self) -> None:
        for value in ("ab", "1ali", "علی", "user name", "user-name", "a" * 21, ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_username(value)

    # Password ---------------------------------------------------------

    def test_password_accepts_valid_values(self) -> None:
        for value in ("Abc@123", "x1&", "my&pass99", "A1@b2&c3"):
            self.assertEqual(validators.validate_password(value), value)

    def test_password_requires_letter_digit_and_special(self) -> None:
        invalid_values = [
            "abc123",       # no @ or &
            "abc@def",      # no digit
            "123@456",      # no English letter
            "Abc 1@",       # contains a space
            "a1",           # too short / no special
            "A1@" + "x" * 70,  # too long
            "",
        ]
        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_password(value)

    def test_password_with_persian_letter_only_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validators.validate_password("علی1@")

    # Email ------------------------------------------------------------

    def test_email_accepts_valid_values(self) -> None:
        for value in ("ali@club.ir", "a.b+c@example.com", "user_1@sub.domain.org"):
            self.assertEqual(validators.validate_email(value), value)

    def test_email_requires_at_and_dot_in_domain(self) -> None:
        for value in (
            "ali.club.ir",
            "ali@club",
            "ali@@club.ir",
            "علی@club.ir",
            "@club.ir",
            "ali@.ir",
            "",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_email(value)

    # Name / title -----------------------------------------------------

    def test_name_accepts_persian_and_english(self) -> None:
        self.assertEqual(validators.validate_name("علی رضایی"), "علی رضایی")
        self.assertEqual(validators.validate_name("Sara Smith"), "Sara Smith")
        self.assertEqual(validators.validate_name("زهرا"), "زهرا")

    def test_name_rejects_short_digits_and_symbols(self) -> None:
        for value in ("ع", "a", "1234", "علی123", "علی@", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_name(value)

    def test_title_accepts_digits_space_dash(self) -> None:
        self.assertEqual(
            validators.validate_title("کلاس یوگا - سطح 2"), "کلاس یوگا - سطح 2"
        )

    def test_title_rejects_too_short_or_invalid_symbols(self) -> None:
        for value in ("a", "x" * 61, "کلاس|ویژه", "1234", "----", "___", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_title(value)

    # Numbers ----------------------------------------------------------

    def test_positive_int(self) -> None:
        self.assertEqual(validators.validate_positive_int("10"), 10)
        self.assertEqual(validators.validate_positive_int(7), 7)
        for value in ("0", "-3", "1.5", "abc", "", -1):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_positive_int(value)

    def test_non_negative_int(self) -> None:
        self.assertEqual(validators.validate_non_negative_int("0"), 0)
        self.assertEqual(validators.validate_non_negative_int(90), 90)
        for value in ("-1", "x", "1.2"):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_non_negative_int(value)

    # Day / time -------------------------------------------------------

    def test_day(self) -> None:
        self.assertEqual(validators.validate_day("Saturday"), "Saturday")
        self.assertEqual(validators.validate_day("  Friday "), "Friday")
        with self.assertRaises(ValidationError):
            validators.validate_day("Funday")

    def test_time_normalizes_and_validates(self) -> None:
        self.assertEqual(validators.validate_time("8:05"), "08:05")
        self.assertEqual(validators.validate_time("18:30"), "18:30")
        self.assertEqual(validators.validate_time("00:00"), "00:00")
        self.assertEqual(validators.validate_time("23:59"), "23:59")
        for value in ("24:00", "12:60", "8-30", "1830", "12:5", ""):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_time(value)

    # Equipment / text -------------------------------------------------

    def test_equipment_splits_on_commas(self) -> None:
        self.assertEqual(
            validators.validate_equipment("تردمیل، دمبل, دوچرخه"),
            ["تردمیل", "دمبل", "دوچرخه"],
        )
        self.assertEqual(validators.validate_equipment("متد"), ["متد"])
        self.assertEqual(
            validators.validate_equipment("Dumbbell 5kg, Yoga Mat"),
            ["Dumbbell 5kg", "Yoga Mat"],
        )

    def test_equipment_requires_at_least_one_valid_item(self) -> None:
        for value in (
            "",
            "  ",
            "، ,",
            "تردمیل|دمبل",
            "a",
            "1234",
            "123, 456",
            "----",
            "___",
            "۱۲۳",
        ):
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validators.validate_equipment(value)

    def test_non_empty_text(self) -> None:
        self.assertEqual(validators.validate_non_empty_text("  حرکت سینه "), "حرکت سینه")
        with self.assertRaises(ValidationError):
            validators.validate_non_empty_text("   ")
        with self.assertRaises(ValidationError):
            validators.validate_non_empty_text("x" * 201)


if __name__ == "__main__":
    unittest.main()
