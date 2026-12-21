"""Memento pattern: undo/redo for meal entry edits.

Originator = MealEntry, Memento = MealSnapshot, Caretaker = EditHistory.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class MealSnapshot:  # Memento
    """Immutable copy of a MealEntry's state."""
    _name: str
    _calories: float
    _portion: float
    _sodium_mg: float
    _potassium_mg: float
    _phosphorus_mg: float


class MealEntry:  # Originator
    """A single logged meal item."""

    def __init__(self, name: str, calories: float, portion: float = 1.0,
                 sodium_mg: float = 0.0, potassium_mg: float = 0.0,
                 phosphorus_mg: float = 0.0) -> None:
        self._validate(name, calories, portion)
        self._name = name
        self._calories = calories
        self._portion = portion
        self._sodium_mg = sodium_mg
        self._potassium_mg = potassium_mg
        self._phosphorus_mg = phosphorus_mg

    @staticmethod
    def _validate(name: str, calories: float, portion: float) -> None:
        if not name or calories <= 0 or portion <= 0:
            raise ValueError("Name required; calories and portion must be positive.")

    @property
    def name(self) -> str:
        return self._name

    @property
    def calories(self) -> float:
        return self._calories

    @property
    def portion(self) -> float:
        return self._portion

    @property
    def sodium_mg(self) -> float:
        return self._sodium_mg

    @property
    def potassium_mg(self) -> float:
        return self._potassium_mg

    @property
    def phosphorus_mg(self) -> float:
        return self._phosphorus_mg

    def edit(self, name: str | None = None, calories: float | None = None,
             portion: float | None = None, sodium_mg: float | None = None,
             potassium_mg: float | None = None,
             phosphorus_mg: float | None = None) -> None:
        """Change any fields; invalid values raise ValueError and change nothing."""
        new_name = self._name if name is None else name
        new_cal = self._calories if calories is None else calories
        new_portion = self._portion if portion is None else portion
        self._validate(new_name, new_cal, new_portion)
        self._name, self._calories, self._portion = new_name, new_cal, new_portion
        if sodium_mg is not None:
            self._sodium_mg = sodium_mg
        if potassium_mg is not None:
            self._potassium_mg = potassium_mg
        if phosphorus_mg is not None:
            self._phosphorus_mg = phosphorus_mg

    def save(self) -> MealSnapshot:
        """Create a snapshot of the current state."""
        return MealSnapshot(self._name, self._calories, self._portion,
                            self._sodium_mg, self._potassium_mg, self._phosphorus_mg)

    def restore(self, snap: MealSnapshot) -> None:
        """Restore state from a snapshot."""
        self._name, self._calories, self._portion = snap._name, snap._calories, snap._portion
        self._sodium_mg, self._potassium_mg = snap._sodium_mg, snap._potassium_mg
        self._phosphorus_mg = snap._phosphorus_mg


class EditHistory:  # Caretaker
    """Keeps undo/redo stacks; never reads inside a snapshot."""

    def __init__(self, record: MealEntry, limit: int = 20) -> None:
        self._record = record
        self._undo: list[MealSnapshot] = []
        self._redo: list[MealSnapshot] = []
        self._limit = limit

    def checkpoint(self) -> None:
        """Call before every edit."""
        self._undo.append(self._record.save())
        self._undo = self._undo[-self._limit:]
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append(self._record.save())
        self._record.restore(self._undo.pop())
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append(self._record.save())
        self._record.restore(self._redo.pop())
        return True
