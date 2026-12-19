"""Tests for training programs, reports, generators and audit logging."""
from __future__ import annotations

import unittest

from app import generators
from app.exceptions import NotFoundError, PermissionDeniedError, ValidationError
from app.storage import LOGS_FILE
from app.services.program_service import ProgramService
from tests.helpers import ServiceTestCase


class ProgramServiceTests(ServiceTestCase):
    def setUp(self) -> None:
        super().setUp()
        self.activate_subscription("member1")
        self.services.registrations.register("member1", 1)

    def _exercise(
        self, name: str = "Bench Press", sets: int = 3, reps: int = 10, rest: int = 60
    ):
        return ProgramService.validate_exercise(name, sets, reps, rest, "Exercise description")

    def test_coach_classes_and_class_members(self) -> None:
        coach1_classes = self.services.programs.coach_classes("coach1")
        self.assertEqual([item.id for item in coach1_classes], [1])
        coach2_classes = self.services.programs.coach_classes("coach2")
        self.assertEqual([item.id for item in coach2_classes], [2])
        members = self.services.programs.class_members(1)
        self.assertEqual([member.username for member in members], ["member1"])
        self.assertEqual(self.services.programs.class_members(2), [])

    def test_save_program_and_read_it_as_member(self) -> None:
        exercise = self._exercise()
        program = self.services.programs.save_program(
            "coach1", 1, "member1", [exercise]
        )
        self.assertEqual(program.class_id, 1)
        self.assertEqual(program.member_username, "member1")
        self.assertTrue(program.updated_at)
        self.assertEqual(len(program.exercises), 1)
        self.assertEqual(program.exercises[0].name, "Bench Press")

        second = self._exercise("Squat", 4, 12, 90)
        self.services.programs.save_program("coach1", 1, "member1", [exercise, second])
        stored = self.services.programs.get_program(1, "member1")
        self.assertIsNotNone(stored)
        assert stored is not None
        self.assertEqual([item.name for item in stored.exercises], ["Bench Press", "Squat"])
        # Only one program record per (class, member).
        self.assertEqual(len(self.db.programs), 1)

        programs = self.services.programs.member_programs("member1")
        self.assertEqual(len(programs), 1)
        group_class, member_program = programs[0]
        self.assertEqual(group_class.title, "Morning Bodybuilding")
        self.assertEqual(len(member_program.exercises), 2)
        self.assertEqual(self.services.programs.member_programs("member2"), [])

    def test_edit_program_replaces_exercises(self) -> None:
        first = self._exercise()
        second = self._exercise("Squat", 4, 12, 90)
        self.services.programs.save_program("coach1", 1, "member1", [first, second])
        edited = self._exercise("Dumbbell Bench Press", 5, 8, 120)
        self.services.programs.save_program("coach1", 1, "member1", [edited])
        stored = self.services.programs.get_program(1, "member1")
        assert stored is not None
        self.assertEqual(len(stored.exercises), 1)
        self.assertEqual(stored.exercises[0].name, "Dumbbell Bench Press")
        self.assertEqual(stored.exercises[0].sets, 5)

    def test_program_authorization(self) -> None:
        exercise = self._exercise()
        # Another coach's class is forbidden.
        with self.assertRaises(PermissionDeniedError):
            self.services.programs.save_program("coach2", 1, "member1", [exercise])
        # Unknown class.
        with self.assertRaises(PermissionDeniedError):
            self.services.programs.save_program("coach1", 2, "member1", [exercise])
        with self.assertRaises(NotFoundError):
            self.services.programs.save_program("coach1", 999, "member1", [exercise])
        # Member not registered in the class.
        with self.assertRaises(ValidationError):
            self.services.programs.save_program("coach1", 1, "member2", [exercise])
        # Empty program is not accepted.
        with self.assertRaises(ValidationError):
            self.services.programs.save_program("coach1", 1, "member1", [])
        self.assertEqual(self.db.programs, [])

    def test_exercise_validation(self) -> None:
        for kwargs in (
            {"sets": 0},
            {"sets": -1},
            {"reps": 0},
            {"reps": "abc"},
            {"rest_seconds": -5},
            {"name": "x"},
        ):
            payload = {"name": "Bench Press", "sets": 3, "reps": 10, "rest_seconds": 60}
            payload.update(kwargs)
            with self.subTest(kwargs=kwargs):
                with self.assertRaises(ValidationError):
                    ProgramService.validate_exercise(**payload)
        # Zero rest time is allowed.
        exercise = ProgramService.validate_exercise("Plank", 3, 30, 0)
        self.assertEqual(exercise.rest_seconds, 0)
        with self.assertRaises(ValidationError):
            ProgramService.validate_exercise("Plank", 3, 30, 0, "x" * 201)

    def test_member_cannot_edit_programs_through_service(self) -> None:
        # The service API requires the coach's username; the member's username
        # is not the owner of the class, so access is denied.
        exercise = self._exercise()
        with self.assertRaises(PermissionDeniedError):
            self.services.programs.save_program("member1", 1, "member1", [exercise])


