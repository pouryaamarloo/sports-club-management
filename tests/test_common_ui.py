"""Tests for shared console UI helpers."""
from __future__ import annotations

import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from app.exceptions import BackSignal, ValidationError
from app.ui import common
from app.ui.member_panel import _validate_card_number


class CommonUiTests(unittest.TestCase):
    def test_read_line_returns_trimmed_value(self) -> None:
        with patch("builtins.input", return_value="  hello  "):
            self.assertEqual(common.read_line("نام"), "hello")

    def test_read_line_zero_signals_back(self) -> None:
        with patch("builtins.input", return_value="0"):
            with self.assertRaises(BackSignal):
                common.read_line("نام")
        with patch("builtins.input", return_value="0"):
            self.assertEqual(common.read_line("نام", allow_back=False), "0")

    def test_ask_int_reprompts_until_valid(self) -> None:
        answers = iter(["abc", "-1", "4"])
        output = io.StringIO()
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(output):
                value = common.ask_int("تعداد", allow_zero=False)
        self.assertEqual(value, 4)
        self.assertIn("عدد صحیح", output.getvalue())

    def test_ask_int_rejects_out_of_range_and_zero(self) -> None:
        answers = iter(["13", "12"])
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    common.ask_int("ماه", min_value=1, max_value=12), 12
                )

    def test_ask_int_back_on_zero(self) -> None:
        with patch("builtins.input", return_value="0"):
            with self.assertRaises(BackSignal):
                common.ask_int("مقدار")

    def test_ask_int_default_zero_on_empty(self) -> None:
        with patch("builtins.input", return_value=""):
            self.assertEqual(common.ask_int("استراحت", allow_zero=True, default_zero=True), 0)

    def test_ask_yes_no_accepts_persian_and_english(self) -> None:
        for answer, expected in (("y", True), ("بله", True), ("n", False), ("خیر", False)):
            with self.subTest(answer=answer):
                with patch("builtins.input", return_value=answer):
                    self.assertEqual(common.ask_yes_no("ادامه؟"), expected)

    def test_ask_yes_no_reprompts_and_uses_default(self) -> None:
        answers = iter(["maybe", ""])
        output = io.StringIO()
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(output):
                self.assertTrue(common.ask_yes_no("ادامه؟", default=True))
        self.assertIn("y یا n", output.getvalue())

    def test_ask_choice_returns_selected_key(self) -> None:
        answers = iter(["9", "2"])
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(io.StringIO()):
                result = common.ask_choice("انتخاب", [("1", "الف"), ("2", "ب")])
        self.assertEqual(result, "2")

    def test_ask_text_validates_and_back_works(self) -> None:
        def only_letters(value: str) -> str:
            if not value.isalpha():
                raise ValidationError("فقط حروف")
            return value

        answers = iter(["bad value", "good"])
        output = io.StringIO()
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(output):
                result = common.ask_text("نام", validator=only_letters)
        self.assertEqual(result, "good")
        self.assertIn("فقط حروف", output.getvalue())

        with patch("builtins.input", return_value="0"):
            with self.assertRaises(BackSignal):
                common.ask_text("نام")

    def test_ask_text_allow_empty(self) -> None:
        with patch("builtins.input", return_value=""):
            self.assertEqual(common.ask_text("توضیح", allow_empty=True), "")

    def test_ask_amount_default_and_validation(self) -> None:
        with patch("builtins.input", return_value=""):
            self.assertEqual(common.ask_amount("مبلغ", default=500_000), 500_000)
        answers = iter(["abc", "000", "1200"])
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(common.ask_amount("مبلغ"), 1200)

    def test_ask_optional_int_keeps_current_on_empty(self) -> None:
        with patch("builtins.input", return_value=""):
            self.assertIsNone(common.ask_optional_int("ست", 3))
        answers = iter(["0", "7"])
        with patch("builtins.input", side_effect=lambda prompt="": next(answers)):
            with redirect_stdout(io.StringIO()):
                self.assertEqual(
                    common.ask_optional_int("ست", 3, allow_back=False), 7
                )

    def test_print_table_renders_headers_and_rows(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            common.print_table(["نام", "سن"], [["علی", 30], ["سارا", 25]])
        text = output.getvalue()
        self.assertIn("نام", text)
        self.assertIn("علی", text)
        self.assertIn("سارا", text)
        self.assertIn("|", text)
        self.assertIn("+", text)

    def test_print_table_empty_shows_message(self) -> None:
        output = io.StringIO()
        with redirect_stdout(output):
            common.print_table(["نام"], [])
        self.assertIn("موردی برای نمایش وجود ندارد", output.getvalue())

    def test_run_flow_handles_back_and_domain_errors(self) -> None:
        def back_flow() -> None:
            raise BackSignal()

        def error_flow() -> None:
            raise ValidationError("خطای آزمایشی")

        output = io.StringIO()
        with redirect_stdout(output):
            common.run_flow(back_flow)
            common.run_flow(error_flow)
        text = output.getvalue()
        self.assertIn("عملیات لغو شد", text)
        self.assertIn("خطای آزمایشی", text)

    def test_validate_card_number(self) -> None:
        self.assertEqual(
            _validate_card_number("1234 5678-9012 3456"), "1234567890123456"
        )
        with self.assertRaises(ValidationError):
            _validate_card_number("1234")


if __name__ == "__main__":
    unittest.main()
