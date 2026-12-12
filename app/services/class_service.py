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
            raise NotFoundError(f"کلاسی با شناسه {class_id} یافت نشد.")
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
            raise NotFoundError(f"مربی‌ای با نام کاربری «{coach_username}» یافت نشد.")
        if not coach.active:
            raise ValidationError("مربی انتخاب‌شده فعال نیست و نمی‌تواند کلاس بگیرد.")
        return coach_username

    def _validate_hall(self, hall_id: int) -> int:
        try:
            hall_id_int = int(hall_id)
        except (TypeError, ValueError) as exc:
            raise ValidationError("شناسه سالن باید عدد باشد.") from exc
        hall = self.db.find_hall(hall_id_int)
        if hall is None:
            raise NotFoundError(f"سالنی با شناسه {hall_id} یافت نشد.")
        if not hall.active:
            raise ValidationError("سالن انتخاب‌شده غیرفعال است و قابل انتخاب نیست.")
        return hall.id

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    @log_action("ایجاد کلاس")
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
        title = validators.validate_title(title, "عنوان کلاس")
        sport = validators.validate_title(sport, "نوع ورزش")
        coach_username = self._validate_coach(coach_username)
        hall_id_int = self._validate_hall(hall_id)
        day = validators.validate_day(day)
        time = validators.validate_time(time)
        capacity_int = validators.validate_positive_int(capacity, "ظرفیت کلاس")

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

    @log_action("ویرایش کلاس")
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

        if title is not None:
            group_class.title = validators.validate_title(title, "عنوان کلاس")
        if sport is not None:
            group_class.sport = validators.validate_title(sport, "نوع ورزش")
        if coach_username is not None:
            group_class.coach_username = self._validate_coach(coach_username)
        if hall_id is not None:
            group_class.hall_id = self._validate_hall(hall_id)
        if day is not None:
            group_class.day = validators.validate_day(day)
        if time is not None:
            group_class.time = validators.validate_time(time)
        if capacity is not None:
            capacity_int = validators.validate_positive_int(capacity, "ظرفیت کلاس")
            active_count = self.active_registrations_count(group_class.id)
            if capacity_int < active_count:
                raise ValidationError(
                    f"ظرفیت جدید ({capacity_int}) کمتر از تعداد ثبت‌نام‌های فعال ({active_count}) است."
                )
            group_class.capacity = capacity_int

        self.db.save_classes()
        return group_class

    @log_action("تغییر وضعیت کلاس")
    def set_active(self, class_id: int, active: bool) -> GroupClass:
        group_class = self.get_class(class_id)
        group_class.active = bool(active)
        self.db.save_classes()
        return group_class
