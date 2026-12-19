"""Domain models for the Sports Club Management System.

Every persistent entity has ``to_dict`` / ``from_dict`` helpers so that the
storage layer can serialize it to JSON without knowing its internals.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any, ClassVar

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

ROLE_ADMIN = "admin"
ROLE_COACH = "coach"
ROLE_MEMBER = "member"

ROLE_LABELS: dict[str, str] = {
    ROLE_ADMIN: "Admin",
    ROLE_COACH: "Coach",
    ROLE_MEMBER: "Member",
}

WEEK_DAYS: list[str] = [
    "Saturday",
    "Sunday",
    "Monday",
    "Tuesday",
    "Wednesday",
    "Thursday",
    "Friday",
]

SPORT_TYPES: list[str] = ["Bodybuilding", "Yoga", "Fitness", "CrossFit"]

# Subscription plans: key -> metadata. Prices are in Toman.
SUBSCRIPTION_PLANS: dict[str, dict[str, Any]] = {
    "1": {"key": "1", "title": "1-Month", "days": 30, "price": 500_000},
    "3": {"key": "3", "title": "3-Month", "days": 90, "price": 1_350_000},
    "6": {"key": "6", "title": "6-Month", "days": 180, "price": 2_400_000},
}

SUB_PAYMENT_WALLET = "wallet"
SUB_PAYMENT_ADMIN = "admin"
SUB_PAYMENT_LABELS: dict[str, str] = {
    SUB_PAYMENT_WALLET: "Wallet",
    SUB_PAYMENT_ADMIN: "Registered by Admin",
}

TX_CHARGE = "charge"
TX_PAYMENT = "payment"
TX_KIND_LABELS: dict[str, str] = {
    TX_CHARGE: "Wallet Charge",
    TX_PAYMENT: "Subscription Payment",
}


def hash_password(raw_password: str) -> str:
    """Return the SHA-256 hex digest of a plain-text password."""
    return hashlib.sha256(raw_password.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


@dataclass
class User:
    """Base class for every account in the system."""

    name: str
    username: str
    password_hash: str
    email: str
    active: bool = True
    created_at: str = ""
    role: ClassVar[str] = ""

    def verify_password(self, raw_password: str) -> bool:
        return self.password_hash == hash_password(raw_password)

    @property
    def role_label(self) -> str:
        return ROLE_LABELS.get(self.role, self.role)

    @property
    def status_label(self) -> str:
        return "Active" if self.active else "Inactive"

    def to_dict(self) -> dict[str, Any]:
        return {
            "role": self.role,
            "name": self.name,
            "username": self.username,
            "password_hash": self.password_hash,
            "email": self.email,
            "active": self.active,
            "created_at": self.created_at,
        }


@dataclass
class Admin(User):
    role: ClassVar[str] = ROLE_ADMIN


@dataclass
class Coach(User):
    role: ClassVar[str] = ROLE_COACH


@dataclass
class Member(User):
    wallet_balance: int = 0
    role: ClassVar[str] = ROLE_MEMBER

    def to_dict(self) -> dict[str, Any]:
        data = super().to_dict()
        data["wallet_balance"] = self.wallet_balance
        return data


USER_CLASSES: dict[str, type[User]] = {
    ROLE_ADMIN: Admin,
    ROLE_COACH: Coach,
    ROLE_MEMBER: Member,
}


def user_from_dict(data: dict[str, Any]) -> User:
    """Build the appropriate User subclass from a JSON dictionary."""
    role = data.get("role", "")
    cls = USER_CLASSES.get(role, User)
    common: dict[str, Any] = {
        "name": data.get("name", ""),
        "username": data.get("username", ""),
        "password_hash": data.get("password_hash", ""),
        "email": data.get("email", ""),
        "active": bool(data.get("active", True)),
        "created_at": data.get("created_at", ""),
    }
    if cls is Member:
        return Member(**common, wallet_balance=int(data.get("wallet_balance", 0)))
    if cls is User:
        return User(**common)
    return cls(**common)


# ---------------------------------------------------------------------------
# Halls
# ---------------------------------------------------------------------------


@dataclass
class Hall:
    id: int
    name: str
    capacity: int
    equipment: list[str] = field(default_factory=list)
    active: bool = True

    @property
    def status_label(self) -> str:
        return "Active" if self.active else "Inactive"

    @property
    def equipment_label(self) -> str:
        return ", ".join(self.equipment) if self.equipment else "-"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "capacity": self.capacity,
            "equipment": list(self.equipment),
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Hall":
        return cls(
            id=int(data.get("id", 0)),
            name=str(data.get("name", "")),
            capacity=int(data.get("capacity", 0)),
            equipment=[str(item) for item in data.get("equipment", [])],
            active=bool(data.get("active", True)),
        )


# ---------------------------------------------------------------------------
# Group classes
# ---------------------------------------------------------------------------


@dataclass
class GroupClass:
    id: int
    title: str
    sport: str
    coach_username: str
    hall_id: int
    day: str
    time: str
    capacity: int
    active: bool = True

    @property
    def status_label(self) -> str:
        return "Active" if self.active else "Inactive"

    @property
    def schedule_label(self) -> str:
        return f"{self.day} at {self.time}"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "sport": self.sport,
            "coach_username": self.coach_username,
            "hall_id": self.hall_id,
            "day": self.day,
            "time": self.time,
            "capacity": self.capacity,
            "active": self.active,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GroupClass":
        return cls(
            id=int(data.get("id", 0)),
            title=str(data.get("title", "")),
            sport=str(data.get("sport", "")),
            coach_username=str(data.get("coach_username", "")),
            hall_id=int(data.get("hall_id", 0)),
            day=str(data.get("day", "")),
            time=str(data.get("time", "")),
            capacity=int(data.get("capacity", 0)),
            active=bool(data.get("active", True)),
        )


# ---------------------------------------------------------------------------
# Registrations
# ---------------------------------------------------------------------------


@dataclass
class Registration:
    id: int
    class_id: int
    member_username: str
    registered_at: str
    active: bool = True
    tracking_code: str = ""

    @property
    def status_label(self) -> str:
        return "Active" if self.active else "Cancelled"

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "class_id": self.class_id,
            "member_username": self.member_username,
            "registered_at": self.registered_at,
            "active": self.active,
            "tracking_code": self.tracking_code,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Registration":
        return cls(
            id=int(data.get("id", 0)),
            class_id=int(data.get("class_id", 0)),
            member_username=str(data.get("member_username", "")),
            registered_at=str(data.get("registered_at", "")),
            active=bool(data.get("active", True)),
            tracking_code=str(data.get("tracking_code", "")),
        )


# ---------------------------------------------------------------------------
# Subscription payments
# ---------------------------------------------------------------------------


@dataclass
class Payment:
    """A subscription payment record (created from wallet or by the admin)."""

    id: int
    member_username: str
    plan_key: str
    plan_title: str
    amount: int
    payment_date: str
    start_date: str
    end_date: str
    tracking_code: str
    source: str = SUB_PAYMENT_WALLET

    @property
    def source_label(self) -> str:
        return SUB_PAYMENT_LABELS.get(self.source, self.source)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "member_username": self.member_username,
            "plan_key": self.plan_key,
            "plan_title": self.plan_title,
            "amount": self.amount,
            "payment_date": self.payment_date,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "tracking_code": self.tracking_code,
            "source": self.source,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Payment":
        return cls(
            id=int(data.get("id", 0)),
            member_username=str(data.get("member_username", "")),
            plan_key=str(data.get("plan_key", "1")),
            plan_title=str(data.get("plan_title", "")),
            amount=int(data.get("amount", 0)),
            payment_date=str(data.get("payment_date", "")),
            start_date=str(data.get("start_date", "")),
            end_date=str(data.get("end_date", "")),
            tracking_code=str(data.get("tracking_code", "")),
            source=str(data.get("source", SUB_PAYMENT_WALLET)),
        )


# ---------------------------------------------------------------------------
# Training programs
# ---------------------------------------------------------------------------


@dataclass
class Exercise:
    name: str
    sets: int
    reps: int
    rest_seconds: int
    description: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "sets": self.sets,
            "reps": self.reps,
            "rest_seconds": self.rest_seconds,
            "description": self.description,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Exercise":
        return cls(
            name=str(data.get("name", "")),
            sets=int(data.get("sets", 0)),
            reps=int(data.get("reps", 0)),
            rest_seconds=int(data.get("rest_seconds", 0)),
            description=str(data.get("description", "")),
        )


@dataclass
class TrainingProgram:
    class_id: int
    member_username: str
    exercises: list[Exercise] = field(default_factory=list)
    updated_at: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "class_id": self.class_id,
            "member_username": self.member_username,
            "exercises": [exercise.to_dict() for exercise in self.exercises],
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "TrainingProgram":
        return cls(
            class_id=int(data.get("class_id", 0)),
            member_username=str(data.get("member_username", "")),
            exercises=[
                Exercise.from_dict(item) for item in data.get("exercises", [])
            ],
            updated_at=str(data.get("updated_at", "")),
        )


# ---------------------------------------------------------------------------
# Wallet transactions
# ---------------------------------------------------------------------------


@dataclass
class Transaction:
    tracking_code: str
    username: str
    kind: str
    amount: int
    date: str
    description: str = ""

    @property
    def kind_label(self) -> str:
        return TX_KIND_LABELS.get(self.kind, self.kind)
