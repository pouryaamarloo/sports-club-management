"""Authentication service: verifies credentials and active status."""
from __future__ import annotations

from app import audit
from app.exceptions import AuthenticationError
from app.models import Member, User
from app.storage import Database


class AuthService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def login(self, username: str, password: str, role: str) -> User:
        """Authenticate a user of the given role or raise AuthenticationError."""
        username = username.strip()
        user = self.db.find_user(username)
        if user is None or user.role != role or not user.verify_password(password):
            raise AuthenticationError("Invalid username or password.")
        if not user.active:
            raise AuthenticationError(
                "Your account is inactive. Please contact the club administrator."
            )
        audit.set_actor(user.username)
        return user

    @staticmethod
    def logout() -> None:
        audit.set_actor(None)

    def get_member(self, username: str) -> Member | None:
        return self.db.find_member(username)
