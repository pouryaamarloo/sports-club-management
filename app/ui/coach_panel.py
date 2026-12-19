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
        show_header(f"Coach Panel - Welcome {current_user.name}")
        print("  1) View My Classes")
        print("  2) Manage Members' Training Programs")
        print("  3) Exit")
        choice = read_menu_choice()
        if choice == "1":
            _view_my_classes_flow(services, current_user)
        elif choice == "2":
            run_flow(_manage_programs_flow, services, current_user)
        elif choice == "3":
            show_message("Exiting coach panel...")
            return
        else:
            show_error("Invalid option; please enter a menu number.")


# ===========================================================================
# View own classes
# ===========================================================================


def _view_my_classes_flow(services: Services, coach: User) -> None:
    show_header("My Classes")
    classes = services.programs.coach_classes(coach.username)
    if not classes:
        show_warning("No classes have been assigned to you.")
        pause()
        return

    rows = []
    for group_class in classes:
        hall = services.db.find_hall(group_class.hall_id)
        members = services.programs.class_members(group_class.id)
        member_names = ", ".join(member.name for member in members) if members else "-"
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
        ["Title", "Sport", "Day", "Time", "Hall", "Capacity", "Registered Members"],
        rows,
    )
    pause()


# ===========================================================================
# Training program management
# ===========================================================================


def _manage_programs_flow(services: Services, coach: User) -> None:
    show_header("Manage Members' Training Programs")
    classes = services.programs.coach_classes(coach.username)
    if not classes:
        raise NotFoundError("No classes have been assigned to you.")
    print_table(
        ["ID", "Title", "Sport", "Day", "Time", "Status"],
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
        class_id = ask_int("Class ID")
        if class_id in class_ids:
            break
        show_error("No class with this ID is in your class list.")
    group_class = services.classes.get_class(class_id)

    members = services.programs.class_members(class_id)
    if not members:
        show_warning("No members are registered in this class.")
        pause()
        return
    print_table(
        ["Username", "Name"],
        [(member.username, member.name) for member in members],
    )
    usernames = {member.username for member in members}
    while True:
        username = ask_text("Member username")
        if username in usernames:
            break
        show_error("This member is not registered in the selected class.")
    member = services.db.find_member(username)
    if member is None:
        raise NotFoundError("Member not found.")
    _program_editor(services, coach, group_class, member)


def _print_exercises(exercises: list[Exercise]) -> None:
    if not exercises:
        print("  (No exercises have been added yet)")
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
        ["#", "Exercise Name", "Sets", "Reps", "Rest (seconds)", "Description"],
        rows,
    )


def _program_editor(
    services: Services, coach: User, group_class: GroupClass, member: Member
) -> None:
    while True:
        show_header(
            f"Training Program for '{member.name}' - Class '{group_class.title}'"
        )
        program = services.programs.get_program(group_class.id, member.username)
        exercises = list(program.exercises) if program is not None else []
        _print_exercises(exercises)
        print("  1) Add Exercise")
        print("  2) Edit Exercise")
        print("  3) Delete Exercise")
        print("  0) Back")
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
            show_error("Invalid option.")


def _ask_exercise_fields(services: Services) -> Exercise:
    name = ask_text(
        "Exercise name", validator=lambda value: validators.validate_title(value, "Exercise name")
    )
    sets = ask_int("Sets")
    reps = ask_int("Reps")
    rest = ask_int("Rest time (seconds)", allow_zero=True, default_zero=True)
    description = ask_text(
        "Exercise description (optional; Enter = no description)",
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
    show_header("Add Exercise")
    exercise = _ask_exercise_fields(services)
    services.programs.save_program(
        coach.username, group_class.id, member.username, exercises + [exercise]
    )
    show_success(f"Exercise '{exercise.name}' was added to the training program.")


def _pick_exercise_index(count: int) -> int:
    number = ask_int(f"Exercise number (1 to {count})", min_value=1, max_value=count)
    return number - 1


def _edit_exercise_flow(
    services: Services,
    coach: User,
    group_class: GroupClass,
    member: Member,
    exercises: list[Exercise],
) -> None:
    show_header("Edit Exercise")
    if not exercises:
        show_warning("There are no exercises to edit yet.")
        return
    _print_exercises(exercises)
    index = _pick_exercise_index(len(exercises))
    current = exercises[index]

    name = ask_optional_text(
        "New exercise name",
        current.name,
        validator=lambda value: validators.validate_title(value, "Exercise name"),
    )
    sets = ask_optional_int("New sets", current.sets)
    reps = ask_optional_int("New reps", current.reps)
    rest = ask_optional_int(
        "New rest time (seconds)", current.rest_seconds, minimum=0, allow_back=False
    )
    description = ask_optional_text(
        "New description",
        current.description,
        validator=validators.validate_non_empty_text,
    )

    if name is None and sets is None and reps is None and rest is None and description is None:
        show_warning("No changes were applied.")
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
    show_success(f"Exercise '{updated_exercise.name}' was updated.")


def _delete_exercise_flow(
    services: Services,
    coach: User,
    group_class: GroupClass,
    member: Member,
    exercises: list[Exercise],
) -> None:
    show_header("Delete Exercise")
    if not exercises:
        show_warning("There are no exercises to delete yet.")
        return
    if len(exercises) == 1:
        show_warning(
            "A training program must contain at least one exercise; "
            "the only remaining exercise cannot be deleted."
        )
        return
    _print_exercises(exercises)
    index = _pick_exercise_index(len(exercises))
    removed = exercises[index]
    updated_list = [exercise for i, exercise in enumerate(exercises) if i != index]
    services.programs.save_program(
        coach.username, group_class.id, member.username, updated_list
    )
    show_success(f"Exercise '{removed.name}' was removed from the training program.")
