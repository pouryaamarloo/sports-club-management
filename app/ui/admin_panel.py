"""Admin panel: user, hall, class, subscription management and reports."""
from __future__ import annotations

import re

from app import validators
from app.exceptions import NotFoundError
from app.models import (
    ROLE_ADMIN,
    ROLE_COACH,
    ROLE_MEMBER,
    SPORT_TYPES,
    SUBSCRIPTION_PLANS,
    WEEK_DAYS,
    GroupClass,
    Hall,
    User,
)
from app.services import Services
from app.ui.common import (
    ask_amount,
    ask_choice,
    ask_int,
    ask_optional_bool,
    ask_optional_text,
    ask_text,
    ask_yes_no,
    pause,
    print_table,
    read_line,
    read_menu_choice,
    run_flow,
    show_error,
    show_header,
    show_message,
    show_success,
    show_warning,
)


def run(services: Services, current_user: User) -> None:
    while True:
        show_header(f"پنل مدیریت باشگاه - خوش آمدید {current_user.name}")
        print("  1) مدیریت کاربران")
        print("  2) مدیریت سالن‌ها")
        print("  3) مدیریت کلاس‌های گروهی")
        print("  4) مدیریت اشتراک‌ها و پرداخت‌ها")
        print("  5) مشاهده گزارش‌ها")
        print("  6) خروج")
        choice = read_menu_choice()
        if choice == "1":
            manage_users_menu(services)
        elif choice == "2":
            manage_halls_menu(services)
        elif choice == "3":
            manage_classes_menu(services)
        elif choice == "4":
            manage_subscriptions_menu(services)
        elif choice == "5":
            reports_menu(services)
        elif choice == "6":
            show_message("خروج از پنل مدیریت...")
            return
        else:
            show_error("گزینهٔ نامعتبر است؛ لطفاً یکی از شماره‌های منو را وارد کنید.")


# ===========================================================================
# Users management
# ===========================================================================


def manage_users_menu(services: Services) -> None:
    while True:
        show_header("مدیریت کاربران")
        print("  1) افزودن کاربر")
        print("  2) ویرایش کاربر")
        print("  3) فعال/غیرفعال کردن حساب کاربر")
        print("  4) مشاهده کاربران")
        print("  5) مشاهده و ذخیره فایل فهرست کاربران باشگاه (امتیازی)")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            run_flow(_add_user_flow, services)
        elif choice == "2":
            run_flow(_edit_user_flow, services)
        elif choice == "3":
            run_flow(_toggle_user_flow, services)
        elif choice == "4":
            _view_users_flow(services)
        elif choice == "5":
            run_flow(_export_members_flow, services)
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _print_users_table(services: Services) -> None:
    rows = [
        (user.name, user.username, user.role_label, user.email, user.status_label)
        for user in services.users.list_users()
    ]
    print_table(["نام", "نام کاربری", "نقش", "ایمیل", "وضعیت حساب"], rows)


def _view_users_flow(services: Services) -> None:
    show_header("مشاهده کاربران")
    _print_users_table(services)
    pause()


def _add_user_flow(services: Services) -> None:
    show_header("افزودن کاربر")
    role_key = ask_choice("نوع کاربر را انتخاب کنید:", [("1", "مربی"), ("2", "عضو")])
    role = ROLE_COACH if role_key == "1" else ROLE_MEMBER
    name = ask_text("نام و نام خانوادگی", validator=validators.validate_name)
    username = ask_text("نام کاربری", validator=validators.validate_username)
    password = ask_text(
        "رمز عبور (حداقل یک حرف انگلیسی، یک عدد و یکی از @ یا &)",
        validator=validators.validate_password,
    )
    email = ask_text("ایمیل", validator=validators.validate_email)
    active = ask_yes_no("حساب فعال باشد؟", default=True)
    user = services.users.add_user(role, name, username, password, email, active)
    show_success(
        f"کاربر «{user.name}» با نام کاربری «{user.username}» ({user.role_label}) اضافه شد."
    )


