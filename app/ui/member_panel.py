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
        show_error("حساب عضو یافت نشد.")
        return
    while True:
        show_header(f"پنل عضو - خوش آمدید {member.name}")
        print("  1) پروفایل و وضعیت اشتراک")
        print("  2) کیف پول")
        print("  3) کلاس‌ها")
        print("  4) برنامه تمرینی")
        print("  5) خروج")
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
            show_message("خروج از پنل عضو...")
            return
        else:
            show_error("گزینهٔ نامعتبر است؛ لطفاً یکی از شماره‌های منو را وارد کنید.")


# ===========================================================================
# Profile & subscription status
# ===========================================================================


def _profile_flow(services: Services, member: Member) -> None:
    show_header("پروفایل و وضعیت اشتراک")
    status_key, status_label, latest = services.subscriptions.get_status(member.username)
    print(f"  نام: {member.name}")
    print(f"  نام کاربری: {member.username}")
    print(f"  ایمیل: {member.email}")
    print(f"  وضعیت حساب: {member.status_label}")
    print(f"  نوع اشتراک: {latest.plan_title if latest else '-'}")
    print(f"  تاریخ شروع: {latest.start_date if latest else '-'}")
    print(f"  تاریخ پایان: {latest.end_date if latest else '-'}")
    print(f"  وضعیت اشتراک: {status_label}")
    if status_key == "active" and latest is not None:
        remaining = (date.fromisoformat(latest.end_date) - date.today()).days
        print(f"  روزهای باقی‌مانده: {remaining} روز")
    pause()


# ===========================================================================
# Wallet
# ===========================================================================


def _wallet_menu(services: Services, member: Member) -> None:
    while True:
        show_header(f"کیف پول - {member.name}")
        print("  1) مشاهده موجودی")
        print("  2) شارژ کیف پول")
        print("  3) مشاهده تراکنش‌ها")
        print("  4) پرداخت یا تمدید اشتراک")
        print("  0) بازگشت")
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
            show_error("گزینهٔ نامعتبر است.")


def _wallet_balance_flow(services: Services, member: Member) -> None:
    show_header("موجودی کیف پول")
    balance = services.wallet.get_balance(member.username)
    print(f"  موجودی فعلی کیف پول شما: {balance:,} تومان")
    pause()


def _validate_card_number(value: str) -> str:
    digits = re.sub(r"[\s\-]", "", value)
    if not re.fullmatch(r"\d{16}", digits):
        raise ValidationError("شماره کارت باید ۱۶ رقم باشد.")
    return digits


def _validate_fixed_digits(length: int, field_label: str):
    def validator(value: str) -> str:
        digits = value.strip()
        if not re.fullmatch(rf"\d{{{length}}}", digits):
            raise ValidationError(f"{field_label} باید {length} رقم باشد.")
        return digits

    return validator


def _wallet_charge_flow(services: Services, member: Member) -> None:
    show_header("شارژ کیف پول")
    balance = services.wallet.get_balance(member.username)
    print(f"  موجودی فعلی: {balance:,} تومان")
    amount = ask_int("مبلغ شارژ (تومان)")
    card = ask_text("شماره کارت (۱۶ رقم)", validator=_validate_card_number)
    exp_month = ask_int("ماه انقضا (۱ تا ۱۲)", min_value=1, max_value=12)
    exp_year = ask_int("سال انقضا (مثال: 1405)", min_value=1403, max_value=1408)
    password = ask_text(
        "رمز دوم / رمز پویا (۶ رقم)", validator=_validate_fixed_digits(6, "رمز دوم")
    )
    cvv2 = ask_text("CVV2 (۳ رقم)", validator=_validate_fixed_digits(3, "CVV2"))

    transaction = services.wallet.charge(
        member.username, amount, card, exp_month, exp_year, password, cvv2
    )
    new_balance = services.wallet.get_balance(member.username)
    show_success(
        "کیف پول با موفقیت شارژ شد.\n"
        f"  مبلغ: {amount:,} تومان | شماره پیگیری: {transaction.tracking_code}\n"
        f"  موجودی جدید: {new_balance:,} تومان"
    )


def _wallet_transactions_flow(services: Services, member: Member) -> None:
    show_header("تراکنش‌های کیف پول")
    transactions = services.wallet.list_transactions(member.username)
    if not transactions:
        show_warning("هنوز هیچ تراکنشی برای شما ثبت نشده است.")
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
    print_table(["نوع تراکنش", "مبلغ (تومان)", "تاریخ", "توضیح", "شماره پیگیری"], rows)
    pause()