class ReportAndGeneratorTests(ServiceTestCase):
    def test_summary_initially(self) -> None:
        summary = self.services.reports.summary()
        self.assertEqual(summary["active_members"], 2)
        self.assertEqual(summary["active_coaches"], 2)
        self.assertEqual(summary["active_classes"], 2)
        self.assertEqual(summary["total_revenue"], 0)
        self.assertEqual(self.services.reports.most_popular_class(), (None, 0))

    def test_reports_with_real_data(self) -> None:
        # member1 buys a 3-month plan from wallet, member2 gets a 1-month plan from admin.
        self.charge_wallet("member1", 1_500_000)
        self.services.subscriptions.pay_from_wallet("member1", "3")
        self.services.subscriptions.register_by_admin("member2", "1", 500_000)
        self.services.registrations.register("member1", 1)
        self.services.registrations.register("member1", 2)
        self.services.registrations.register("member2", 2)

        self.assertEqual(self.services.reports.total_revenue(), 1_350_000 + 500_000)
        revenue = self.services.reports.revenue_by_plan()
        self.assertEqual(revenue["3-Month"], 1_350_000)
        self.assertEqual(revenue["1-Month"], 500_000)

        per_class = {
            group_class.id: (active, total)
            for group_class, active, total in self.services.reports.registrations_per_class()
        }
        self.assertEqual(per_class[1], (1, 1))
        self.assertEqual(per_class[2], (2, 2))

        most_popular, count = self.services.reports.most_popular_class()
        self.assertIsNotNone(most_popular)
        assert most_popular is not None
        self.assertEqual(most_popular.id, 2)
        self.assertEqual(count, 2)

        # Cancelling keeps the total count but lowers the active count.
        self.services.registrations.cancel("member2", 2)
        per_class = {
            group_class.id: (active, total)
            for group_class, active, total in self.services.reports.registrations_per_class()
        }
        self.assertEqual(per_class[2], (1, 2))
        most_popular, count = self.services.reports.most_popular_class()
        assert most_popular is not None
        self.assertEqual(count, 1)

    def test_summary_counts_only_active_entities(self) -> None:
        self.services.users.set_active("member2", False)
        self.services.users.set_active("coach2", False)
        self.services.classes.set_active(2, False)
        summary = self.services.reports.summary()
        self.assertEqual(summary["active_members"], 1)
        self.assertEqual(summary["active_coaches"], 1)
        self.assertEqual(summary["active_classes"], 1)

    def test_generators(self) -> None:
        self.services.users.set_active("member2", False)
        active_members = list(generators.iter_active_members(self.db.users))
        self.assertEqual([member.username for member in active_members], ["member1"])
        all_members = list(generators.iter_all_members(self.db.users))
        self.assertEqual(len(all_members), 2)
        self.assertEqual(len(list(generators.iter_active_coaches(self.db.users))), 2)
        self.assertEqual(len(list(generators.iter_all_coaches(self.db.users))), 2)
        self.assertEqual(len(list(generators.iter_active_classes(self.db.classes))), 2)

        coach1_classes = list(generators.iter_coach_classes(self.db.classes, "coach1"))
        self.assertEqual([item.id for item in coach1_classes], [1])

        # filter_records is lazy and composes with other generators.
        only_active = list(
            generators.filter_records(
                generators.iter_all_members(self.db.users), lambda m: m.active
            )
        )
        self.assertEqual([member.username for member in only_active], ["member1"])
        self.assertTrue(hasattr(generators.iter_active_members([]), "__next__"))

        self.activate_subscription("member1")
        self.activate_subscription("member2")
        self.services.users.set_active("member2", True)
        self.services.registrations.register("member1", 1)
        self.services.registrations.register("member2", 1)
        self.services.registrations.cancel("member2", 1)
        members_of_class = list(
            generators.iter_class_members(self.db.users, self.db.registrations, 1)
        )
        self.assertEqual([member.username for member in members_of_class], ["member1"])

        self.charge_wallet("member1", 100_000)
        self.charge_wallet("member2", 200_000)
        member1_tx = list(
            generators.iter_member_transactions(self.db.transactions, "member1")
        )
        self.assertEqual([tx.amount for tx in member1_tx], [100_000])


class AuditLogTests(ServiceTestCase):
    def test_log_action_records_success_and_failure(self) -> None:
        log_file = self.db.path(LOGS_FILE)
        self.services.auth.login("admin", "Admin@123", "admin")
        self.services.halls.add_hall("Test Hall", 10, "Dumbbell")
        content = log_file.read_text(encoding="utf-8")
        self.assertIn("user=admin action=Add Hall result=success", content)

        with self.assertRaises(Exception):
            self.services.halls.add_hall("Test Hall", 10, "Dumbbell")
        content = log_file.read_text(encoding="utf-8")
        # The same action is logged again with its failure details.
        self.assertIn("user=admin action=Add Hall result=failure", content)
        self.assertIn("DuplicateError", content)

    def test_log_action_keeps_function_metadata(self) -> None:
        self.assertEqual(self.services.halls.add_hall.__name__, "add_hall")
        self.assertTrue(self.services.halls.add_hall.__doc__ is None or isinstance(self.services.halls.add_hall.__doc__, str))


if __name__ == "__main__":
    unittest.main()