def _pick_manageable_user(services: Services, label: str) -> User:
    while True:
        username = ask_text(label)
        try:
            user = services.users.get_user(username)
        except NotFoundError as exc:
            show_error(str(exc))
            continue
        if user.role == ROLE_ADMIN:
            show_error("حساب مدیر از این بخش قابل تغییر نیست.")
            continue
        return user


def _edit_user_flow(services: Services) -> None:
    show_header("ویرایش کاربر")
    _print_users_table(services)
    user = _pick_manageable_user(services, "نام کاربری کاربر مورد ویرایش")
    show_message(f"در حال ویرایش: {user.name} ({user.role_label})")

    name = ask_optional_text("نام جدید", user.name, validator=validators.validate_name)
    password = ask_optional_text(
        "رمز عبور جدید", "", validator=validators.validate_password
    )
    email = ask_optional_text("ایمیل جدید", user.email, validator=validators.validate_email)
    active = ask_optional_bool("وضعیت فعال بودن", user.active)

    if name is None and password is None and email is None and active is None:
        show_warning("هیچ تغییری اعمال نشد.")
        return
    updated = services.users.edit_user(
        user.username, name=name, password=password, email=email, active=active
    )
    show_success(f"اطلاعات کاربر «{updated.name}» به‌روزرسانی شد.")


def _toggle_user_flow(services: Services) -> None:
    show_header("فعال/غیرفعال کردن حساب کاربر")
    _print_users_table(services)
    user = _pick_manageable_user(services, "نام کاربری کاربر")
    action = ask_choice(
        f"وضعیت فعلی «{user.name}»: {user.status_label}. چه کاری انجام شود؟",
        [("1", "فعال کردن"), ("2", "غیرفعال کردن")],
    )
    new_active = action == "1"
    if new_active == user.active:
        show_warning(f"حساب «{user.name}» از قبل {user.status_label} است.")
        return
    services.users.set_active(user.username, new_active)
    show_success(f"حساب «{user.name}» {'فعال' if new_active else 'غیرفعال'} شد.")


def _export_members_flow(services: Services) -> None:
    show_header("خروجی فایل فهرست کاربران باشگاه: اعضا، مربیان و مدیر (امتیازی)")
    path, content = services.users.export_members_report()
    show_success(f"فایل گزارش ذخیره شد: {path}")
    print()
    print(content)
    pause()


# ===========================================================================
# Halls management
# ===========================================================================


def manage_halls_menu(services: Services) -> None:
    while True:
        show_header("مدیریت سالن‌ها")
        print("  1) افزودن سالن")
        print("  2) ویرایش سالن")
        print("  3) فعال/غیرفعال کردن سالن")
        print("  4) مشاهده سالن‌ها")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            run_flow(_add_hall_flow, services)
        elif choice == "2":
            run_flow(_edit_hall_flow, services)
        elif choice == "3":
            run_flow(_toggle_hall_flow, services)
        elif choice == "4":
            _view_halls_flow(services)
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _print_halls_table(services: Services) -> None:
    rows = [
        (hall.id, hall.name, hall.capacity, hall.equipment_label, hall.status_label)
        for hall in services.halls.list_halls()
    ]
    print_table(["شناسه", "نام سالن", "ظرفیت", "تجهیزات", "وضعیت"], rows)


def _view_halls_flow(services: Services) -> None:
    show_header("مشاهده سالن‌ها")
    _print_halls_table(services)
    pause()


def _pick_hall(services: Services, label: str = "شناسه سالن") -> Hall:
    while True:
        hall_id = ask_int(label)
        try:
            return services.halls.get_hall(hall_id)
        except NotFoundError as exc:
            show_error(str(exc))


