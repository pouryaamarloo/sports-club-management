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
    ROLE_ADMIN: "Admin Login",
    ROLE_COACH: "Coach Login",
    ROLE_MEMBER: "Member Login",
}


def run_start_menu(services: Services) -> None:
    while True:
        show_header("Sports Club Management System")
        print("  1) Admin Login")
        print("  2) Coach Login")
        print("  3) Member Login")
        print("  4) Exit")
        try:
            raw = input("Your choice: ").strip()
        except EOFError:
            print()
            show_message("End of input; exiting the program.")
            return
        if raw == "1":
            _login_and_open(services, ROLE_ADMIN)
        elif raw == "2":
            _login_and_open(services, ROLE_COACH)
        elif raw == "3":
            _login_and_open(services, ROLE_MEMBER)
        elif raw == "4":
            show_message("Goodbye! Have a great day.")
            return
        else:
            show_error("Invalid option; please enter a number between 1 and 4.")


def _login_and_open(services: Services, role: str) -> None:
    while True:
        show_header(ROLE_TITLES[role])
        try:
            username = ask_text("Username")
            password = ask_text("Password")
        except BackSignal:
            return

        try:
            user = services.auth.login(username, password, role)
        except AuthenticationError as exc:
            show_error(str(exc))
            choice = ask_choice(
                "What would you like to do?",
                [("1", "Try again"), ("2", "Back to start menu")],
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
