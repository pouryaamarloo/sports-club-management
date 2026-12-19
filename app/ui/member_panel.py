"""Member panel: profile, wallet, class registration and training program."""
from __future__ import annotations

import re
from datetime import date

from app.exceptions import ValidationError
from app.models import SUBSCRIPTION_PLANS, Member, User
from app.services import Services
from app.ui.common import (
    ask_choice,
    ask_int,
    ask_text,
    pause,
    print_table,
    read_menu_choice,
    run_flow,
    show_error,
    show_header,
    show_message,
    show_success,
    show_warning,
)


def run(services: Services, current_user: User) -> None:
    member = services.db.find_member(current_user.username)
    if member is None:
        show_error("Member account not found.")
        return
    while True:
        show_header(f"Member Panel - Welcome {member.name}")
        print("  1) Profile & Subscription Status")
        print("  2) Wallet")
        print("  3) Classes")
        print("  4) Training Program")
        print("  5) Exit")
        choice = read_menu_choice()
        if choice == "1":
            _profile_flow(services, member)
        elif choice == "2":
            _wallet_menu(services, member)
        elif choice == "3":
            _classes_menu(services, member)
        elif choice == "4":
            _program_flow(services, member)
        elif choice == "5":
            show_message("Exiting member panel...")
            return
        else:
            show_error("Invalid option; please enter a menu number.")


# ===========================================================================
# Profile & subscription status
# ===========================================================================


def _profile_flow(services: Services, member: Member) -> None:
    show_header("Profile & Subscription Status")
    status_key, status_label, latest = services.subscriptions.get_status(member.username)
    print(f"  Name: {member.name}")
    print(f"  Username: {member.username}")
    print(f"  Email: {member.email}")
    print(f"  Account Status: {member.status_label}")
    print(f"  Subscription Type: {latest.plan_title if latest else '-'}")
    print(f"  Start Date: {latest.start_date if latest else '-'}")
    print(f"  End Date: {latest.end_date if latest else '-'}")
    print(f"  Subscription Status: {status_label}")
    if status_key == "active" and latest is not None:
        remaining = (date.fromisoformat(latest.end_date) - date.today()).days
        print(f"  Days Remaining: {remaining} days")
    pause()


# ===========================================================================
# Wallet
# ===========================================================================


def _wallet_menu(services: Services, member: Member) -> None:
    while True:
        show_header(f"Wallet - {member.name}")
        print("  1) View Balance")
        print("  2) Charge Wallet")
        print("  3) View Transactions")
        print("  4) Pay or Renew Subscription")
        print("  0) Back")
        choice = read_menu_choice()
        if choice == "1":
            _wallet_balance_flow(services, member)
        elif choice == "2":
            run_flow(_wallet_charge_flow, services, member)
        elif choice == "3":
            _wallet_transactions_flow(services, member)
        elif choice == "4":
            run_flow(_wallet_pay_subscription_flow, services, member)
        elif choice == "0":
            return
        else:
            show_error("Invalid option.")


def _wallet_balance_flow(services: Services, member: Member) -> None:
    show_header("Wallet Balance")
    balance = services.wallet.get_balance(member.username)
    print(f"  Current wallet balance: {balance:,} Toman")
    pause()


def _validate_card_number(value: str) -> str:
    digits = re.sub(r"[\s\-]", "", value)
    if not re.fullmatch(r"\d{16}", digits):
        raise ValidationError("Card number must be 16 digits.")
    return digits


def _validate_fixed_digits(length: int, field_label: str):
    def validator(value: str) -> str:
        digits = value.strip()
        if not re.fullmatch(rf"\d{{{length}}}", digits):
            raise ValidationError(f"{field_label} must be {length} digits.")
        return digits

    return validator


