"""Shared helpers for the test-suite (isolated temporary data directories)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from app import audit
from app.services import Services, build_services
from app.storage import LOGS_FILE, Database

# Valid sample card details accepted by the official Bank.py.
VALID_CARD = "1234567890123456"
VALID_CARD_PASSWORD = "123456"
VALID_CVV2 = "123"
VALID_EXP_MONTH = 12
VALID_EXP_YEAR = 1405


class ServiceTestCase(unittest.TestCase):
    """Base test case with a freshly seeded database inside a temp dir."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self._tmp.name)
        self.db = Database(self.data_dir, load=False)
        self.db.seed_initial_data()
        audit.configure(self.db.path(LOGS_FILE))
        audit.set_actor(None)
        self.services: Services = build_services(self.db)

    def tearDown(self) -> None:
        audit.set_actor(None)
        self._tmp.cleanup()

    # ------------------------------------------------------------------
    # Convenience helpers used by several tests
    # ------------------------------------------------------------------

    def charge_wallet(self, username: str, amount: int = 600_000) -> None:
        self.services.wallet.charge(
            username,
            amount,
            VALID_CARD,
            VALID_EXP_MONTH,
            VALID_EXP_YEAR,
            VALID_CARD_PASSWORD,
            VALID_CVV2,
        )

    def activate_subscription(self, username: str, plan_key: str = "1") -> None:
        self.services.subscriptions.register_by_admin(username, plan_key, 500_000)
