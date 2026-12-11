"""Generator-based helpers for iterating and filtering club data (bonus).

Generators are lazy: they yield items one by one and do not build intermediate
lists, which keeps the code concise and memory friendly.
"""
from __future__ import annotations

from typing import Callable, Iterable, Iterator, TypeVar

from app.models import (
    ROLE_COACH,
    GroupClass,
    Member,
    Registration,
    Transaction,
    User,
)

T = TypeVar("T")


def filter_records(items: Iterable[T], predicate: Callable[[T], bool]) -> Iterator[T]:
    """Yield only the items for which ``predicate`` is true."""
    for item in items:
        if predicate(item):
            yield item


def iter_active_members(users: Iterable[User]) -> Iterator[Member]:
    for user in users:
        if isinstance(user, Member) and user.active:
            yield user


def iter_all_members(users: Iterable[User]) -> Iterator[Member]:
    for user in users:
        if isinstance(user, Member):
            yield user


def iter_active_coaches(users: Iterable[User]) -> Iterator[User]:
    for user in users:
        if user.role == ROLE_COACH and user.active:
            yield user


def iter_all_coaches(users: Iterable[User]) -> Iterator[User]:
    for user in users:
        if user.role == ROLE_COACH:
            yield user


def iter_coach_classes(
    classes: Iterable[GroupClass], coach_username: str
) -> Iterator[GroupClass]:
    for group_class in classes:
        if group_class.coach_username == coach_username:
            yield group_class


def iter_active_classes(classes: Iterable[GroupClass]) -> Iterator[GroupClass]:
    for group_class in classes:
        if group_class.active:
            yield group_class


def iter_class_members(
    users: Iterable[User],
    registrations: Iterable[Registration],
    class_id: int,
) -> Iterator[Member]:
    """Yield members that have an active registration in the given class."""
    active_usernames = {
        registration.member_username
        for registration in registrations
        if registration.class_id == class_id and registration.active
    }
    for user in users:
        if isinstance(user, Member) and user.username in active_usernames:
            yield user


def iter_member_transactions(
    transactions: Iterable[Transaction], username: str
) -> Iterator[Transaction]:
    for transaction in transactions:
        if transaction.username == username:
            yield transaction
