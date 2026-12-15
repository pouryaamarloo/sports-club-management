"""Start menu and login flows for the three roles."""
from __future__ import annotations

from app.exceptions import AuthenticationError, BackSignal
from app.models import ROLE_ADMIN, ROLE_COACH, ROLE_MEMBER
from app.services import Services
from app.ui import admin_panel, coach_panel, member_panel
from app.ui.common import (
    ask_choice,
    ask_text,
    show_error,
    show_header,
    show_message,
)

ROLE_TITLES = {
    ROLE_ADMIN: "ورود مدیر باشگاه",
    ROLE_COACH: "ورود مربی",
    ROLE_MEMBER: "ورود عضو باشگاه",
}


def run_start_menu(services: Services) -> None:
    while True:
        show_header("سامانه مدیریت باشگاه ورزشی")
        print("  1) ورود مدیر باشگاه")
        print("  2) ورود مربی")
        print("  3) ورود عضو باشگاه")
        print("  4) خروج")
        try:
            raw = input("انتخاب شما: ").strip()
        except EOFError:
            print()
            show_message("پایان ورودی؛ خروج از برنامه.")
            return
        if raw == "1":
            _login_and_open(services, ROLE_ADMIN)
        elif raw == "2":
            _login_and_open(services, ROLE_COACH)
        elif raw == "3":
            _login_and_open(services, ROLE_MEMBER)
        elif raw == "4":
            show_message("خداحافظ! روز خوبی داشته باشید.")
            return
        else:
            show_error("گزینهٔ نامعتبر است؛ لطفاً عددی بین ۱ تا ۴ وارد کنید.")


def _login_and_open(services: Services, role: str) -> None:
    while True:
        show_header(ROLE_TITLES[role])
        try:
            username = ask_text("نام کاربری")
            password = ask_text("رمز عبور")
        except BackSignal:
            return

        try:
            user = services.auth.login(username, password, role)
        except AuthenticationError as exc:
            show_error(str(exc))
            choice = ask_choice(
                "چه کاری انجام می‌دهید؟",
                [("1", "تلاش مجدد"), ("2", "بازگشت به منوی شروع")],
                allow_back=False,
            )
            if choice == "2":
                return
            continue

        try:
            if role == ROLE_ADMIN:
                admin_panel.run(services, user)
            elif role == ROLE_COACH:
                coach_panel.run(services, user)
            else:
                member_panel.run(services, user)
        finally:
            services.auth.logout()
        return