def _wallet_charge_flow(services: Services, member: Member) -> None:
    show_header("Charge Wallet")
    balance = services.wallet.get_balance(member.username)
    print(f"  Current balance: {balance:,} Toman")
    amount = ask_int("Charge amount (Toman)")
    card = ask_text("Card number (16 digits)", validator=_validate_card_number)
    exp_month = ask_int("Expiration month (1-12)", min_value=1, max_value=12)
    exp_year = ask_int("Expiration year (e.g., 1405)", min_value=1403, max_value=1408)
    password = ask_text(
        "Second password / dynamic password (6 digits)",
        validator=_validate_fixed_digits(6, "Second password"),
    )
    cvv2 = ask_text("CVV2 (3 digits)", validator=_validate_fixed_digits(3, "CVV2"))

    transaction = services.wallet.charge(
        member.username, amount, card, exp_month, exp_year, password, cvv2
    )
    new_balance = services.wallet.get_balance(member.username)
    show_success(
        "Wallet charged successfully.\n"
        f"  Amount: {amount:,} Toman | Tracking code: {transaction.tracking_code}\n"
        f"  New balance: {new_balance:,} Toman"
    )


def _wallet_transactions_flow(services: Services, member: Member) -> None:
    show_header("Wallet Transactions")
    transactions = services.wallet.list_transactions(member.username)
    if not transactions:
        show_warning("No transactions have been recorded for you yet.")
        pause()
        return
    rows = [
        (
            transaction.kind_label,
            f"{transaction.amount:,}",
            transaction.date,
            transaction.description,
            transaction.tracking_code,
        )
        for transaction in transactions
    ]
    print_table(
        ["Transaction Type", "Amount (Toman)", "Date", "Description", "Tracking Code"],
        rows,
    )
    pause()


def _wallet_pay_subscription_flow(services: Services, member: Member) -> None:
    show_header("Pay or Renew Subscription")
    balance = services.wallet.get_balance(member.username)
    status_key, status_label, latest = services.subscriptions.get_status(member.username)
    print(f"  Wallet balance: {balance:,} Toman")
    status_line = f"  Current subscription status: {status_label}"
    if status_key == "active" and latest is not None:
        status_line += f" (valid until {latest.end_date})"
    print(status_line)

    options = [
        (key, f"{plan['title']} - {plan['days']} days - {plan['price']:,} Toman")
        for key, plan in SUBSCRIPTION_PLANS.items()
    ]
    plan_key = ask_choice("Choose a subscription plan:", options)
    was_active = status_key == "active"
    payment = services.subscriptions.pay_from_wallet(member.username, plan_key)
    new_balance = services.wallet.get_balance(member.username)
    action_label = "renewed" if was_active else "created"
    show_success(
        f"Subscription '{payment.plan_title}' {action_label} successfully.\n"
        f"  Amount paid: {payment.amount:,} Toman | Tracking code: {payment.tracking_code}\n"
        f"  Start date: {payment.start_date} | End date: {payment.end_date}\n"
        f"  New wallet balance: {new_balance:,} Toman"
    )


# ===========================================================================
# Classes
# ===========================================================================


def _classes_menu(services: Services, member: Member) -> None:
    while True:
        show_header("Classes")
        print("  1) View Available Classes")
        print("  2) Register in Class")
        print("  3) My Classes & Cancellation")
        print("  0) Back")
        choice = read_menu_choice()
        if choice == "1":
            _view_available_classes_flow(services)
        elif choice == "2":
            run_flow(_register_class_flow, services, member)
        elif choice == "3":
            run_flow(_my_classes_flow, services, member)
        elif choice == "0":
            return
        else:
            show_error("Invalid option.")


def _print_available_classes(
    services: Services, *, registerable_only: bool = False
) -> list[tuple[object, ...]]:
    rows: list[tuple[object, ...]] = []
    for group_class in services.classes.list_classes():
        if not group_class.active:
            continue
        remaining = services.classes.remaining_capacity(group_class)
        if registerable_only and remaining <= 0:
            continue
        coach = services.db.find_user(group_class.coach_username)
        hall = services.db.find_hall(group_class.hall_id)
        rows.append(
            (
                group_class.id,
                group_class.title,
                group_class.sport,
                coach.name if coach else group_class.coach_username,
                hall.name if hall else group_class.hall_id,
                group_class.day,
                group_class.time,
                group_class.capacity,
                remaining,
            )
        )
    print_table(
        [
            "ID",
            "Title",
            "Sport",
            "Coach",
            "Hall",
            "Day",
            "Time",
            "Total Capacity",
            "Remaining Capacity",
        ],
        rows,
    )
    return rows


