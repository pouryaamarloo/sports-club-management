"""Reports for the admin panel: general summary and advanced analytics."""
from __future__ import annotations

from collections import Counter

from app.generators import (
    iter_active_classes,
    iter_active_coaches,
    iter_active_members,
)
from app.models import GroupClass
from app.storage import Database


class ReportService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # General report (required)
    # ------------------------------------------------------------------

    def active_members_count(self) -> int:
        return sum(1 for _ in iter_active_members(self.db.users))

    def active_coaches_count(self) -> int:
        return sum(1 for _ in iter_active_coaches(self.db.users))

    def active_classes_count(self) -> int:
        return sum(1 for _ in iter_active_classes(self.db.classes))

    def total_revenue(self) -> int:
        return sum(payment.amount for payment in self.db.payments)

    def summary(self) -> dict[str, int]:
        return {
            "active_members": self.active_members_count(),
            "active_coaches": self.active_coaches_count(),
            "active_classes": self.active_classes_count(),
            "total_revenue": self.total_revenue(),
        }

    # ------------------------------------------------------------------
    # Advanced reports (bonus)
    # ------------------------------------------------------------------

    def registrations_per_class(self) -> list[tuple[GroupClass, int, int]]:
        """Return ``(class, active_registrations, total_registrations)`` per class."""
        result: list[tuple[GroupClass, int, int]] = []
        for group_class in sorted(self.db.classes, key=lambda item: item.id):
            relevant = [
                registration
                for registration in self.db.registrations
                if registration.class_id == group_class.id
            ]
            active_count = sum(1 for registration in relevant if registration.active)
            result.append((group_class, active_count, len(relevant)))
        return result

    def revenue_by_plan(self) -> dict[str, int]:
        revenue: Counter[str] = Counter()
        for payment in self.db.payments:
            revenue[payment.plan_title] += payment.amount
        return dict(revenue)

    def most_popular_class(self) -> tuple[GroupClass | None, int]:
        """Class with the highest number of active registrations."""
        best_class: GroupClass | None = None
        best_count = 0
        for group_class in self.db.classes:
            count = sum(
                1
                for registration in self.db.registrations
                if registration.class_id == group_class.id and registration.active
            )
            if count > best_count:
                best_class = group_class
                best_count = count
        return best_class, best_count