def _wallet_pay_subscription_flow(services: Services, member: Member) -> None:
    show_header("پرداخت یا تمدید اشتراک")
    balance = services.wallet.get_balance(member.username)
    status_key, status_label, latest = services.subscriptions.get_status(member.username)
    print(f"  موجودی کیف پول: {balance:,} تومان")
    status_line = f"  وضعیت اشتراک فعلی: {status_label}"
    if status_key == "active" and latest is not None:
        status_line += f" (تا {latest.end_date})"
    print(status_line)

    options = [
        (key, f"{plan['title']} - {plan['days']} روز - {plan['price']:,} تومان")
        for key, plan in SUBSCRIPTION_PLANS.items()
    ]
    plan_key = ask_choice("اشتراک مورد نظر را انتخاب کنید:", options)
    was_active = status_key == "active"
    payment = services.subscriptions.pay_from_wallet(member.username, plan_key)
    new_balance = services.wallet.get_balance(member.username)
    action_label = "تمدید" if was_active else "ایجاد"
    show_success(
        f"اشتراک «{payment.plan_title}» با موفقیت {action_label} شد.\n"
        f"  مبلغ پرداختی: {payment.amount:,} تومان | شماره پیگیری: {payment.tracking_code}\n"
        f"  تاریخ شروع: {payment.start_date} | تاریخ پایان: {payment.end_date}\n"
        f"  موجودی جدید کیف پول: {new_balance:,} تومان"
    )


# ===========================================================================
# Classes
# ===========================================================================


def _classes_menu(services: Services, member: Member) -> None:
    while True:
        show_header("کلاس‌ها")
        print("  1) مشاهده کلاس‌های قابل ثبت‌نام")
        print("  2) ثبت‌نام در کلاس")
        print("  3) کلاس‌های من و انصراف")
        print("  0) بازگشت")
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
            show_error("گزینهٔ نامعتبر است.")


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
            "شناسه",
            "عنوان",
            "نوع ورزش",
            "مربی",
            "سالن",
            "روز",
            "ساعت",
            "ظرفیت کل",
            "ظرفیت باقی‌مانده",
        ],
        rows,
    )
    return rows


def _view_available_classes_flow(services: Services) -> None:
    show_header("کلاس‌های قابل ثبت‌نام")
    rows = _print_available_classes(services)
    if not rows:
        show_warning("در حال حاضر هیچ کلاس فعالی برای ثبت‌نام وجود ندارد.")
    pause()


def _register_class_flow(services: Services, member: Member) -> None:
    show_header("ثبت‌نام در کلاس")
    rows = _print_available_classes(services, registerable_only=True)
    if not rows:
        show_warning("در حال حاضر هیچ کلاس قابل ثبت‌نامی (فعال با ظرفیت آزاد) وجود ندارد.")
        return
    available_ids = {int(row[0]) for row in rows}
    while True:
        class_id = ask_int("شناسه کلاس مورد نظر")
        if class_id in available_ids:
            break
        show_error("کلاسی با این شناسه در فهرست کلاس‌های قابل ثبت‌نام نیست.")

    registration = services.registrations.register(member.username, class_id)
    group_class = services.classes.get_class(class_id)
    show_success(
        f"ثبت‌نام شما در کلاس «{group_class.title}» انجام شد.\n"
        f"  تاریخ ثبت‌نام: {registration.registered_at} | شماره پیگیری: {registration.tracking_code}"
    )


def _my_classes_flow(services: Services, member: Member) -> None:
    show_header("کلاس‌های من")
    registrations = services.registrations.member_registrations(member.username)
    if not registrations:
        show_warning("هنوز در هیچ کلاسی ثبت‌نام نکرده‌اید.")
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
                group_class.title if group_class else f"کلاس {registration.class_id}",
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
            "شناسه کلاس",
            "عنوان کلاس",
            "مربی",
            "روز و ساعت",
            "تاریخ ثبت‌نام",
            "وضعیت",
            "شماره پیگیری",
        ],
        rows,
    )
    if not active_class_ids:
        show_warning("ثبت‌نام فعالی برای انصراف وجود ندارد.")
        pause()
        return

    choice = ask_choice(
        "آیا می‌خواهید از ثبت‌نام فعالی انصراف دهید؟",
        [("1", "انصراف از یک کلاس"), ("2", "خیر، بازگشت")],
        allow_back=False,
    )
    if choice == "2":
        return
    while True:
        class_id = ask_int("شناسه کلاسی که می‌خواهید از آن انصراف دهید")
        if class_id in active_class_ids:
            break
        show_error("در این کلاس ثبت‌نام فعالی ندارید؛ شناسه را از ردیف‌های «فعال» انتخاب کنید.")
    services.registrations.cancel(member.username, class_id)
    group_class = services.classes.get_class(class_id)
    show_success(
        f"ثبت‌نام شما در کلاس «{group_class.title}» لغو شد. سابقهٔ ثبت‌نام در سیستم حفظ می‌شود."
    )


# ===========================================================================
# Training program
# ===========================================================================


def _program_flow(services: Services, member: Member) -> None:
    show_header("برنامه تمرینی من")
    programs = services.programs.member_programs(member.username)
    if not programs:
        show_warning("هنوز برنامه تمرینی برای شما ثبت نشده است.")
        pause()
        return
    for group_class, program in programs:
        show_header(
            f"کلاس «{group_class.title}» - آخرین بروزرسانی: {program.updated_at or '-'}"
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
            ["ردیف", "نام حرکت", "تعداد ست", "تعداد تکرار", "زمان استراحت (ثانیه)", "توضیحات"],
            rows,
        )
    pause()