def _view_available_classes_flow(services: Services) -> None:
    show_header("Available Classes")
    rows = _print_available_classes(services)
    if not rows:
        show_warning("There are currently no active classes available for registration.")
    pause()


def _register_class_flow(services: Services, member: Member) -> None:
    show_header("Register in Class")
    rows = _print_available_classes(services, registerable_only=True)
    if not rows:
        show_warning(
            "There are currently no classes available for registration "
            "(active with free capacity)."
        )
        return
    available_ids = {int(row[0]) for row in rows}
    while True:
        class_id = ask_int("Class ID")
        if class_id in available_ids:
            break
        show_error("No class with this ID is in the list of available classes.")

    registration = services.registrations.register(member.username, class_id)
    group_class = services.classes.get_class(class_id)
    show_success(
        f"You have successfully registered in class '{group_class.title}'.\n"
        f"  Registration date: {registration.registered_at} | Tracking code: {registration.tracking_code}"
    )


def _my_classes_flow(services: Services, member: Member) -> None:
    show_header("My Classes")
    registrations = services.registrations.member_registrations(member.username)
    if not registrations:
        show_warning("You have not registered in any classes yet.")
        pause()
        return

    rows = []
    active_class_ids: set[int] = set()
    for registration in registrations:
        group_class = services.db.find_class(registration.class_id)
        coach = (
            services.db.find_user(group_class.coach_username)
            if group_class is not None
            else None
        )
        rows.append(
            (
                registration.class_id,
                group_class.title if group_class else f"Class {registration.class_id}",
                coach.name if coach else "-",
                group_class.schedule_label if group_class else "-",
                registration.registered_at,
                registration.status_label,
                registration.tracking_code,
            )
        )
        if registration.active:
            active_class_ids.add(registration.class_id)
    print_table(
        [
            "Class ID",
            "Class Title",
            "Coach",
            "Day & Time",
            "Registration Date",
            "Status",
            "Tracking Code",
        ],
        rows,
    )
    if not active_class_ids:
        show_warning("There is no active registration to cancel.")
        pause()
        return

    choice = ask_choice(
        "Would you like to cancel an active registration?",
        [("1", "Cancel a class"), ("2", "No, go back")],
        allow_back=False,
    )
    if choice == "2":
        return
    while True:
        class_id = ask_int("ID of the class you want to cancel")
        if class_id in active_class_ids:
            break
        show_error(
            "You do not have an active registration in this class; "
            "choose an ID from the 'Active' rows."
        )
    services.registrations.cancel(member.username, class_id)
    group_class = services.classes.get_class(class_id)
    show_success(
        f"Your registration in class '{group_class.title}' was cancelled. "
        "The registration history is kept in the system."
    )


# ===========================================================================
# Training program
# ===========================================================================


def _program_flow(services: Services, member: Member) -> None:
    show_header("My Training Program")
    programs = services.programs.member_programs(member.username)
    if not programs:
        show_warning("No training program has been recorded for you yet.")
        pause()
        return
    for group_class, program in programs:
        show_header(
            f"Class '{group_class.title}' - Last updated: {program.updated_at or '-'}"
        )
        rows = [
            (
                index + 1,
                exercise.name,
                exercise.sets,
                exercise.reps,
                exercise.rest_seconds,
                exercise.description or "-",
            )
            for index, exercise in enumerate(program.exercises)
        ]
        print_table(
            ["#", "Exercise Name", "Sets", "Reps", "Rest Time (seconds)", "Description"],
            rows,
        )
    pause()
