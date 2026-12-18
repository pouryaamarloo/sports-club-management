"""Tests for the official Bank.py attachment and wallet charging."""
from __future__ import annotations

import unittest

import Bank
from app.exceptions import InsufficientBalanceError, NotFoundError, ValidationError
from app.storage import TRANSACTIONS_FILE, Database
from tests.helpers import (
    VALID_CARD,
    VALID_CARD_PASSWORD,
    VALID_CVV2,
    VALID_EXP_MONTH,
    VALID_EXP_YEAR,
    ServiceTestCase,
)


class BankApiTests(unittest.TestCase):
    def test_validate_accepts_valid_card(self) -> None:
        api = Bank.API()
        self.assertTrue(
            api.validate(
                VALID_CARD,
                VALID_EXP_MONTH,
                VALID_EXP_YEAR,
                VALID_CARD_PASSWORD,
                VALID_CVV2,
            )
        )

    def test_validate_rejects_invalid_cards(self) -> None:
        api = Bank.API()
        invalid_payloads = [
            ("123", VALID_EXP_MONTH, VALID_EXP_YEAR, VALID_CARD_PASSWORD, VALID_CVV2),
            ("123456789012345a", VALID_EXP_MONTH, VALID_EXP_YEAR, VALID_CARD_PASSWORD, VALID_CVV2),
            (VALID_CARD, 13, VALID_EXP_YEAR, VALID_CARD_PASSWORD, VALID_CVV2),
            (VALID_CARD, 0, VALID_EXP_YEAR, VALID_CARD_PASSWORD, VALID_CVV2),
            (VALID_CARD, VALID_EXP_MONTH, 1402, VALID_CARD_PASSWORD, VALID_CVV2),
            (VALID_CARD, VALID_EXP_MONTH, 1409, VALID_CARD_PASSWORD, VALID_CVV2),
            (VALID_CARD, VALID_EXP_MONTH, VALID_EXP_YEAR, "12345", VALID_CVV2),
            (VALID_CARD, VALID_EXP_MONTH, VALID_EXP_YEAR, VALID_CARD_PASSWORD, "12"),
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                self.assertFalse(api.validate(*payload))

    def test_pay_returns_payment_id_and_raises_for_invalid(self) -> None:
        api = Bank.API()
        payment_id = api.pay(
            VALID_CARD,
            VALID_EXP_MONTH,
            VALID_EXP_YEAR,
            VALID_CARD_PASSWORD,
            VALID_CVV2,
            600_000,
        )
        self.assertTrue(payment_id.startswith(f"{VALID_CARD}600000"))
        with self.assertRaises(ValueError):
            api.pay(
                "123",
                VALID_EXP_MONTH,
                VALID_EXP_YEAR,
                VALID_CARD_PASSWORD,
                VALID_CVV2,
                600_000,
            )


class WalletServiceTests(ServiceTestCase):
    def test_charge_success_updates_balance_and_txt_file(self) -> None:
        transaction = self.services.wallet.charge(
            "member1",
            600_000,
            VALID_CARD,
            VALID_EXP_MONTH,
            VALID_EXP_YEAR,
            VALID_CARD_PASSWORD,
            VALID_CVV2,
        )
        self.assertEqual(transaction.kind, "charge")
        self.assertEqual(transaction.amount, 600_000)
        self.assertEqual(len(transaction.tracking_code), 12)
        self.assertTrue(transaction.tracking_code.isdigit())
        self.assertIn("شناسه پرداخت بانک", transaction.description)
        self.assertIn(f"{VALID_CARD}600000", transaction.description)
        self.assertEqual(self.services.wallet.get_balance("member1"), 600_000)

        # Transactions must be stored in a pipe-separated TXT file.
        tx_file = self.db.path(TRANSACTIONS_FILE)
        self.assertTrue(tx_file.exists())
        lines = tx_file.read_text(encoding="utf-8").splitlines()
        self.assertEqual(len(lines), 1)
        fields = lines[0].split("|")
        self.assertEqual(len(fields), 6)
        self.assertEqual(fields[0], transaction.tracking_code)
        self.assertEqual(fields[1], "member1")
        self.assertEqual(fields[2], "charge")
        self.assertEqual(fields[3], "600000")
        self.assertIn("شناسه پرداخت بانک", fields[5])

    def test_charge_persists_after_reload(self) -> None:
        self.charge_wallet("member2", 250_000)
        reloaded = Database(self.data_dir)
        member = reloaded.find_member("member2")
        self.assertIsNotNone(member)
        assert member is not None
        self.assertEqual(member.wallet_balance, 250_000)
        self.assertEqual(len(reloaded.transactions), 1)
        self.assertEqual(reloaded.transactions[0].username, "member2")

    def test_charge_rejects_invalid_input_without_changing_balance(self) -> None:
        cases = [
            {"amount": 0},
            {"amount": -10},
            {"amount": "abc"},
            {"card": "1234"},
            {"exp_month": "x"},
            {"card": "123456789012345a"},
            {"password": "12ab56"},
            {"password": "12345"},
            {"cvv2": "12"},
            {"cvv2": "1234"},
            {"cvv2": "abcd"},
            {"exp_year": 1402},  # rejected by Bank.py
        ]
        for overrides in cases:
            payload = {
                "amount": 100_000,
                "card": VALID_CARD,
                "exp_month": VALID_EXP_MONTH,
                "exp_year": VALID_EXP_YEAR,
                "password": VALID_CARD_PASSWORD,
                "cvv2": VALID_CVV2,
            }
            payload.update(overrides)
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValidationError):
                    self.services.wallet.charge("member1", **payload)
                self.assertEqual(self.services.wallet.get_balance("member1"), 0)
        self.assertEqual(self.db.transactions, [])

    def test_charge_unknown_member_raises_not_found(self) -> None:
        with self.assertRaises(NotFoundError):
            self.services.wallet.charge(
                "ghost",
                100_000,
                VALID_CARD,
                VALID_EXP_MONTH,
                VALID_EXP_YEAR,
                VALID_CARD_PASSWORD,
                VALID_CVV2,
            )

    def test_transactions_are_per_member(self) -> None:
        self.charge_wallet("member1", 100_000)
        self.charge_wallet("member2", 200_000)
        self.charge_wallet("member1", 300_000)
        member1_transactions = self.services.wallet.list_transactions("member1")
        member2_transactions = self.services.wallet.list_transactions("member2")
        self.assertEqual([tx.amount for tx in member1_transactions], [100_000, 300_000])
        self.assertEqual([tx.amount for tx in member2_transactions], [200_000])
        # Reloading reads the TXT lines back correctly.
        reloaded = Database(self.data_dir)
        self.assertEqual(len(reloaded.transactions), 3)

    def test_deduct_rejects_insufficient_balance(self) -> None:
        with self.assertRaises(InsufficientBalanceError):
            self.services.wallet.deduct("member1", 1)
        self.charge_wallet("member1", 50_000)
        self.services.wallet.deduct("member1", 20_000)
        self.assertEqual(self.services.wallet.get_balance("member1"), 30_000)


if __name__ == "__main__":
    unittest.main()
