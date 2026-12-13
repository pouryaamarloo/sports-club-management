"""Class registrations: register, cancel (soft) and queries."""
from __future__ import annotations

from datetime import date

from app.decorators import log_action
from app.exceptions import DuplicateError, NotFoundError, ValidationError
from app.models import Registration
from app.services.subscription_service import STATUS_ACTIVE, SubscriptionService
from app.storage import Database


class RegistrationService:
    def __init__(
        self, db: Database, subscription_service: SubscriptionService | None = None
    ) -> None:
        self.db = db
        self.subscriptions = subscription_service or SubscriptionService(db)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def member_registrations(
        self, member_username: str, active_only: bool = False
    ) -> list[Registration]:
        records = [
            registration
            for registration in self.db.registrations
            if registration.member_username == member_username
            and (registration.active or not active_only)
        ]
        return sorted(records, key=lambda registration: registration.id)

    def active_registration_for(
        self, member_username: str, class_id: int
    ) -> Registration | None:
        for registration in self.db.registrations:
            if (
                registration.member_username == member_username
                and registration.class_id == int(class_id)
                and registration.active
            ):
                return registration
        return None

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    @log_action("ثبت‌نام در کلاس")
    def register(
        self, member_username: str, class_id: int, today: date | None = None
    ) -> Registration:
        member = self.db.find_member(member_username)
        if member is None:
            raise NotFoundError("عضو یافت نشد.")
        group_class = self.db.find_class(int(class_id))
        if group_class is None:
            raise NotFoundError(f"کلاسی با شناسه {class_id} یافت نشد.")

        status_key, _, _ = self.subscriptions.get_status(member_username, today=today)
        if status_key != STATUS_ACTIVE:
            raise ValidationError(
                "برای ثبت‌نام در کلاس باید اشتراک فعال داشته باشید."
            )
        if not group_class.active:
            raise ValidationError("این کلاس غیرفعال است و امکان ثبت‌نام ندارد.")

        active_registrations = [
            registration
            for registration in self.db.registrations
            if registration.class_id == group_class.id and registration.active
        ]
        if len(active_registrations) >= group_class.capacity:
            raise ValidationError("ظرفیت این کلاس تکمیل شده است.")
        if any(
            registration.member_username == member_username
            for registration in active_registrations
        ):
            raise DuplicateError("شما قبلاً در این کلاس ثبت‌نام کرده‌اید.")

        today = today or date.today()
        registration = Registration(
            id=self.db.next_id(self.db.registrations),
            class_id=group_class.id,
            member_username=member_username,
            registered_at=today.isoformat(),
            active=True,
            tracking_code=self.db.generate_tracking_code(),
        )
        self.db.registrations.append(registration)
        self.db.save_registrations()
        return registration

    @log_action("انصراف از کلاس")
    def cancel(self, member_username: str, class_id: int) -> Registration:
        registration = self.active_registration_for(member_username, class_id)
        if registration is None:
            raise NotFoundError("ثبت‌نام فعالی برای این کلاس پیدا نشد.")
        # History is kept; only the status becomes inactive.
        registration.active = False
        self.db.save_registrations()
        return registration