def _add_hall_flow(services: Services) -> None:
    show_header("افزودن سالن")
    name = ask_text(
        "نام سالن", validator=lambda value: validators.validate_title(value, "نام سالن")
    )
    capacity = ask_int("ظرفیت سالن (نفر)")
    equipment = ask_text(
        "تجهیزات (با کاما جدا کنید؛ مثال: تردمیل، دمبل، دوچرخه)",
        validator=validators.validate_equipment,
    )
    active = ask_yes_no("سالن فعال باشد؟", default=True)
    hall = services.halls.add_hall(name, capacity, equipment, active)
    show_success(f"سالن «{hall.name}» با ظرفیت {hall.capacity} نفر اضافه شد.")


def _edit_hall_flow(services: Services) -> None:
    show_header("ویرایش سالن")
    _print_halls_table(services)
    hall = _pick_hall(services)

    name = ask_optional_text(
        "نام جدید", hall.name, validator=lambda value: validators.validate_title(value, "نام سالن")
    )
    capacity = ask_optional_text(
        "ظرفیت جدید",
        str(hall.capacity),
        validator=lambda value: validators.validate_positive_int(value, "ظرفیت سالن"),
    )
    equipment = ask_optional_text(
        "تجهیزات جدید (با کاما جدا کنید)",
        hall.equipment_label,
        validator=validators.validate_equipment,
    )

    if name is None and capacity is None and equipment is None:
        show_warning("هیچ تغییری اعمال نشد.")
        return
    updated = services.halls.edit_hall(
        hall.id, name=name, capacity=capacity, equipment=equipment
    )
    show_success(f"اطلاعات سالن «{updated.name}» به‌روزرسانی شد.")


def _toggle_hall_flow(services: Services) -> None:
    show_header("فعال/غیرفعال کردن سالن")
    _print_halls_table(services)
    hall = _pick_hall(services)
    action = ask_choice(
        f"وضعیت فعلی «{hall.name}»: {hall.status_label}. چه کاری انجام شود؟",
        [("1", "فعال کردن"), ("2", "غیرفعال کردن")],
    )
    new_active = action == "1"
    if new_active == hall.active:
        show_warning(f"سالن «{hall.name}» از قبل {hall.status_label} است.")
        return
    services.halls.set_active(hall.id, new_active)
    show_success(f"سالن «{hall.name}» {'فعال' if new_active else 'غیرفعال'} شد.")


# ===========================================================================
# Classes management
# ===========================================================================


def manage_classes_menu(services: Services) -> None:
    while True:
        show_header("مدیریت کلاس‌های گروهی")
        print("  1) ایجاد کلاس")
        print("  2) ویرایش کلاس")
        print("  3) فعال/غیرفعال کردن کلاس")
        print("  4) مشاهده کلاس‌ها")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            run_flow(_create_class_flow, services)
        elif choice == "2":
            run_flow(_edit_class_flow, services)
        elif choice == "3":
            run_flow(_toggle_class_flow, services)
        elif choice == "4":
            _view_classes_flow(services)
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _print_classes_table(services: Services) -> None:
    rows = []
    for group_class in services.classes.list_classes():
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
                services.classes.remaining_capacity(group_class),
                group_class.status_label,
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
            "وضعیت",
        ],
        rows,
    )


def _view_classes_flow(services: Services) -> None:
    show_header("مشاهده کلاس‌ها")
    _print_classes_table(services)
    pause()


def _pick_class(services: Services, label: str = "شناسه کلاس") -> GroupClass:
    while True:
        class_id = ask_int(label)
        try:
            return services.classes.get_class(class_id)
        except NotFoundError as exc:
            show_error(str(exc))


def _pick_active_coach(services: Services) -> str:
    coaches = [
        user
        for user in services.users.list_users()
        if user.role == ROLE_COACH and user.active
    ]
    if not coaches:
        raise NotFoundError("هیچ مربی فعالی وجود ندارد؛ ابتدا یک مربی فعال ایجاد کنید.")
    print_table(
        ["نام کاربری", "نام", "ایمیل"],
        [(coach.username, coach.name, coach.email) for coach in coaches],
    )
    usernames = {coach.username for coach in coaches}
    while True:
        username = ask_text("نام کاربری مربی")
        if username in usernames:
            return username
        show_error("مربی فعالی با این نام کاربری یافت نشد.")


