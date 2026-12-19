"""Admin user management: add, edit, activate/deactivate and list users."""
from __future__ import annotations

from datetime import date
from pathlib import Path

from app import validators
from app.decorators import log_action
from app.exceptions import DuplicateError, NotFoundError, ValidationError
from app.generators import iter_all_coaches, iter_all_members
from app.models import (
    ROLE_ADMIN,
    ROLE_COACH,
    ROLE_MEMBER,
    Coach,
    Member,
    User,
    hash_password,
)
from app.storage import MEMBERS_REPORT_FILE, Database

ROLE_ORDER = {ROLE_ADMIN: 0, ROLE_COACH: 1, ROLE_MEMBER: 2}


class UserService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------

    def get_user(self, username: str) -> User:
        user = self.db.find_user(username.strip())
        if user is None:
            raise NotFoundError(f"User with username '{username}' not found.")
        return user

    def list_users(self) -> list[User]:
        return sorted(
            self.db.users, key=lambda user: (ROLE_ORDER.get(user.role, 3), user.username)
        )

    def _ensure_unique_username(self, username: str) -> None:
        if self.db.find_user(username) is not None:
            raise DuplicateError(f"Username '{username}' is already taken.")

    def _ensure_manageable(self, user: User) -> None:
        if user.role == ROLE_ADMIN:
            raise ValidationError("The admin account cannot be changed from this section.")

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    @log_action("Add User")
    def add_user(
        self,
        role: str,
        name: str,
        username: str,
        password: str,
        email: str,
        active: bool = True,
    ) -> User:
        if role not in (ROLE_COACH, ROLE_MEMBER):
            raise ValidationError("User role must be 'Coach' or 'Member'.")
        name = validators.validate_name(name)
        username = validators.validate_username(username)
        password = validators.validate_password(password)
        email = validators.validate_email(email)
        self._ensure_unique_username(username)

        created_at = date.today().isoformat()
        password_hash = hash_password(password)
        if role == ROLE_COACH:
            user: User = Coach(
                name=name,
                username=username,
                password_hash=password_hash,
                email=email,
                active=bool(active),
                created_at=created_at,
            )
        else:
            user = Member(
                name=name,
                username=username,
                password_hash=password_hash,
                email=email,
                active=bool(active),
                created_at=created_at,
                wallet_balance=0,
            )
        self.db.users.append(user)
        self.db.save_users()
        return user

    @log_action("Edit User")
    def edit_user(
        self,
        username: str,
        *,
        name: str | None = None,
        password: str | None = None,
        email: str | None = None,
        active: bool | None = None,
    ) -> User:
        user = self.get_user(username)
        self._ensure_manageable(user)

        # Validate every field before changing the in-memory object so that a
        # failed edit can never leave a half-updated user behind.
        new_name = validators.validate_name(name) if name is not None else None
        new_hash = (
            hash_password(validators.validate_password(password))
            if password is not None
            else None
        )
        new_email = validators.validate_email(email) if email is not None else None

        if new_name is not None:
            user.name = new_name
        if new_hash is not None:
            user.password_hash = new_hash
        if new_email is not None:
            user.email = new_email
        if active is not None:
            user.active = bool(active)

        self.db.save_users()
        return user

    @log_action("Toggle User Status")
    def set_active(self, username: str, active: bool) -> User:
        user = self.get_user(username)
        self._ensure_manageable(user)
        user.active = bool(active)
        self.db.save_users()
        return user

    # ------------------------------------------------------------------
    # Bonus: export a txt file with every member and coach
    # ------------------------------------------------------------------

    def export_members_report(self) -> tuple[Path, str]:
        """Write ``data/members_report.txt`` with every user of the club.

        The file is the bonus "members filter": all members and coaches
        (plus the admin account) with their role, contact info, status and
        wallet balance.
        """
        lines: list[str] = [
            "Club Users Report (Members, Coaches, and Admin)",
            f"Generated on: {date.today().isoformat()}",
            "",
            "Role | Name | Username | Email | Account Status | Wallet Balance",
            "-" * 80,
        ]
        for coach in iter_all_coaches(self.db.users):
            lines.append(
                f"{coach.role_label} | {coach.name} | {coach.username} | "
                f"{coach.email} | {coach.status_label} | -"
            )
        for member in iter_all_members(self.db.users):
            lines.append(
                f"{member.role_label} | {member.name} | {member.username} | "
                f"{member.email} | {member.status_label} | {member.wallet_balance:,} Toman"
            )
        for user in self.db.users:
            if user.role == ROLE_ADMIN:
                lines.append(
                    f"{user.role_label} | {user.name} | {user.username} | "
                    f"{user.email} | {user.status_label} | -"
                )
        content = "\n".join(lines) + "\n"
        path = self.db.path(MEMBERS_REPORT_FILE)
        try:
            path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise ValidationError(f"Could not write the report file: {exc}") from exc
        return path, content
