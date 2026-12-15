"""Coach panel: view own classes and manage members' training programs."""
from __future__ import annotations

from app import validators
from app.exceptions import NotFoundError
from app.models import Exercise, GroupClass, Member, User
from app.services import Services
from app.ui.common import (
    ask_int,
    ask_optional_int,
    ask_optional_text,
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
    while True:
        show_header(f"پنل مربی - خوش آمدید {current_user.name}")
        print("  1) مشاهده کلاس‌های خود")
        print("  2) مدیریت برنامه تمرینی اعضا")
        print("  3) خروج")
        choice = read_menu_choice()
        if choice == "1":
            _view_my_classes_flow(services, current_user)
        elif choice == "2":
            run_flow(_manage_programs_flow, services, current_user)
        elif choice == "3":
            show_message("خروج از پنل مربی...")
            return
        else:
            show_error("گزینهٔ نامعتبر است؛ لطفاً یکی از شماره‌های منو را وارد کنید.")


# ===========================================================================
# View own classes
# ===========================================================================


def _view_my_classes_flow(services: Services, coach: User) -> None:
    show_header("کلاس‌های من")
    classes = services.programs.coach_classes(coach.username)
    if not classes:
        show_warning("هیچ کلاسی به شما اختصاص داده نشده است.")
        pause()
        return

    rows = []
    for group_class in classes:
        hall = services.db.find_hall(group_class.hall_id)
        members = services.programs.class_members(group_class.id)
        member_names = "، ".join(member.name for member in members) if members else "-"
        rows.append(
            (
                group_class.title,
                group_class.sport,
                group_class.day,
                group_class.time,
                hall.name if hall else group_class.hall_id,
                group_class.capacity,
                member_names,
            )
        )
    print_table(
        ["عنوان", "نوع ورزش", "روز", "ساعت", "سالن", "ظرفیت", "اعضای ثبت‌نام‌شده"],
        rows,
    )
    pause()


# ===========================================================================
# Training program management
# ===========================================================================


def _manage_programs_flow(services: Services, coach: User) -> None:
    show_header("مدیریت برنامه تمرینی اعضا")
    classes = services.programs.coach_classes(coach.username)
    if not classes:
        raise NotFoundError("هیچ کلاسی به شما اختصاص داده نشده است.")
    print_table(
        ["شناسه", "عنوان", "نوع ورزش", "روز", "ساعت", "وضعیت"],
        [
            (
                group_class.id,
                group_class.title,
                group_class.sport,
                group_class.day,
                group_class.time,
                group_class.status_label,
            )
            for group_class in classes
        ],
    )
    class_ids = {group_class.id for group_class in classes}
    while True:
        class_id = ask_int("شناسه کلاس")
        if class_id in class_ids:
            break
        show_error("کلاسی با این شناسه در فهرست کلاس‌های شما نیست.")
    group_class = services.classes.get_class(class_id)

    members = services.programs.class_members(class_id)
    if not members:
        show_warning("هیچ عضوی در این کلاس ثبت‌نام نکرده است.")
        pause()
        return
    print_table(
        ["نام کاربری", "نام"],
        [(member.username, member.name) for member in members],
    )
    usernames = {member.username for member in members}
    while True:
        username = ask_text("نام کاربری عضو")
        if username in usernames:
            break
        show_error("این عضو در کلاس انتخاب‌شده ثبت‌نام نکرده است.")
    member = services.db.find_member(username)
    if member is None:
        raise NotFoundError("عضو یافت نشد.")
    _program_editor(services, coach, group_class, member)


def _print_exercises(exercises: list[Exercise]) -> None:
    if not exercises:
        print("  (هنوز حرکتی ثبت نشده است)")
        return
    rows = [
        (
            index + 1,
            exercise.name,
            exercise.sets,
            exercise.reps,
            exercise.rest_seconds,
            exercise.description or "-",
        )
        for index, exercise in enumerate(exercises)
    ]
    print_table(
        ["ردیف", "نام حرکت", "تعداد ست", "تعداد تکرار", "استراحت (ثانیه)", "توضیحات"],
        rows,
    )


def _program_editor(
    services: Services, coach: User, group_class: GroupClass, member: Member
) -> None:
    while True:
        show_header(f"برنامه تمرینی «{member.name}» - کلاس «{group_class.title}»")
        program = services.programs.get_program(group_class.id, member.username)
        exercises = list(program.exercises) if program is not None else []
        _print_exercises(exercises)
        print("  1) افزودن حرکت")
        print("  2) ویرایش حرکت")
        print("  3) حذف حرکت")
        print("  0) بازگشت")
        choice = read_menu_choice()
        if choice == "1":
            run_flow(
                _add_exercise_flow, services, coach, group_class, member, exercises
            )
        elif choice == "2":
            run_flow(
                _edit_exercise_flow, services, coach, group_class, member, exercises
            )
        elif choice == "3":
            run_flow(
                _delete_exercise_flow, services, coach, group_class, member, exercises
            )
        elif choice == "0":
            return
        else:
            show_error("گزینهٔ نامعتبر است.")


def _ask_exercise_fields(services: Services) -> Exercise:
    name = ask_text(
        "نام حرکت", validator=lambda value: validators.validate_title(value, "نام حرکت")
    )
    sets = ask_int("تعداد ست")
    reps = ask_int("تعداد تکرار")
    rest = ask_int("زمان استراحت (ثانیه)", allow_zero=True, default_zero=True)
    description = ask_text(
        "توضیح حرکت (اختیاری؛ Enter = بدون توضیح)",
        allow_empty=True,
        validator=validators.validate_non_empty_text,
    )
    return services.programs.validate_exercise(name, sets, reps, rest, description)


def _add_exercise_flow(
    services: Services,
    coach: User,
    group_class: GroupClass,
    member: Member,
    exercises: list[Exercise],
) -> None:
    show_header("افزودن حرکت")
    exercise = _ask_exercise_fields(services)
    services.programs.save_program(
        coach.username, group_class.id, member.username, exercises + [exercise]
    )
    show_success(f"حرکت «{exercise.name}» به برنامه تمرینی اضافه شد.")


def _pick_exercise_index(count: int) -> int:
    number = ask_int(f"شماره حرکت (۱ تا {count})", min_value=1, max_value=count)
    return number - 1


def _edit_exercise_flow(
    services: Services,
    coach: User,
    group_class: GroupClass,
    member: Member,
    exercises: list[Exercise],
) -> None:
    show_header("ویرایش حرکت")
    if not exercises:
        show_warning("هنوز حرکتی برای ویرایش وجود ندارد.")
        return
    _print_exercises(exercises)
    index = _pick_exercise_index(len(exercises))
    current = exercises[index]

    name = ask_optional_text(
        "نام حرکت جدید",
        current.name,
        validator=lambda value: validators.validate_title(value, "نام حرکت"),
    )
    sets = ask_optional_int("تعداد ست جدید", current.sets)
    reps = ask_optional_int("تعداد تکرار جدید", current.reps)
    rest = ask_optional_int(
        "زمان استراحت جدید (ثانیه)", current.rest_seconds, minimum=0, allow_back=False
    )
    description = ask_optional_text(
        "توضیح جدید",
        current.description,
        validator=validators.validate_non_empty_text,
    )

    if name is None and sets is None and reps is None and rest is None and description is None:
        show_warning("هیچ تغییری اعمال نشد.")
        return

    updated_exercise = services.programs.validate_exercise(
        name if name is not None else current.name,
        sets if sets is not None else current.sets,
        reps if reps is not None else current.reps,
        rest if rest is not None else current.rest_seconds,
        description if description is not None else current.description,
    )
    updated_list = list(exercises)
    updated_list[index] = updated_exercise
    services.programs.save_program(
        coach.username, group_class.id, member.username, updated_list
    )
    show_success(f"حرکت «{updated_exercise.name}» به‌روزرسانی شد.")


def _delete_exercise_flow(
    services: Services,
    coach: User,
    group_class: GroupClass,
    member: Member,
    exercises: list[Exercise],
) -> None:
    show_header("حذف حرکت")
    if not exercises:
        show_warning("هنوز حرکتی برای حذف وجود ندارد.")
        return
    if len(exercises) == 1:
        show_warning(
            "برنامه تمرینی باید حداقل یک حرکت داشته باشد؛ تنها حرکت باقی‌مانده قابل حذف نیست."
        )
        return
    _print_exercises(exercises)
    index = _pick_exercise_index(len(exercises))
    removed = exercises[index]
    updated_list = [exercise for i, exercise in enumerate(exercises) if i != index]
    services.programs.save_program(
        coach.username, group_class.id, member.username, updated_list
    )
    show_success(f"حرکت «{removed.name}» از برنامه تمرینی حذف شد.")
