"""Tests for auth, user, hall, class, subscription and registration services."""
from __future__ import annotations

import unittest
from datetime import date

from app import audit
from app.exceptions import (
    AuthenticationError,
    DuplicateError,
    InsufficientBalanceError,
    NotFoundError,
    ValidationError,
)
from app.models import ROLE_ADMIN, ROLE_COACH, ROLE_MEMBER
from app.storage import MEMBERS_REPORT_FILE, TRANSACTIONS_FILE, Database
from tests.helpers import ServiceTestCase


class AuthServiceTests(ServiceTestCase):
    def test_login_success_and_audit_actor(self) -> None:
        user = self.services.auth.login("admin", "Admin@123", ROLE_ADMIN)
        self.assertEqual(user.role, ROLE_ADMIN)
        self.assertEqual(audit.get_actor(), "admin")
        self.services.auth.logout()
        self.assertEqual(audit.get_actor(), "-")

    def test_login_rejects_wrong_password_unknown_user_and_wrong_role(self) -> None:
        with self.assertRaises(AuthenticationError):
            self.services.auth.login("admin", "wrong@1", ROLE_ADMIN)
        with self.assertRaises(AuthenticationError):
            self.services.auth.login("nobody", "Admin@123", ROLE_ADMIN)
        with self.assertRaises(AuthenticationError):
            self.services.auth.login("coach1", "Coach@123", ROLE_MEMBER)
        # A member cannot log in through the admin/coach menu.
        with self.assertRaises(AuthenticationError):
            self.services.auth.login("member1", "Member@123", ROLE_COACH)

    def test_inactive_account_cannot_login(self) -> None:
        self.services.users.set_active("member1", False)
        with self.assertRaises(AuthenticationError):
            self.services.auth.login("member1", "Member@123", ROLE_MEMBER)
        # Data must not be deleted when deactivating.
        member = self.db.find_member("member1")
        self.assertIsNotNone(member)
        assert member is not None
        self.assertFalse(member.active)

    def test_member_login_success(self) -> None:
        user = self.services.auth.login("member1", "Member@123", ROLE_MEMBER)
        self.assertEqual(user.username, "member1")


