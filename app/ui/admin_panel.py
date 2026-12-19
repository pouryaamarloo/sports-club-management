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
        show_header(f"Admin Panel - Welcome {current_user.name}")
        print("  1) Manage Users")
        print("  2) Manage Halls")
        print("  3) Manage Group Classes")
        print("  4) Manage Subscriptions & Payments")
        print("  5) View Reports")
        print("  6) Exit")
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
            show_message("Exiting admin panel...")
            return
        else:
            show_error("Invalid option; please enter a menu number.")


# ===========================================================================
# Users management
# ===========================================================================


def manage_users_menu(services: Services) -> None:
    while True:
        show_header("Manage Users")
        print("  1) Add User")
        print("  2) Edit User")
        print("  3) Activate/Deactivate User Account")
        print("  4) View Users")
        print("  5) View and Save Club Users Report File (Bonus)")
        print("  0) Back")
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
            show_error("Invalid option.")


def _print_users_table(services: Services) -> None:
    rows = [
        (user.name, user.username, user.role_label, user.email, user.status_label)
        for user in services.users.list_users()
    ]
    print_table(["Name", "Username", "Role", "Email", "Account Status"], rows)


def _view_users_flow(services: Services) -> None:
    show_header("View Users")
    _print_users_table(services)
    pause()