def _pick_active_hall(services: Services) -> int:
    halls = [hall for hall in services.halls.list_halls() if hall.active]
    if not halls:
        raise NotFoundError("هیچ سالن فعالی وجود ندارد؛ ابتدا یک سالن فعال ایجاد کنید.")
    print_table(
        ["شناسه", "نام سالن", "ظرفیت", "وضعیت"],
        [(hall.id, hall.name, hall.capacity, hall.status_label) for hall in halls],
    )
    ids = {hall.id for hall in halls}
    while True:
        hall_id = ask_int("شناسه سالن")
        if hall_id in ids:
            return hall_id
        show_error("سالن فعالی با این شناسه یافت نشد.")


def _pick_day() -> str:
    options = [(str(index + 1), day) for index, day in enumerate(WEEK_DAYS)]
    choice = ask_choice("روز هفته را انتخاب کنید:", options)
    return WEEK_DAYS[int(choice) - 1]


def _ask_optional_coach(services: Services, current_username: str) -> str | None:
    coaches = [
        user
        for user in services.users.list_users()
        if user.role == ROLE_COACH and user.active
    ]
    usernames = {coach.username for coach in coaches}
    print_table(
        ["نام کاربری", "نام"],
        [(coach.username, coach.name) for coach in coaches],
    )
    while True:
        value = read_line(
            f"نام کاربری مربی جدید (فعلی: {current_username}؛ Enter = بدون تغییر)"
        )
        if value == "":
            return None
        if value in usernames:
            return value
        show_error("مربی فعالی با این نام کاربری پیدا نشد.")


def _ask_optional_hall(services: Services, current_id: int) -> int | None:
    halls = [hall for hall in services.halls.list_halls() if hall.active]
    ids = {hall.id for hall in halls}
    print_table(
        ["شناسه", "نام سالن", "ظرفیت"],
        [(hall.id, hall.name, hall.capacity) for hall in halls],
    )
    while True:
        value = read_line(
            f"شناسه سالن جدید (فعلی: {current_id}؛ Enter = بدون تغییر)"
        )
        if value == "":
            return None
        if re.fullmatch(r"\d+", value) and int(value) in ids:
            return int(value)
        show_error("سالن فعالی با این شناسه پیدا نشد.")


def _ask_optional_day(current_day: str) -> str | None:
    options = [(str(index + 1), day) for index, day in enumerate(WEEK_DAYS)]
    for key, label in options:
        print(f"  {key}) {label}")
    valid_keys = {key for key, _ in options}
    while True:
        value = read_line(f"روز هفته (فعلی: {current_day}؛ Enter = بدون تغییر)")
        if value == "":
            return None
        if value in valid_keys:
            return WEEK_DAYS[int(value) - 1]
        show_error("گزینهٔ نامعتبر است؛ عددی بین ۱ تا ۷ وارد کنید یا Enter بزنید.")


def _ask_optional_positive_int(label: str, current: int) -> int | None:
    while True:
        value = read_line(f"{label} (فعلی: {current}؛ Enter = بدون تغییر)")
        if value == "":
            return None
        if re.fullmatch(r"\d+", value) and int(value) > 0:
            return int(value)
        show_error("لطفاً یک عدد صحیح بزرگ‌تر از صفر وارد کنید.")


def _create_class_flow(services: Services) -> None:
    show_header("ایجاد کلاس گروهی")
    title = ask_text(
        "عنوان کلاس", validator=lambda value: validators.validate_title(value, "عنوان کلاس")
    )
    print("نمونه‌های نوع ورزش: " + "، ".join(SPORT_TYPES))
    sport = ask_text(
        "نوع ورزش", validator=lambda value: validators.validate_title(value, "نوع ورزش")
    )
    show_message("\nمربیان فعال:")
    coach_username = _pick_active_coach(services)
    show_message("\nسالن‌های فعال:")
    hall_id = _pick_active_hall(services)
    day = _pick_day()
    time_text = ask_text("ساعت کلاس (مثال: 18:30)", validator=validators.validate_time)
    capacity = ask_int("ظرفیت کلاس (نفر)")

    group_class = services.classes.create_class(
        title, sport, coach_username, hall_id, day, time_text, capacity
    )
    show_success(
        f"کلاس «{group_class.title}» با شناسه {group_class.id} ایجاد شد."
    )


