"""Wallet operations: balance, charging via Bank.py, transactions, deduction."""
from __future__ import annotations

from datetime import date

import Bank
from app import validators
from app.decorators import log_action
from app.exceptions import InsufficientBalanceError, NotFoundError, ValidationError
from app.generators import iter_member_transactions
from app.models import TX_CHARGE, Member, Transaction
from app.storage import Database


class WalletService:
    def __init__(self, db: Database) -> None:
        self.db = db
        self.bank_api = Bank.API()

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_member(self, username: str) -> Member:
        member = self.db.find_member(username.strip())
        if member is None:
            raise NotFoundError(f"عضوی با نام کاربری «{username}» یافت نشد.")
        return member

    def get_balance(self, username: str) -> int:
        return self.get_member(username).wallet_balance

    def list_transactions(self, username: str) -> list[Transaction]:
        return list(iter_member_transactions(self.db.transactions, username))

    # ------------------------------------------------------------------
    # Low-level wallet mutations
    # ------------------------------------------------------------------

    def record_transaction(
        self,
        member_username: str,
        kind: str,
        amount: int,
        description: str,
        tracking_code: str | None = None,
        tx_date: str | None = None,
    ) -> Transaction:
        transaction = Transaction(
            tracking_code=tracking_code or self.db.generate_tracking_code(),
            username=member_username,
            kind=kind,
            amount=int(amount),
            date=tx_date or date.today().isoformat(),
            description=description,
        )
        self.db.transactions.append(transaction)
        self.db.save_transactions()
        return transaction

    def deduct(self, member_username: str, amount: int) -> Member:
        """Subtract ``amount`` from the member's balance or raise."""
        member = self.get_member(member_username)
        amount = int(amount)
        if member.wallet_balance < amount:
            raise InsufficientBalanceError(
                f"موجودی کیف پول کافی نیست (موجودی: {member.wallet_balance:,} تومان)."
            )
        member.wallet_balance -= amount
        self.db.save_users()
        return member

    # ------------------------------------------------------------------
    # Charge wallet (validated by Bank.py)
    # ------------------------------------------------------------------

    @log_action("شارژ کیف پول")
    def charge(
        self,
        member_username: str,
        amount: str | int,
        card: str,
        exp_month: str | int,
        exp_year: str | int,
        password: str,
        cvv2: str,
    ) -> Transaction:
        member = self.get_member(member_username)
        amount_int = validators.validate_positive_int(amount, "مبلغ شارژ")

        try:
            exp_month_int = int(str(exp_month).strip())
            exp_year_int = int(str(exp_year).strip())
        except ValueError as exc:
            raise ValidationError("ماه و سال انقضای کارت باید عدد باشند.") from exc

        card = str(card).strip()
        cvv2 = str(cvv2).strip()
        password = str(password).strip()

        if not (card.isdigit() and len(card) == 16):
            raise ValidationError("شماره کارت باید ۱۶ رقم باشد.")
        if not (cvv2.isdigit() and len(cvv2) in (3, 4)):
            raise ValidationError("CVV2 باید ۳ یا ۴ رقم باشد.")
        if not (password.isdigit() and len(password) == 6):
            raise ValidationError("رمز دوم (رمز پویا) باید ۶ رقم باشد.")

        # The official Bank.py attachment performs the final card validation.
        try:
            bank_payment_id = self.bank_api.pay(
                card, exp_month_int, exp_year_int, password, cvv2, amount_int
            )
        except ValueError as exc:
            raise ValidationError(
                "اطلاعات کارت بانکی نامعتبر است؛ شارژ کیف پول انجام نشد."
            ) from exc

        member.wallet_balance += amount_int
        self.db.save_users()
        return self.record_transaction(
            member_username=member.username,
            kind=TX_CHARGE,
            amount=amount_int,
            description=f"شارژ کیف پول - شناسه پرداخت بانک: {bank_payment_id}",
        )