def _add_user_flow(services: Services) -> None:
    show_header("Add User")
    role_key = ask_choice("Choose the user role:", [("1", "Coach"), ("2", "Member")])
    role = ROLE_COACH if role_key == "1" else ROLE_MEMBER
    name = ask_text("Full name", validator=validators.validate_name)
    username = ask_text("Username", validator=validators.validate_username)
    password = ask_text(
        "Password (at least one English letter, one digit, and one of @ or &)",
        validator=validators.validate_password,
    )
    email = ask_text("Email", validator=validators.validate_email)
    active = ask_yes_no("Should the account be active?", default=True)
    user = services.users.add_user(role, name, username, password, email, active)
    show_success(
        f"User '{user.name}' with username '{user.username}' ({user.role_label}) was added."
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
            show_error("The admin account cannot be changed from this section.")
            continue
        return user


def _edit_user_flow(services: Services) -> None:
    show_header("Edit User")
    _print_users_table(services)
    user = _pick_manageable_user(services, "Username of the user to edit")
    show_message(f"Editing: {user.name} ({user.role_label})")

    name = ask_optional_text("New name", user.name, validator=validators.validate_name)
    password = ask_optional_text(
        "New password", "", validator=validators.validate_password
    )
    email = ask_optional_text("New email", user.email, validator=validators.validate_email)
    active = ask_optional_bool("Active status", user.active)

    if name is None and password is None and email is None and active is None:
        show_warning("No changes were applied.")
        return
    updated = services.users.edit_user(
        user.username, name=name, password=password, email=email, active=active
    )
    show_success(f"User '{updated.name}' information was updated.")


def _toggle_user_flow(services: Services) -> None:
    show_header("Activate/Deactivate User Account")
    _print_users_table(services)
    user = _pick_manageable_user(services, "Username of the user")
    action = ask_choice(
        f"Current status of '{user.name}': {user.status_label}. What would you like to do?",
        [("1", "Activate"), ("2", "Deactivate")],
    )
    new_active = action == "1"
    if new_active == user.active:
        show_warning(f"Account '{user.name}' is already {user.status_label}.")
        return
    services.users.set_active(user.username, new_active)
    show_success(
        f"Account '{user.name}' was {'activated' if new_active else 'deactivated'}."
    )


def _export_members_flow(services: Services) -> None:
    show_header("Save Club Users Report File: Members, Coaches, and Admin (Bonus)")
    path, content = services.users.export_members_report()
    show_success(f"Report file saved: {path}")
    print()
    print(content)
    pause()


# ===========================================================================
# Halls management
# ===========================================================================


def manage_halls_menu(services: Services) -> None:
    while True:
        show_header("Manage Halls")
        print("  1) Add Hall")
        print("  2) Edit Hall")
        print("  3) Activate/Deactivate Hall")
        print("  4) View Halls")
        print("  0) Back")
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
            show_error("Invalid option.")


def _print_halls_table(services: Services) -> None:
    rows = [
        (hall.id, hall.name, hall.capacity, hall.equipment_label, hall.status_label)
        for hall in services.halls.list_halls()
    ]
    print_table(["ID", "Hall Name", "Capacity", "Equipment", "Status"], rows)


def _view_halls_flow(services: Services) -> None:
    show_header("View Halls")
    _print_halls_table(services)
    pause()


def _pick_hall(services: Services, label: str = "Hall ID") -> Hall:
    while True:
        hall_id = ask_int(label)
        try:
            return services.halls.get_hall(hall_id)
        except NotFoundError as exc:
            show_error(str(exc))


def _add_hall_flow(services: Services) -> None:
    show_header("Add Hall")
    name = ask_text(
        "Hall name", validator=lambda value: validators.validate_title(value, "Hall name")
    )
    capacity = ask_int("Hall capacity (people)")
    equipment = ask_text(
        "Equipment (comma-separated; example: Treadmill, Dumbbell, Bicycle)",
        validator=validators.validate_equipment,
    )
    active = ask_yes_no("Should the hall be active?", default=True)
    hall = services.halls.add_hall(name, capacity, equipment, active)
    show_success(
        f"Hall '{hall.name}' with capacity {hall.capacity} people was added."
    )


def _edit_hall_flow(services: Services) -> None:
    show_header("Edit Hall")
    _print_halls_table(services)
    hall = _pick_hall(services)

    name = ask_optional_text(
        "New name", hall.name, validator=lambda value: validators.validate_title(value, "Hall name")
    )
    capacity = ask_optional_text(
        "New capacity",
        str(hall.capacity),
        validator=lambda value: validators.validate_positive_int(value, "Hall capacity"),
    )
    equipment = ask_optional_text(
        "New equipment (comma-separated)",
        hall.equipment_label,
        validator=validators.validate_equipment,
    )

    if name is None and capacity is None and equipment is None:
        show_warning("No changes were applied.")
        return
    updated = services.halls.edit_hall(
        hall.id, name=name, capacity=capacity, equipment=equipment
    )
    show_success(f"Hall '{updated.name}' information was updated.")


def _toggle_hall_flow(services: Services) -> None:
    show_header("Activate/Deactivate Hall")
    _print_halls_table(services)
    hall = _pick_hall(services)
    action = ask_choice(
        f"Current status of '{hall.name}': {hall.status_label}. What would you like to do?",
        [("1", "Activate"), ("2", "Deactivate")],
    )
    new_active = action == "1"
    if new_active == hall.active:
        show_warning(f"Hall '{hall.name}' is already {hall.status_label}.")
        return
    services.halls.set_active(hall.id, new_active)
    show_success(
        f"Hall '{hall.name}' was {'activated' if new_active else 'deactivated'}."
    )


# ===========================================================================
# Classes management
# ===========================================================================


def manage_classes_menu(services: Services) -> None:
    while True:
        show_header("Manage Group Classes")
        print("  1) Create Class")
        print("  2) Edit Class")
        print("  3) Activate/Deactivate Class")
        print("  4) View Classes")
        print("  0) Back")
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
            show_error("Invalid option.")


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
            "ID",
            "Title",
            "Sport",
            "Coach",
            "Hall",
            "Day",
            "Time",
            "Total Capacity",
            "Remaining Capacity",
            "Status",
        ],
        rows,
    )


def _view_classes_flow(services: Services) -> None:
    show_header("View Classes")
    _print_classes_table(services)
    pause()


def _pick_class(services: Services, label: str = "Class ID") -> GroupClass:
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
        raise NotFoundError("There are no active coaches; please create an active coach first.")
    print_table(
        ["Username", "Name", "Email"],
        [(coach.username, coach.name, coach.email) for coach in coaches],
    )
    usernames = {coach.username for coach in coaches}
    while True:
        username = ask_text("Coach username")
        if username in usernames:
            return username
        show_error("No active coach found with this username.")


def _pick_active_hall(services: Services) -> int:
    halls = [hall for hall in services.halls.list_halls() if hall.active]
    if not halls:
        raise NotFoundError("There are no active halls; please create an active hall first.")
    print_table(
        ["ID", "Hall Name", "Capacity", "Status"],
        [(hall.id, hall.name, hall.capacity, hall.status_label) for hall in halls],
    )
    ids = {hall.id for hall in halls}
    while True:
        hall_id = ask_int("Hall ID")
        if hall_id in ids:
            return hall_id
        show_error("No active hall found with this ID.")


