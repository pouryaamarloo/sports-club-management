"""Training programs managed by coaches for members of their classes."""
from __future__ import annotations

from datetime import datetime

from app import validators
from app.decorators import log_action
from app.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from app.generators import iter_class_members, iter_coach_classes
from app.models import Exercise, GroupClass, Member, TrainingProgram
from app.storage import Database


class ProgramService:
    def __init__(self, db: Database) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def coach_classes(self, coach_username: str) -> list[GroupClass]:
        return sorted(
            iter_coach_classes(self.db.classes, coach_username),
            key=lambda group_class: group_class.id,
        )

    def class_members(self, class_id: int) -> list[Member]:
        return sorted(
            iter_class_members(self.db.users, self.db.registrations, class_id),
            key=lambda member: member.username,
        )

    def get_program(
        self, class_id: int, member_username: str
    ) -> TrainingProgram | None:
        return self.db.find_program(int(class_id), member_username)

    def member_programs(
        self, member_username: str
    ) -> list[tuple[GroupClass, TrainingProgram]]:
        result: list[tuple[GroupClass, TrainingProgram]] = []
        for program in self.db.programs:
            if program.member_username != member_username or not program.exercises:
                continue
            group_class = self.db.find_class(program.class_id)
            if group_class is not None:
                result.append((group_class, program))
        return result

    # ------------------------------------------------------------------
    # Authorization
    # ------------------------------------------------------------------

    def _authorize(
        self, coach_username: str, class_id: int, member_username: str
    ) -> tuple[GroupClass, Member]:
        group_class = self.db.find_class(int(class_id))
        if group_class is None:
            raise NotFoundError(f"کلاسی با شناسه {class_id} یافت نشد.")
        if group_class.coach_username != coach_username:
            raise PermissionDeniedError("این کلاس متعلق به شما نیست.")
        member = self.db.find_member(member_username)
        if member is None:
            raise NotFoundError("عضو یافت نشد.")
        is_registered = any(
            registration.class_id == group_class.id
            and registration.member_username == member_username
            and registration.active
            for registration in self.db.registrations
        )
        if not is_registered:
            raise ValidationError("این عضو در کلاس انتخابی ثبت‌نام نکرده است.")
        return group_class, member

    # ------------------------------------------------------------------
    # Validation / mutations
    # ------------------------------------------------------------------

    @staticmethod
    def validate_exercise(
        name: str,
        sets: str | int,
        reps: str | int,
        rest_seconds: str | int,
        description: str = "",
    ) -> Exercise:
        name = validators.validate_title(name, "نام حرکت")
        sets_int = validators.validate_positive_int(sets, "تعداد ست")
        reps_int = validators.validate_positive_int(reps, "تعداد تکرار")
        rest_int = validators.validate_non_negative_int(rest_seconds, "زمان استراحت")
        description = description.strip()
        if len(description) > 200:
            raise ValidationError("توضیح حرکت حداکثر می‌تواند ۲۰۰ کاراکتر باشد.")
        return Exercise(
            name=name,
            sets=sets_int,
            reps=reps_int,
            rest_seconds=rest_int,
            description=description,
        )

    @log_action("ذخیره برنامه تمرینی")
    def save_program(
        self,
        coach_username: str,
        class_id: int,
        member_username: str,
        exercises: list[Exercise],
    ) -> TrainingProgram:
        self._authorize(coach_username, class_id, member_username)
        if not exercises:
            raise ValidationError("برنامه تمرینی باید حداقل یک حرکت داشته باشد.")

        now = datetime.now().strftime("%Y-%m-%d %H:%M")
        program = self.db.find_program(int(class_id), member_username)
        if program is None:
            program = TrainingProgram(
                class_id=int(class_id),
                member_username=member_username,
                exercises=list(exercises),
                updated_at=now,
            )
            self.db.programs.append(program)
        else:
            program.exercises = list(exercises)
            program.updated_at = now
        self.db.save_programs()
        return program
