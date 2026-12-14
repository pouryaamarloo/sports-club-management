"""Business-logic services for the Sports Club Management System."""
from __future__ import annotations

from dataclasses import dataclass

from app.services.auth_service import AuthService
from app.services.class_service import ClassService
from app.services.hall_service import HallService
from app.services.program_service import ProgramService
from app.services.registration_service import RegistrationService
from app.services.report_service import ReportService
from app.services.subscription_service import SubscriptionService
from app.services.user_service import UserService
from app.services.wallet_service import WalletService
from app.storage import Database


@dataclass
class Services:
    """Container that wires every service together for one database."""

    db: Database
    auth: AuthService
    users: UserService
    halls: HallService
    classes: ClassService
    wallet: WalletService
    subscriptions: SubscriptionService
    registrations: RegistrationService
    programs: ProgramService
    reports: ReportService


def build_services(db: Database) -> Services:
    wallet = WalletService(db)
    subscriptions = SubscriptionService(db, wallet)
    registrations = RegistrationService(db, subscriptions)
    return Services(
        db=db,
        auth=AuthService(db),
        users=UserService(db),
        halls=HallService(db),
        classes=ClassService(db),
        wallet=wallet,
        subscriptions=subscriptions,
        registrations=registrations,
        programs=ProgramService(db),
        reports=ReportService(db),
    )