def _pick_day() -> str:
    options = [(str(index + 1), day) for index, day in enumerate(WEEK_DAYS)]
    choice = ask_choice("Choose the day of the week:", options)
    return WEEK_DAYS[int(choice) - 1]


def _ask_optional_coach(services: Services, current_username: str) -> str | None:
    coaches = [
        user
        for user in services.users.list_users()
        if user.role == ROLE_COACH and user.active
    ]
    usernames = {coach.username for coach in coaches}
    print_table(
        ["Username", "Name"],
        [(coach.username, coach.name) for coach in coaches],
    )
    while True:
        value = read_line(
            f"New coach username (current: {current_username}; Enter = keep unchanged)"
        )
        if value == "":
            return None
        if value in usernames:
            return value
        show_error("No active coach found with this username.")


def _ask_optional_hall(services: Services, current_id: int) -> int | None:
    halls = [hall for hall in services.halls.list_halls() if hall.active]
    ids = {hall.id for hall in halls}
    print_table(
        ["ID", "Hall Name", "Capacity"],
        [(hall.id, hall.name, hall.capacity) for hall in halls],
    )
    while True:
        value = read_line(
            f"New hall ID (current: {current_id}; Enter = keep unchanged)"
        )
        if value == "":
            return None
        if re.fullmatch(r"\d+", value) and int(value) in ids:
            return int(value)
        show_error("No active hall found with this ID.")


def _ask_optional_day(current_day: str) -> str | None:
    options = [(str(index + 1), day) for index, day in enumerate(WEEK_DAYS)]
    for key, label in options:
        print(f"  {key}) {label}")
    valid_keys = {key for key, _ in options}
    while True:
        value = read_line(f"Day of the week (current: {current_day}; Enter = keep unchanged)")
        if value == "":
            return None
        if value in valid_keys:
            return WEEK_DAYS[int(value) - 1]
        show_error("Invalid option; enter a number between 1 and 7 or press Enter.")


def _ask_optional_positive_int(label: str, current: int) -> int | None:
    while True:
        value = read_line(f"{label} (current: {current}; Enter = keep unchanged)")
        if value == "":
            return None
        if re.fullmatch(r"\d+", value) and int(value) > 0:
            return int(value)
        show_error("Please enter an integer greater than zero.")


def _create_class_flow(services: Services) -> None:
    show_header("Create Group Class")
    title = ask_text(
        "Class title", validator=lambda value: validators.validate_title(value, "Class title")
    )
    print("Sport type examples: " + ", ".join(SPORT_TYPES))
    sport = ask_text(
        "Sport type", validator=lambda value: validators.validate_title(value, "Sport type")
    )
    show_message("\nActive coaches:")
    coach_username = _pick_active_coach(services)
    show_message("\nActive halls:")
    hall_id = _pick_active_hall(services)
    day = _pick_day()
    time_text = ask_text("Class time (example: 18:30)", validator=validators.validate_time)
    capacity = ask_int("Class capacity (people)")

    group_class = services.classes.create_class(
        title, sport, coach_username, hall_id, day, time_text, capacity
    )
    show_success(
        f"Class '{group_class.title}' with ID {group_class.id} was created."
    )


def _edit_class_flow(services: Services) -> None:
    show_header("Edit Class")
    _print_classes_table(services)
    group_class = _pick_class(services)
    show_message(f"Editing class '{group_class.title}' (ID {group_class.id})")

    title = ask_optional_text(
        "New title",
        group_class.title,
        validator=lambda value: validators.validate_title(value, "Class title"),
    )
    sport = ask_optional_text(
        "New sport type",
        group_class.sport,
        validator=lambda value: validators.validate_title(value, "Sport type"),
    )
    coach_username = _ask_optional_coach(services, group_class.coach_username)
    hall_id = _ask_optional_hall(services, group_class.hall_id)
    day = _ask_optional_day(group_class.day)
    time_text = ask_optional_text(
        "New time (example: 18:30)",
        group_class.time,
        validator=validators.validate_time,
    )
    capacity = _ask_optional_positive_int("New capacity", group_class.capacity)

    if all(
        value is None
        for value in (title, sport, coach_username, hall_id, day, time_text, capacity)
    ):
        show_warning("No changes were applied.")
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
    show_success(f"Class '{updated.title}' was updated.")