def _edit_class_flow(services: Services) -> None:
    show_header("ویرایش کلاس")
    _print_classes_table(services)
    group_class = _pick_class(services)
    show_message(f"در حال ویرایش کلاس «{group_class.title}» (شناسه {group_class.id})")

    title = ask_optional_text(
        "عنوان جدید",
        group_class.title,
        validator=lambda value: validators.validate_title(value, "عنوان کلاس"),
    )
    sport = ask_optional_text(
        "نوع ورزش جدید",
        group_class.sport,
        validator=lambda value: validators.validate_title(value, "نوع ورزش"),
    )
    coach_username = _ask_optional_coach(services, group_class.coach_username)
    hall_id = _ask_optional_hall(services, group_class.hall_id)
    day = _ask_optional_day(group_class.day)
    time_text = ask_optional_text(
        "ساعت جدید (مثال: 18:30)",
        group_class.time,
        validator=validators.validate_time,
    )
    capacity = _ask_optional_positive_int("ظرفیت جدید", group_class.capacity)

    if all(
        value is None
        for value in (title, sport, coach_username, hall_id, day, time_text, capacity)
    ):
        show_warning("هیچ تغییری اعمال نشد.")
        return

    updated = services.classes.edit_class(
        group_class.id,
        title=title,
        sport=sport,
        coach_username=coach_username,
        hall_id=hall_id,
        day=day,
        time=time_text,
        capacity=capacity,
    )
    show_success(f"کلاس «{updated.title}» به‌روزرسانی شد.")


def _toggle_class_flow(services: Services) -> None:
    show_header("فعال/غیرفعال کردن کلاس")
    _print_classes_table(services)
    group_class = _pick_class(services)
    action = ask_choice(
        f"وضعیت فعلی «{group_class.title}»: {group_class.status_label}. چه کاری انجام شود؟",
        [("1", "فعال کردن"), ("2", "غیرفعال کردن")],
    )
    new_active = action == "1"
    if new_active == group_class.active:
        show_warning(f"کلاس «{group_class.title}» از قبل {group_class.status_label} است.")
        return
    services.classes.set_active(group_class.id, new_active)
    show_success(
        f"کلاس «{group_class.title}» {'فعال' if new_active else 'غیرفعال'} شد."
    )


# ===========================================================================
# Subscriptions & payments
# ===========================================================================


def manage_subscriptions_menu(services: Services) -> None:
    while True:
        show_header("مدیریت اشتراک‌ها و پرداخت‌ها")
        print("  1) ثبت اشتراک برای عضو")
        print("  2) مشاهده پرداخت‌ها")
        print("  3) مشاهده وضعیت اشتراک اعضا")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            run_flow(_register_subscription_flow, services)
        elif choice == "2":
            _view_payments_flow(services)
        elif choice == "3":
            _view_subscription_statuses_flow(services)
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _register_subscription_flow(services: Services) -> None:
    show_header("ثبت اشتراک برای عضو")
    members = [user for user in services.users.list_users() if user.role == ROLE_MEMBER]
    if not members:
        raise NotFoundError("هیچ عضوی در سیستم وجود ندارد.")
    print_table(
        ["نام کاربری", "نام", "وضعیت حساب"],
        [(member.username, member.name, member.status_label) for member in members],
    )
    usernames = {member.username for member in members}
    while True:
        username = ask_text("نام کاربری عضو")
        if username in usernames:
            break
        show_error("عضوی با این نام کاربری یافت نشد.")

    options = [
        (key, f"{plan['title']} - {plan['days']} روز - {plan['price']:,} تومان")
        for key, plan in SUBSCRIPTION_PLANS.items()
    ]
    plan_key = ask_choice("نوع اشتراک را انتخاب کنید:", options)
    plan = SUBSCRIPTION_PLANS[plan_key]
    amount = ask_amount("مبلغ اشتراک (تومان)", default=int(plan["price"]))

    payment = services.subscriptions.register_by_admin(username, plan_key, amount)
    show_success(
        f"اشتراک «{payment.plan_title}» برای «{username}» ثبت شد.\n"
        f"  مبلغ: {payment.amount:,} تومان | شماره پیگیری: {payment.tracking_code}\n"
        f"  تاریخ شروع: {payment.start_date} | تاریخ پایان: {payment.end_date}"
    )


