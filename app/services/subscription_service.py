"""Subscriptions: status, wallet payments, admin registrations, renewals."""
from __future__ import annotations

from datetime import date, timedelta

from app import validators
from app.decorators import log_action
from app.exceptions import InsufficientBalanceError, NotFoundError, ValidationError
from app.models import (
    SUBSCRIPTION_PLANS,
    SUB_PAYMENT_ADMIN,
    SUB_PAYMENT_WALLET,
    TX_PAYMENT,
    Member,
    Payment,
)
from app.services.wallet_service import WalletService
from app.storage import Database

STATUS_ACTIVE = "active"
STATUS_EXPIRED = "expired"
STATUS_NONE = "none"

STATUS_LABELS: dict[str, str] = {
    STATUS_ACTIVE: "Active",
    STATUS_EXPIRED: "Expired",
    STATUS_NONE: "No Subscription",
}


class SubscriptionService:
    def __init__(
        self, db: Database, wallet_service: WalletService | None = None
    ) -> None:
        self.db = db
        self.wallet = wallet_service or WalletService(db)

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_member(self, member_username: str) -> Member:
        member = self.db.find_member(member_username.strip())
        if member is None:
            raise NotFoundError(f"Member with username '{member_username}' not found.")
        return member

    @staticmethod
    def get_plan(plan_key: str) -> dict:
        plan = SUBSCRIPTION_PLANS.get(str(plan_key).strip())
        if plan is None:
            raise ValidationError(
                "Invalid subscription type. Valid options: 1-Month, 3-Month, or 6-Month."
            )
        return plan

    def latest_payment(self, member_username: str) -> Payment | None:
        records = [
            payment
            for payment in self.db.payments
            if payment.member_username == member_username
        ]
        if not records:
            return None
        return max(records, key=lambda payment: (payment.end_date, payment.id))

    def get_status(
        self, member_username: str, today: date | None = None
    ) -> tuple[str, str, Payment | None]:
        """Return ``(status_key, status_label, latest_payment)`` for a member."""
        today = today or date.today()
        latest = self.latest_payment(member_username)
        if latest is None:
            return STATUS_NONE, STATUS_LABELS[STATUS_NONE], None
        end_date = date.fromisoformat(latest.end_date)
        if end_date >= today:
            return STATUS_ACTIVE, STATUS_LABELS[STATUS_ACTIVE], latest
        return STATUS_EXPIRED, STATUS_LABELS[STATUS_EXPIRED], latest

    def compute_period(
        self, member_username: str, days: int, today: date | None = None
    ) -> tuple[date, date]:
        """Compute start/end dates. Renewals start right after the current period."""
        today = today or date.today()
        latest = self.latest_payment(member_username)
        start = today
        if latest is not None:
            current_end = date.fromisoformat(latest.end_date)
            if current_end >= today:
                start = current_end + timedelta(days=1)
        return start, start + timedelta(days=days)

    def list_payments(self, member_username: str | None = None) -> list[Payment]:
        records = self.db.payments
        if member_username is not None:
            records = [p for p in records if p.member_username == member_username]
        return sorted(records, key=lambda payment: payment.id)

    def member_statuses(
        self, today: date | None = None
    ) -> list[tuple[Member, str, str, Payment | None]]:
        members = sorted(
            (user for user in self.db.users if isinstance(user, Member)),
            key=lambda member: member.username,
        )
        result: list[tuple[Member, str, str, Payment | None]] = []
        for member in members:
            key, label, latest = self.get_status(member.username, today=today)
            result.append((member, key, label, latest))
        return result

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def _create_payment(
        self,
        member_username: str,
        plan: dict,
        amount: int,
        source: str,
        today: date | None = None,
    ) -> Payment:
        today = today or date.today()
        start, end = self.compute_period(member_username, int(plan["days"]), today=today)
        payment = Payment(
            id=self.db.next_id(self.db.payments),
            member_username=member_username,
            plan_key=plan["key"],
            plan_title=plan["title"],
            amount=int(amount),
            payment_date=today.isoformat(),
            start_date=start.isoformat(),
            end_date=end.isoformat(),
            tracking_code=self.db.generate_tracking_code(),
            source=source,
        )
        self.db.payments.append(payment)
        self.db.save_payments()
        return payment

    @log_action("Pay Subscription from Wallet")
    def pay_from_wallet(
        self, member_username: str, plan_key: str, today: date | None = None
    ) -> Payment:
        member = self.get_member(member_username)
        plan = self.get_plan(plan_key)
        price = int(plan["price"])
        if member.wallet_balance < price:
            raise InsufficientBalanceError(
                f"Insufficient wallet balance. {plan['title']} subscription price: "
                f"{price:,} Toman, your current balance: {member.wallet_balance:,} Toman."
            )
        self.wallet.deduct(member.username, price)
        payment = self._create_payment(
            member.username, plan, price, SUB_PAYMENT_WALLET, today=today
        )
        self.wallet.record_transaction(
            member_username=member.username,
            kind=TX_PAYMENT,
            amount=price,
            description=f"Subscription payment: {plan['title']}",
            tracking_code=payment.tracking_code,
            tx_date=payment.payment_date,
        )
        return payment

    @log_action("Register Subscription by Admin")
    def register_by_admin(
        self,
        member_username: str,
        plan_key: str,
        amount: str | int,
        today: date | None = None,
    ) -> Payment:
        member = self.get_member(member_username)
        plan = self.get_plan(plan_key)
        amount_int = validators.validate_positive_int(amount, "Subscription amount")
        return self._create_payment(
            member.username, plan, amount_int, SUB_PAYMENT_ADMIN, today=today
        )
