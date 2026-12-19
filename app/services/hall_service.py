"""Admin hall management: add, edit, activate/deactivate and list halls."""
from __future__ import annotations

from app import validators
from app.decorators import log_action
from app.exceptions import DuplicateError, NotFoundError, ValidationError
from app.models import Hall
from app.storage import Database


class HallService:
    def __init__(self, db: Database) -> None:
        self.db = db

    def list_halls(self) -> list[Hall]:
        return sorted(self.db.halls, key=lambda hall: hall.id)

    def get_hall(self, hall_id: int) -> Hall:
        hall = self.db.find_hall(int(hall_id))
        if hall is None:
            raise NotFoundError(f"Hall with ID {hall_id} not found.")
        return hall

    def _ensure_unique_name(self, name: str, ignore_id: int | None = None) -> None:
        for hall in self.db.halls:
            if hall.name == name and hall.id != ignore_id:
                raise DuplicateError(f"A hall named '{name}' already exists.")

    @staticmethod
    def _validate_equipment(equipment: list[str] | str) -> list[str]:
        if isinstance(equipment, str):
            return validators.validate_equipment(equipment)
        items = [str(item).strip() for item in equipment if str(item).strip()]
        if not items:
            raise ValidationError("Please enter at least one equipment item for the hall.")
        for item in items:
            if not validators.TITLE_PATTERN.fullmatch(item):
                raise ValidationError(f"Equipment name '{item}' is invalid.")
        return items

    @log_action("Add Hall")
    def add_hall(
        self,
        name: str,
        capacity: str | int,
        equipment: list[str] | str,
        active: bool = True,
    ) -> Hall:
        name = validators.validate_title(name, "Hall name")
        capacity_int = validators.validate_positive_int(capacity, "Hall capacity")
        equipment_list = self._validate_equipment(equipment)
        self._ensure_unique_name(name)

        hall = Hall(
            id=self.db.next_id(self.db.halls),
            name=name,
            capacity=capacity_int,
            equipment=equipment_list,
            active=bool(active),
        )
        self.db.halls.append(hall)
        self.db.save_halls()
        return hall

    @log_action("Edit Hall")
    def edit_hall(
        self,
        hall_id: int,
        *,
        name: str | None = None,
        capacity: str | int | None = None,
        equipment: list[str] | str | None = None,
    ) -> Hall:
        hall = self.get_hall(hall_id)

        # Validate all new values first; apply only if every one is valid.
        new_name = (
            validators.validate_title(name, "Hall name") if name is not None else None
        )
        if new_name is not None:
            self._ensure_unique_name(new_name, ignore_id=hall.id)
        new_capacity = (
            validators.validate_positive_int(capacity, "Hall capacity")
            if capacity is not None
            else None
        )
        new_equipment = (
            self._validate_equipment(equipment) if equipment is not None else None
        )

        if new_name is not None:
            hall.name = new_name
        if new_capacity is not None:
            hall.capacity = new_capacity
        if new_equipment is not None:
            hall.equipment = new_equipment
        self.db.save_halls()
        return hall

    @log_action("Toggle Hall Status")
    def set_active(self, hall_id: int, active: bool) -> Hall:
        hall = self.get_hall(hall_id)
        hall.active = bool(active)
        self.db.save_halls()
        return hall