def _view_payments_flow(services: Services) -> None:
    show_header("مشاهده پرداخت‌ها")
    rows = []
    for payment in services.subscriptions.list_payments():
        member = services.db.find_member(payment.member_username)
        member_name = member.name if member else payment.member_username
        rows.append(
            (
                member_name,
                payment.plan_title,
                f"{payment.amount:,}",
                payment.payment_date,
                payment.start_date,
                payment.end_date,
                payment.tracking_code,
            )
        )
    print_table(
        [
            "نام عضو",
            "نوع اشتراک",
            "مبلغ (تومان)",
            "تاریخ پرداخت",
            "تاریخ شروع",
            "تاریخ پایان",
            "شماره پیگیری",
        ],
        rows,
    )
    pause()


def _view_subscription_statuses_flow(services: Services) -> None:
    show_header("وضعیت اشتراک اعضا")
    rows = []
    for member, _key, label, latest in services.subscriptions.member_statuses():
        rows.append(
            (
                member.name,
                member.username,
                latest.plan_title if latest else "-",
                latest.start_date if latest else "-",
                latest.end_date if latest else "-",
                label,
            )
        )
    print_table(
        ["نام عضو", "نام کاربری", "نوع اشتراک", "تاریخ شروع", "تاریخ پایان", "وضعیت اشتراک"],
        rows,
    )
    pause()


# ===========================================================================
# Reports
# ===========================================================================


def reports_menu(services: Services) -> None:
    while True:
        show_header("گزارش‌ها")
        print("  1) گزارش کلی")
        print("  2) گزارش‌های پیشرفته (امتیازی)")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            _general_report_flow(services)
        elif choice == "2":
            _advanced_report_flow(services)
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _general_report_flow(services: Services) -> None:
    show_header("گزارش کلی باشگاه")
    summary = services.reports.summary()
    print(f"  تعداد اعضای فعال: {summary['active_members']}")
    print(f"  تعداد مربیان فعال: {summary['active_coaches']}")
    print(f"  تعداد کلاس‌های فعال: {summary['active_classes']}")
    print(f"  درآمد کل: {summary['total_revenue']:,} تومان")
    pause()


def _advanced_report_flow(services: Services) -> None:
    show_header("گزارش‌های پیشرفته")
    show_message("\n— تعداد ثبت‌نام هر کلاس —")
    rows = [
        (group_class.title, active, total)
        for group_class, active, total in services.reports.registrations_per_class()
    ]
    print_table(["عنوان کلاس", "ثبت‌نام فعال", "کل ثبت‌نام‌ها"], rows)

    show_message("\n— درآمد به تفکیک نوع اشتراک —")
    rows = [
        (title, f"{amount:,}")
        for title, amount in services.reports.revenue_by_plan().items()
    ]
    print_table(["نوع اشتراک", "درآمد (تومان)"], rows)

    show_message("\n— پرتعدادترین کلاس —")
    most_popular, count = services.reports.most_popular_class()
    if most_popular is None:
        print("  هنوز هیچ ثبت‌نامی برای کلاس‌ها وجود ندارد.")
    else:
        print(f"  «{most_popular.title}» با {count} ثبت‌نام فعال")
    pause()