def _toggle_class_flow(services: Services) -> None:
    show_header("Activate/Deactivate Class")
    _print_classes_table(services)
    group_class = _pick_class(services)
    action = ask_choice(
        f"Current status of '{group_class.title}': {group_class.status_label}. "
        "What would you like to do?",
        [("1", "Activate"), ("2", "Deactivate")],
    )
    new_active = action == "1"
    if new_active == group_class.active:
        show_warning(
            f"Class '{group_class.title}' is already {group_class.status_label}."
        )
        return
    services.classes.set_active(group_class.id, new_active)
    show_success(
        f"Class '{group_class.title}' was {'activated' if new_active else 'deactivated'}."
    )


# ===========================================================================
# Subscriptions & payments
# ===========================================================================


def manage_subscriptions_menu(services: Services) -> None:
    while True:
        show_header("Manage Subscriptions & Payments")
        print("  1) Register Subscription for Member")
        print("  2) View Payments")
        print("  3) View Members' Subscription Status")
        print("  0) Back")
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
            show_error("Invalid option.")


def _register_subscription_flow(services: Services) -> None:
    show_header("Register Subscription for Member")
    members = [user for user in services.users.list_users() if user.role == ROLE_MEMBER]
    if not members:
        raise NotFoundError("There are no members in the system.")
    print_table(
        ["Username", "Name", "Account Status"],
        [(member.username, member.name, member.status_label) for member in members],
    )
    usernames = {member.username for member in members}
    while True:
        username = ask_text("Member username")
        if username in usernames:
            break
        show_error("No member found with this username.")

    options = [
        (key, f"{plan['title']} - {plan['days']} days - {plan['price']:,} Toman")
        for key, plan in SUBSCRIPTION_PLANS.items()
    ]
    plan_key = ask_choice("Choose the subscription type:", options)
    plan = SUBSCRIPTION_PLANS[plan_key]
    amount = ask_amount("Subscription amount (Toman)", default=int(plan["price"]))

    payment = services.subscriptions.register_by_admin(username, plan_key, amount)
    show_success(
        f"Subscription '{payment.plan_title}' registered for '{username}'.\n"
        f"  Amount: {payment.amount:,} Toman | Tracking code: {payment.tracking_code}\n"
        f"  Start date: {payment.start_date} | End date: {payment.end_date}"
    )


def _view_payments_flow(services: Services) -> None:
    show_header("View Payments")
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
            "Member Name",
            "Subscription Type",
            "Amount (Toman)",
            "Payment Date",
            "Start Date",
            "End Date",
            "Tracking Code",
        ],
        rows,
    )
    pause()


def _view_subscription_statuses_flow(services: Services) -> None:
    show_header("Members' Subscription Status")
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
        [
            "Member Name",
            "Username",
            "Subscription Type",
            "Start Date",
            "End Date",
            "Subscription Status",
        ],
        rows,
    )
    pause()


# ===========================================================================
# Reports
# ===========================================================================


def reports_menu(services: Services) -> None:
    while True:
        show_header("Reports")
        print("  1) General Report")
        print("  2) Advanced Reports (Bonus)")
        print("  0) Back")
        choice = read_menu_choice()
        if choice == "1":
            _general_report_flow(services)
        elif choice == "2":
            _advanced_report_flow(services)
        elif choice == "0":
            return
        else:
            show_error("Invalid option.")


def _general_report_flow(services: Services) -> None:
    show_header("General Club Report")
    summary = services.reports.summary()
    print(f"  Active members: {summary['active_members']}")
    print(f"  Active coaches: {summary['active_coaches']}")
    print(f"  Active classes: {summary['active_classes']}")
    print(f"  Total revenue: {summary['total_revenue']:,} Toman")
    pause()


def _advanced_report_flow(services: Services) -> None:
    show_header("Advanced Reports")
    show_message("\n— Registrations per Class —")
    rows = [
        (group_class.title, active, total)
        for group_class, active, total in services.reports.registrations_per_class()
    ]
    print_table(["Class Title", "Active Registrations", "Total Registrations"], rows)

    show_message("\n— Revenue by Subscription Type —")
    rows = [
        (title, f"{amount:,}")
        for title, amount in services.reports.revenue_by_plan().items()
    ]
    print_table(["Subscription Type", "Revenue (Toman)"], rows)

    show_message("\n— Most Popular Class —")
    most_popular, count = services.reports.most_popular_class()
    if most_popular is None:
        print("  No class registrations exist yet.")
    else:
        print(f"  '{most_popular.title}' with {count} active registration(s)")
    pause()