class UserServiceTests(ServiceTestCase):
    def test_add_coach_and_member(self) -> None:
        coach = self.services.users.add_user(
            ROLE_COACH, "Mohammad Nouri", "coach3", "Coach@789", "mohammad@club.ir"
        )
        member = self.services.users.add_user(
            ROLE_MEMBER, "Negar Ahmadi", "member3", "Member@789", "negar@club.ir"
        )
        self.assertEqual(coach.role, ROLE_COACH)
        self.assertEqual(member.role, ROLE_MEMBER)
        self.assertEqual(getattr(member, "wallet_balance"), 0)
        # Password is stored hashed, not in plain text.
        self.assertNotEqual(member.password_hash, "Member@789")
        self.assertTrue(member.verify_password("Member@789"))
        # New accounts can log in.
        self.services.auth.login("coach3", "Coach@789", ROLE_COACH)

    def test_add_user_validates_fields(self) -> None:
        bad_payloads = [
            ("Mohammad", "bad username", "Test@123", "m@club.ir"),
            ("Mohammad", "user1", "weakpass", "m@club.ir"),
            ("Mohammad", "user1", "Test@123", "m@club"),
            ("M", "user1", "Test@123", "m@club.ir"),
        ]
        for name, username, password, email in bad_payloads:
            with self.subTest(username=username):
                with self.assertRaises(ValidationError):
                    self.services.users.add_user(
                        ROLE_MEMBER, name, username, password, email
                    )
        self.assertIsNone(self.db.find_user("user1"))

    def test_username_must_be_unique(self) -> None:
        with self.assertRaises(DuplicateError):
            self.services.users.add_user(
                ROLE_MEMBER, "Reza Other", "member1", "Test@123", "r2@club.ir"
            )
        with self.assertRaises(DuplicateError):
            self.services.users.add_user(
                ROLE_COACH, "Other Coach", "coach1", "Test@123", "c2@club.ir"
            )

    def test_admin_role_cannot_be_created(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.users.add_user(
                ROLE_ADMIN, "Second Admin", "admin2", "Test@123", "a2@club.ir"
            )

    def test_edit_user_updates_fields(self) -> None:
        updated = self.services.users.edit_user(
            "member1",
            name="New Reza",
            password="NewPass&1",
            email="new@club.ir",
            active=False,
        )
        self.assertEqual(updated.name, "New Reza")
        self.assertEqual(updated.email, "new@club.ir")
        self.assertFalse(updated.active)
        self.assertTrue(updated.verify_password("NewPass&1"))
        self.assertFalse(updated.verify_password("Member@123"))
        # Persisted to disk.
        reloaded = Database(self.data_dir).find_member("member1")
        self.assertIsNotNone(reloaded)
        assert reloaded is not None
        self.assertEqual(reloaded.name, "New Reza")
        self.assertTrue(reloaded.verify_password("NewPass&1"))

    def test_edit_user_rejects_invalid_data_and_unknown_user(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.users.edit_user("member1", email="invalid")
        with self.assertRaises(ValidationError):
            self.services.users.edit_user("member1", password="weak")
        with self.assertRaises(ValidationError):
            self.services.users.edit_user("member1", name="123")
        with self.assertRaises(NotFoundError):
            self.services.users.edit_user("ghost", name="Valid Name")
        # Failed edits must not change stored data.
        member = self.db.find_member("member1")
        assert member is not None
        self.assertEqual(member.email, "reza@club.ir")

    def test_failed_edit_does_not_partially_change_user(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.users.edit_user(
                "member1", name="Valid Name", password="weak", email="ok@club.ir"
            )
        member = self.db.find_member("member1")
        assert member is not None
        self.assertEqual(member.name, "Reza Karimi")
        self.assertEqual(member.email, "reza@club.ir")
        self.assertTrue(member.verify_password("Member@123"))

    def test_admin_account_is_protected(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.users.edit_user("admin", name="Other")
        with self.assertRaises(ValidationError):
            self.services.users.set_active("admin", False)

    def test_list_users_sorted_by_role(self) -> None:
        roles = [user.role for user in self.services.users.list_users()]
        self.assertEqual(roles, ["admin", "coach", "coach", "member", "member"])

    def test_export_members_report_contains_everyone(self) -> None:
        path, content = self.services.users.export_members_report()
        self.assertEqual(path, self.db.path(MEMBERS_REPORT_FILE))
        self.assertTrue(path.exists())
        file_content = path.read_text(encoding="utf-8")
        self.assertEqual(file_content, content)
        for username in ("admin", "coach1", "coach2", "member1", "member2"):
            self.assertIn(username, file_content)
        self.assertIn("Reza Karimi", file_content)
        self.assertIn("Toman", file_content)


class HallAndClassServiceTests(ServiceTestCase):
    def test_add_edit_and_toggle_hall(self) -> None:
        hall = self.services.halls.add_hall(
            "Aerobics Hall", 15, "Step, Ball, Mirror", True
        )
        self.assertEqual(hall.id, 3)
        self.assertEqual(hall.equipment, ["Step", "Ball", "Mirror"])
        hall = self.services.halls.edit_hall(
            hall.id, name="East Aerobics Hall", capacity=18, equipment=["Step", "Rope"]
        )
        self.assertEqual(hall.name, "East Aerobics Hall")
        self.assertEqual(hall.capacity, 18)
        self.assertEqual(hall.equipment, ["Step", "Rope"])
        hall = self.services.halls.set_active(hall.id, False)
        self.assertFalse(hall.active)
        # Duplicate name is rejected.
        with self.assertRaises(DuplicateError):
            self.services.halls.add_hall("Gym Hall", 10, "Dumbbell")
        with self.assertRaises(ValidationError):
            self.services.halls.add_hall("Test Hall", 0, "Dumbbell")
        with self.assertRaises(ValidationError):
            self.services.halls.add_hall("Test Hall", 5, "")
        for invalid_equipment in ("123", "---", ["456"], "Dumbbell,,!!!"):
            with self.subTest(equipment=invalid_equipment):
                with self.assertRaises(ValidationError):
                    self.services.halls.add_hall("Test Hall", 5, invalid_equipment)
        with self.assertRaises(ValidationError):
            self.services.halls.edit_hall(1, equipment=["1234"])
        with self.assertRaises(NotFoundError):
            self.services.halls.edit_hall(999, name="Missing Hall")

    def test_failed_hall_edit_does_not_partially_change_hall(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.halls.edit_hall(1, name="New Hall Name", capacity=0)
        hall = self.db.find_hall(1)
        assert hall is not None
        self.assertEqual(hall.name, "Gym Hall")
        self.assertEqual(hall.capacity, 20)

    def test_failed_class_edit_does_not_partially_change_class(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.classes.edit_class(1, title="New Title", day="Funday")
        group_class = self.db.find_class(1)
        assert group_class is not None
        self.assertEqual(group_class.title, "Morning Bodybuilding")
        self.assertEqual(group_class.day, "Saturday")

    def test_create_class_requires_active_coach_and_hall(self) -> None:
        self.services.halls.set_active(2, False)
        with self.assertRaises(ValidationError):
            self.services.classes.create_class(
                "Test Class", "Yoga", "coach2", 2, "Saturday", "10:00", 5
            )
        self.services.users.set_active("coach1", False)
        with self.assertRaises(ValidationError):
            self.services.classes.create_class(
                "Test Class", "Bodybuilding", "coach1", 1, "Saturday", "10:00", 5
            )
        with self.assertRaises(NotFoundError):
            self.services.classes.create_class(
                "Test Class", "Bodybuilding", "nobody", 1, "Saturday", "10:00", 5
            )
        with self.assertRaises(NotFoundError):
            self.services.classes.create_class(
                "Test Class", "Bodybuilding", "coach2", 999, "Saturday", "10:00", 5
            )
        self.assertEqual(len(self.db.classes), 2)

    def test_create_class_validates_fields(self) -> None:
        invalid_fields = [
            {"title": "x"},
            {"sport": "x"},
            {"day": "Funday"},
            {"time": "25:00"},
            {"capacity": 0},
            {"capacity": "abc"},
        ]
        for overrides in invalid_fields:
            payload = {
                "title": "Test Class",
                "sport": "Bodybuilding",
                "coach_username": "coach1",
                "hall_id": 1,
                "day": "Saturday",
                "time": "10:00",
                "capacity": 5,
            }
            payload.update(overrides)
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.services.classes.create_class(**payload)

    def test_create_and_edit_class(self) -> None:
        group_class = self.services.classes.create_class(
            "Womens Fitness", "Fitness", "coach2", 2, "Tuesday", "9:30", 6
        )
        self.assertEqual(group_class.id, 3)
        self.assertEqual(group_class.time, "09:30")
        self.assertEqual(self.services.classes.remaining_capacity(group_class), 6)

        updated = self.services.classes.edit_class(
            group_class.id,
            title="Advanced Fitness",
            sport="CrossFit",
            coach_username="coach1",
            hall_id=1,
            day="Wednesday",
            time="17:45",
            capacity=12,
        )
        self.assertEqual(updated.title, "Advanced Fitness")
        self.assertEqual(updated.sport, "CrossFit")
        self.assertEqual(updated.coach_username, "coach1")
        self.assertEqual(updated.hall_id, 1)
        self.assertEqual(updated.day, "Wednesday")
        self.assertEqual(updated.time, "17:45")
        self.assertEqual(updated.capacity, 12)

    def test_capacity_cannot_drop_below_active_registrations(self) -> None:
        self.activate_subscription("member1")
        self.activate_subscription("member2")
        self.services.registrations.register("member1", 1)
        self.services.registrations.register("member2", 1)
        self.assertEqual(self.services.classes.remaining_capacity(self.db.find_class(1)), 8)  # type: ignore[arg-type]
        self.services.classes.edit_class(1, capacity=2)
        self.assertEqual(self.services.classes.remaining_capacity(self.db.find_class(1)), 0)  # type: ignore[arg-type]
        with self.assertRaises(ValidationError):
            self.services.classes.edit_class(1, capacity=1)

    def test_toggle_class_active(self) -> None:
        group_class = self.services.classes.set_active(1, False)
        self.assertFalse(group_class.active)
        # Inactive class cannot be used for registration even with a subscription.
        self.activate_subscription("member1")
        with self.assertRaises(ValidationError):
            self.services.registrations.register("member1", 1)
        with self.assertRaises(NotFoundError):
            self.services.classes.get_class(999)


class SubscriptionAndRegistrationTests(ServiceTestCase):
    def test_payment_requires_enough_balance(self) -> None:
        with self.assertRaises(InsufficientBalanceError):
            self.services.subscriptions.pay_from_wallet("member1", "1")
        self.assertEqual(self.db.payments, [])
        self.assertEqual(self.services.wallet.get_balance("member1"), 0)
        self.charge_wallet("member1", 100_000)
        with self.assertRaises(InsufficientBalanceError):
            self.services.subscriptions.pay_from_wallet("member1", "1")
        self.assertEqual(self.services.wallet.get_balance("member1"), 100_000)
        self.assertEqual(self.services.wallet.list_transactions("member1")[-1].kind, "charge")
        self.assertEqual(len(self.services.wallet.list_transactions("member1")), 1)

    def test_pay_from_wallet_creates_subscription_payment_and_transaction(self) -> None:
        self.charge_wallet("member1", 1_500_000)
        payment = self.services.subscriptions.pay_from_wallet(
            "member1", "3", today=date(2026, 1, 1)
        )
        self.assertEqual(payment.plan_title, "3-Month")
        self.assertEqual(payment.amount, 1_350_000)
        self.assertEqual(payment.start_date, "2026-01-01")
        self.assertEqual(payment.end_date, "2026-04-01")  # 90 days later
        self.assertEqual(payment.source, "wallet")
        self.assertEqual(len(payment.tracking_code), 12)
        self.assertEqual(self.services.wallet.get_balance("member1"), 150_000)

        tx = self.services.wallet.list_transactions("member1")[-1]
        self.assertEqual(tx.kind, "payment")
        self.assertEqual(tx.amount, 1_350_000)
        self.assertEqual(tx.tracking_code, payment.tracking_code)
        self.assertIn("3-Month", tx.description)

        status_key, status_label, latest = self.services.subscriptions.get_status(
            "member1", today=date(2026, 2, 1)
        )
        self.assertEqual(status_key, "active")
        self.assertEqual(status_label, "Active")
        self.assertEqual(latest.tracking_code, payment.tracking_code)  # type: ignore[union-attr]

        # The TXT file contains both the charge and the payment lines.
        lines = self.db.path(TRANSACTIONS_FILE).read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("|payment|1350000|", lines[1])

    def test_subscription_status_none_expired_active(self) -> None:
        key, label, latest = self.services.subscriptions.get_status("member1")
        self.assertEqual((key, label, latest), ("none", "No Subscription", None))
        self.activate_subscription("member1", "1")
        self.assertEqual(self.services.subscriptions.get_status("member1")[0], "active")
        # Simulate the subscription being expired in the future.
        future = date.today().replace(year=date.today().year + 1)
        key, label, latest = self.services.subscriptions.get_status(
            "member1", today=future
        )
        self.assertEqual(key, "expired")
        self.assertEqual(label, "Expired")
        self.assertIsNotNone(latest)

    def test_renewal_starts_after_current_period(self) -> None:
        self.charge_wallet("member1", 2_000_000)
        first = self.services.subscriptions.pay_from_wallet(
            "member1", "1", today=date(2026, 1, 1)
        )
        self.assertEqual((first.start_date, first.end_date), ("2026-01-01", "2026-01-31"))
        second = self.services.subscriptions.pay_from_wallet(
            "member1", "1", today=date(2026, 1, 15)
        )
        self.assertEqual((second.start_date, second.end_date), ("2026-02-01", "2026-03-03"))
        self.assertEqual(self.services.wallet.get_balance("member1"), 2_000_000 - 1_000_000)
        key, _, latest = self.services.subscriptions.get_status(
            "member1", today=date(2026, 2, 10)
        )
        self.assertEqual(key, "active")
        self.assertEqual(latest.id, second.id)  # type: ignore[union-attr]

        # Once expired, a new payment starts from today.
        third = self.services.subscriptions.pay_from_wallet(
            "member1", "1", today=date(2026, 4, 1)
        )
        self.assertEqual((third.start_date, third.end_date), ("2026-04-01", "2026-05-01"))

    def test_admin_subscription_registration(self) -> None:
        payment = self.services.subscriptions.register_by_admin(
            "member2", "6", 2_300_000, today=date(2026, 2, 1)
        )
        self.assertEqual(payment.source, "admin")
        self.assertEqual(payment.amount, 2_300_000)
        self.assertEqual(payment.plan_title, "6-Month")
        self.assertEqual(payment.start_date, "2026-02-01")
        self.assertEqual(payment.end_date, "2026-07-31")
        # Admin registration does not touch the wallet.
        self.assertEqual(self.services.wallet.get_balance("member2"), 0)
        with self.assertRaises(ValidationError):
            self.services.subscriptions.register_by_admin("member2", "9", 100_000)
        with self.assertRaises(ValidationError):
            self.services.subscriptions.register_by_admin("member2", "1", 0)
        with self.assertRaises(NotFoundError):
            self.services.subscriptions.register_by_admin("coach1", "1", 100_000)
        with self.assertRaises(ValidationError):
            self.services.subscriptions.pay_from_wallet("member1", "invalid")

    def test_member_statuses(self) -> None:
        self.activate_subscription("member1", "1")
        statuses = {
            member.username: (key, label)
            for member, key, label, _latest in self.services.subscriptions.member_statuses()
        }
        self.assertEqual(statuses["member1"], ("active", "Active"))
        self.assertEqual(statuses["member2"], ("none", "No Subscription"))

    def test_registration_requires_active_subscription(self) -> None:
        with self.assertRaises(ValidationError):
            self.services.registrations.register("member1", 1)
        self.assertEqual(self.db.registrations, [])

    def test_registration_success_duplicate_and_cancel(self) -> None:
        self.activate_subscription("member1")
        registration = self.services.registrations.register("member1", 1)
        self.assertTrue(registration.active)
        self.assertEqual(registration.class_id, 1)
        self.assertEqual(registration.member_username, "member1")
        self.assertEqual(len(registration.tracking_code), 12)
        self.assertEqual(registration.registered_at, date.today().isoformat())

        with self.assertRaises(DuplicateError):
            self.services.registrations.register("member1", 1)

        cancelled = self.services.registrations.cancel("member1", 1)
        self.assertFalse(cancelled.active)
        # History is kept in memory and on disk.
        self.assertEqual(len(self.db.registrations), 1)
        reloaded = Database(self.data_dir)
        self.assertEqual(len(reloaded.registrations), 1)
        self.assertFalse(reloaded.registrations[0].active)

        with self.assertRaises(NotFoundError):
            self.services.registrations.cancel("member1", 1)

        # Re-registering after cancelling creates a new active record.
        again = self.services.registrations.register("member1", 1)
        self.assertTrue(again.active)
        self.assertGreater(again.id, registration.id)
        all_records = self.services.registrations.member_registrations("member1")
        self.assertEqual(len(all_records), 2)
        self.assertEqual(len(self.services.registrations.member_registrations("member1", active_only=True)), 1)

    def test_registration_capacity_and_unknown_class(self) -> None:
        self.activate_subscription("member1")
        self.activate_subscription("member2")
        small_class = self.services.classes.create_class(
            "Single Capacity Class", "Yoga", "coach2", 2, "Sunday", "10:00", 1
        )
        self.services.registrations.register("member1", small_class.id)
        with self.assertRaises(ValidationError):
            self.services.registrations.register("member2", small_class.id)
        self.assertEqual(self.services.classes.remaining_capacity(small_class), 0)

        self.services.registrations.cancel("member1", small_class.id)
        self.services.registrations.register("member2", small_class.id)
        self.assertEqual(self.services.classes.remaining_capacity(small_class), 0)

        with self.assertRaises(NotFoundError):
            self.services.registrations.register("member1", 999)
        with self.assertRaises(NotFoundError):
            self.services.registrations.register("nobody", 1)

    def test_registration_blocks_inactive_class(self) -> None:
        self.activate_subscription("member1")
        self.services.classes.set_active(2, False)
        with self.assertRaises(ValidationError):
            self.services.registrations.register("member1", 2)


if __name__ == "__main__":
    unittest.main()
