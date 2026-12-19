"""JSON / TXT persistence layer plus initial seed data.

The :class:`Database` class keeps the whole club state in memory, loads it
from ``data/`` at startup and writes every change back to disk. Writes are
atomic (temp file + ``os.replace``) so a crash cannot leave half-written
JSON files.
"""
from __future__ import annotations

import json
import os
import random
import tempfile
from datetime import date
from pathlib import Path
from typing import Any

from app.exceptions import StorageError
from app.models import (
    Admin,
    Coach,
    GroupClass,
    Hall,
    Member,
    Payment,
    Registration,
    TrainingProgram,
    Transaction,
    User,
    hash_password,
    user_from_dict,
)

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"

USERS_FILE = "users.json"
HALLS_FILE = "halls.json"
CLASSES_FILE = "classes.json"
REGISTRATIONS_FILE = "registrations.json"
PAYMENTS_FILE = "payments.json"
PROGRAMS_FILE = "programs.json"
TRANSACTIONS_FILE = "transactions.txt"
LOGS_FILE = "logs.txt"
MEMBERS_REPORT_FILE = "members_report.txt"


def _write_atomic(path: Path, content: str) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp_name = tempfile.mkstemp(
            dir=path.parent, prefix=path.name + ".", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(content)
            os.replace(temp_name, path)
        except BaseException:
            try:
                os.unlink(temp_name)
            except OSError:
                pass
            raise
    except OSError as exc:
        raise StorageError(f"Failed to save file '{path.name}': {exc}") from exc


class Database:
    """In-memory data collections backed by files in the ``data/`` directory."""

    def __init__(self, data_dir: Path | str | None = None, load: bool = True) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else DATA_DIR
        self.users: list[User] = []
        self.halls: list[Hall] = []
        self.classes: list[GroupClass] = []
        self.registrations: list[Registration] = []
        self.payments: list[Payment] = []
        self.programs: list[TrainingProgram] = []
        self.transactions: list[Transaction] = []
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if load:
            self.load_or_seed()

    # ------------------------------------------------------------------
    # File helpers
    # ------------------------------------------------------------------

    def path(self, filename: str) -> Path:
        return self.data_dir / filename

    def _read_json(self, filename: str, default: Any) -> Any:
        file_path = self.path(filename)
        if not file_path.exists():
            return default
        try:
            with file_path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, json.JSONDecodeError) as exc:
            raise StorageError(
                f"Could not read file '{filename}'; the file may be corrupted. ({exc})"
            ) from exc

    def _write_json(self, filename: str, payload: Any) -> None:
        content = json.dumps(payload, ensure_ascii=False, indent=2)
        _write_atomic(self.path(filename), content + "\n")

    # ------------------------------------------------------------------
    # Load / save
    # ------------------------------------------------------------------

    def load_or_seed(self) -> None:
        if not self.path(USERS_FILE).exists():
            self.seed_initial_data()
        else:
            self.load()

    def load(self) -> None:
        users_data = self._read_json(USERS_FILE, [])
        self.users = [user_from_dict(item) for item in users_data]
        self.halls = [
            Hall.from_dict(item) for item in self._read_json(HALLS_FILE, [])
        ]
        self.classes = [
            GroupClass.from_dict(item) for item in self._read_json(CLASSES_FILE, [])
        ]
        self.registrations = [
            Registration.from_dict(item)
            for item in self._read_json(REGISTRATIONS_FILE, [])
        ]
        self.payments = [
            Payment.from_dict(item) for item in self._read_json(PAYMENTS_FILE, [])
        ]
        self.programs = [
            TrainingProgram.from_dict(item)
            for item in self._read_json(PROGRAMS_FILE, [])
        ]
        self.transactions = self._read_transactions()

    def seed_initial_data(self) -> None:
        """Create the starter accounts, halls and classes on first run."""
        today = date.today().isoformat()
        self.users = [
            Admin(
                name="Club Admin",
                username="admin",
                password_hash=hash_password("Admin@123"),
                email="admin@club.ir",
                active=True,
                created_at=today,
            ),
            Coach(
                name="Ali Rezaei",
                username="coach1",
                password_hash=hash_password("Coach@123"),
                email="ali@club.ir",
                active=True,
                created_at=today,
            ),
            Coach(
                name="Sara Mohammadi",
                username="coach2",
                password_hash=hash_password("Coach@456"),
                email="sara@club.ir",
                active=True,
                created_at=today,
            ),
            Member(
                name="Reza Karimi",
                username="member1",
                password_hash=hash_password("Member@123"),
                email="reza@club.ir",
                active=True,
                created_at=today,
                wallet_balance=0,
            ),
            Member(
                name="Maryam Hosseini",
                username="member2",
                password_hash=hash_password("Member@456"),
                email="maryam@club.ir",
                active=True,
                created_at=today,
                wallet_balance=0,
            ),
        ]
        self.halls = [
            Hall(
                id=1,
                name="Gym Hall",
                capacity=20,
                equipment=["Treadmill", "Dumbbell", "Bicycle"],
                active=True,
            ),
            Hall(
                id=2,
                name="Yoga Hall",
                capacity=12,
                equipment=["Yoga Mat", "Yoga Ball", "Rope"],
                active=True,
            ),
        ]
        self.classes = [
            GroupClass(
                id=1,
                title="Morning Bodybuilding",
                sport="Bodybuilding",
                coach_username="coach1",
                hall_id=1,
                day="Saturday",
                time="08:00",
                capacity=10,
                active=True,
            ),
            GroupClass(
                id=2,
                title="Relaxing Yoga",
                sport="Yoga",
                coach_username="coach2",
                hall_id=2,
                day="Monday",
                time="18:00",
                capacity=8,
                active=True,
            ),
        ]
        self.registrations = []
        self.payments = []
        self.programs = []
        self.transactions = []
        self.save_all()

    def save_all(self) -> None:
        self.save_users()
        self.save_halls()
        self.save_classes()
        self.save_registrations()
        self.save_payments()
        self.save_programs()
        self.save_transactions()

    def save_users(self) -> None:
        self._write_json(USERS_FILE, [user.to_dict() for user in self.users])

    def save_halls(self) -> None:
        self._write_json(HALLS_FILE, [hall.to_dict() for hall in self.halls])

    def save_classes(self) -> None:
        self._write_json(CLASSES_FILE, [item.to_dict() for item in self.classes])

    def save_registrations(self) -> None:
        self._write_json(
            REGISTRATIONS_FILE, [item.to_dict() for item in self.registrations]
        )

    def save_payments(self) -> None:
        self._write_json(PAYMENTS_FILE, [item.to_dict() for item in self.payments])

    def save_programs(self) -> None:
        self._write_json(PROGRAMS_FILE, [item.to_dict() for item in self.programs])

    def save_transactions(self) -> None:
        lines = [
            "|".join(
                [
                    tx.tracking_code,
                    tx.username,
                    tx.kind,
                    str(tx.amount),
                    tx.date,
                    tx.description.replace("|", " ").replace("\n", " "),
                ]
            )
            for tx in self.transactions
        ]
        content = ("\n".join(lines) + "\n") if lines else ""
        _write_atomic(self.path(TRANSACTIONS_FILE), content)

    def _read_transactions(self) -> list[Transaction]:
        file_path = self.path(TRANSACTIONS_FILE)
        if not file_path.exists():
            return []
        try:
            raw = file_path.read_text(encoding="utf-8")
        except OSError as exc:
            raise StorageError(f"Could not read the transactions file: {exc}") from exc
        transactions: list[Transaction] = []
        for line in raw.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            if len(parts) < 6:
                continue  # tolerate manually edited/corrupt lines
            code, username, kind, amount, tx_date, description = parts[:6]
            try:
                amount_int = int(amount)
            except ValueError:
                continue
            transactions.append(
                Transaction(
                    tracking_code=code,
                    username=username,
                    kind=kind,
                    amount=amount_int,
                    date=tx_date,
                    description="|".join(parts[5:]),
                )
            )
        return transactions

    # ------------------------------------------------------------------
    # Lookup helpers
    # ------------------------------------------------------------------

    def find_user(self, username: str) -> User | None:
        for user in self.users:
            if user.username == username:
                return user
        return None

    def find_member(self, username: str) -> Member | None:
        user = self.find_user(username)
        return user if isinstance(user, Member) else None

    def find_hall(self, hall_id: int) -> Hall | None:
        for hall in self.halls:
            if hall.id == hall_id:
                return hall
        return None

    def find_class(self, class_id: int) -> GroupClass | None:
        for group_class in self.classes:
            if group_class.id == class_id:
                return group_class
        return None

    def find_program(
        self, class_id: int, member_username: str
    ) -> TrainingProgram | None:
        for program in self.programs:
            if (
                program.class_id == class_id
                and program.member_username == member_username
            ):
                return program
        return None

    # ------------------------------------------------------------------
    # ID / tracking code generation
    # ------------------------------------------------------------------

    @staticmethod
    def next_id(items: list[Any]) -> int:
        return max((int(getattr(item, "id", 0)) for item in items), default=0) + 1

    def tracking_exists(self, code: str) -> bool:
        if any(payment.tracking_code == code for payment in self.payments):
            return True
        if any(reg.tracking_code == code for reg in self.registrations):
            return True
        if any(tx.tracking_code == code for tx in self.transactions):
            return True
        return False

    def generate_tracking_code(self) -> str:
        """Generate a unique 12-digit numeric tracking code."""
        while True:
            code = str(random.randint(10**11, 10**12 - 1))
            if not self.tracking_exists(code):
                return code
