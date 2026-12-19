"""Admin group-class management: create, edit, activate/deactivate, list."""
from __future__ import annotations

from app import validators
from app.decorators import log_action
from app.exceptions import NotFoundError, ValidationError
from app.models import ROLE_COACH, GroupClass
from app.storage import Database


class ClassService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def list_classes(self) -> list[GroupClass]:
        return sorted(self.db.classes, key=lambda item: item.id)

    def get_class(self, class_id: int) -> GroupClass:
        group_class = self.db.find_class(int(class_id))
        if group_class is None:
            raise NotFoundError(f"Class with ID {class_id} not found.")
        return group_class

    def active_registrations_count(self, class_id: int) -> int:
        return sum(
            1
            for registration in self.db.registrations
            if registration.class_id == class_id and registration.active
        )

    def remaining_capacity(self, group_class: GroupClass) -> int:
        active_count = self.active_registrations_count(group_class.id)
        return max(group_class.capacity - active_count, 0)

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    def _validate_coach(self, coach_username: str) -> str:
        coach_username = coach_username.strip()
        coach = self.db.find_user(coach_username)
        if coach is None or coach.role != ROLE_COACH:
            raise NotFoundError(f"Coach with username '{coach_username}' not found.")
        if not coach.active:
            raise ValidationError("The selected coach is inactive and cannot take classes.")
        return coach_username

    def _validate_hall(self, hall_id: int) -> int:
        try:
            hall_id_int = int(hall_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError("Hall ID must be a number.") from exc
        hall = self.db.find_hall(hall_id_int)
        if hall is None:
            raise NotFoundError(f"Hall with ID {hall_id} not found.")
        if not hall.active:
            raise ValidationError("The selected hall is inactive and cannot be selected.")
        return hall.id

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    @log_action("Create Class")
    def create_class(
        self,
        title: str,
        sport: str,
        coach_username: str,
        hall_id: int,
        day: str,
        time: str,
        capacity: str | int,
    ) -> GroupClass:
        title = validators.validate_title(title, "Class title")
        sport = validators.validate_title(sport, "Sport type")
        coach_username = self._validate_coach(coach_username)
        hall_id_int = self._validate_hall(hall_id)
        day = validators.validate_day(day)
        time = validators.validate_time(time)
        capacity_int = validators.validate_positive_int(capacity, "Class capacity")

        group_class = GroupClass(
            id=self.db.next_id(self.db.classes),
            title=title,
            sport=sport,
            coach_username=coach_username,
            hall_id=hall_id_int,
            day=day,
            time=time,
            capacity=capacity_int,
            active=True,
        )
        self.db.classes.append(group_class)
        self.db.save_classes()
        return group_class

    @log_action("Edit Class")
    def edit_class(
        self,
        class_id: int,
        *,
        title: str | None = None,
        sport: str | None = None,
        coach_username: str | None = None,
        hall_id: int | None = None,
        day: str | None = None,
        time: str | None = None,
        capacity: str | int | None = None,
    ) -> GroupClass:
        group_class = self.get_class(class_id)

        # Validate all new values first; apply only if every one is valid.
        new_title = (
            validators.validate_title(title, "Class title") if title is not None else None
        )
        new_sport = (
            validators.validate_title(sport, "Sport type") if sport is not None else None
        )
        new_coach = (
            self._validate_coach(coach_username) if coach_username is not None else None
        )
        new_hall = self._validate_hall(hall_id) if hall_id is not None else None
        new_day = validators.validate_day(day) if day is not None else None
        new_time = validators.validate_time(time) if time is not None else None
        new_capacity: int | None = None
        if capacity is not None:
            new_capacity = validators.validate_positive_int(capacity, "Class capacity")
            active_count = self.active_registrations_count(group_class.id)
            if new_capacity < active_count:
                raise ValidationError(
                    f"New capacity ({new_capacity}) is less than the number of active "
                    f"registrations ({active_count})."
                )

        if new_title is not None:
            group_class.title = new_title
        if new_sport is not None:
            group_class.sport = new_sport
        if new_coach is not None:
            group_class.coach_username = new_coach
        if new_hall is not None:
            group_class.hall_id = new_hall
        if new_day is not None:
            group_class.day = new_day
        if new_time is not None:
            group_class.time = new_time
        if new_capacity is not None:
            group_class.capacity = new_capacity

        self.db.save_classes()
        return group_class

    @log_action("Toggle Class Status")
    def set_active(self, class_id: int, active: bool) -> GroupClass:
        group_class = self.get_class(class_id)
        group_class.active = bool(active)
        self.db.save_classes()
        return group_class
