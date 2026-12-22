"""Memento pattern: undo/redo for meal entry edits.

Originator = MealEntry, Memento = MealSnapshot, Caretaker = EditHistory.
"""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class MealSnapshot:  # Memento
    """Immutable copy of a MealEntry's state."""

    _name: str
    _calories: float
    _portion: float
    _sodium_mg: float
    _potassium_mg: float
    _phosphorus_mg: float
    _protein: float = 0.0
    _carbs: float = 0.0
    _fat: float = 0.0
    _photos: tuple[str, ...] = ()


MEAL_FIELDS = (
    "name",
    "calories",
    "portion",
    "sodium_mg",
    "potassium_mg",
    "phosphorus_mg",
    "protein",
    "carbs",
    "fat",
    "photos",
)


class MealEntry:  # Originator
    """A single logged meal item."""

    def __init__(
        self,
        name: str,
        calories: float,
        portion: float = 1.0,
        sodium_mg: float = 0.0,
        potassium_mg: float = 0.0,
        phosphorus_mg: float = 0.0,
        protein: float = 0.0,
        carbs: float = 0.0,
        fat: float = 0.0,
        photos: tuple[str, ...] | list[str] = (),
    ) -> None:
        self._assign(
            self._validated(
                dict(
                    name=name,
                    calories=calories,
                    portion=portion,
                    sodium_mg=sodium_mg,
                    potassium_mg=potassium_mg,
                    phosphorus_mg=phosphorus_mg,
                    protein=protein,
                    carbs=carbs,
                    fat=fat,
                    photos=photos,
                )
            )
        )

    @staticmethod
    def _validated(data):
        if not isinstance(data["name"], str) or not data["name"].strip():
            raise ValueError("Food name is required.")
        result = {"name": data["name"].strip()}
        for key, value in data.items():
            if key == "name":
                continue
            if key == "photos":
                if not isinstance(value, (list, tuple)) or len(value) > 20:
                    raise ValueError("Choose at most 20 photo names.")
                if any(
                    not isinstance(name, str)
                    or not name.strip()
                    or len(name) > 255
                    or any(c in name for c in ("/", "\\", "\n", "\r", "\x00"))
                    for name in value
                ):
                    raise ValueError("Photo names must be valid file names.")
                result[key] = tuple(name.strip() for name in value)
                continue
            value = float(value)
            if (
                not isfinite(value)
                or value < 0
                or (key in ("calories", "portion") and value == 0)
            ):
                raise ValueError(
                    f"{key} must be finite and {'positive' if key in ('calories', 'portion') else 'nonnegative'}."
                )
            result[key] = value
        return result

    def _assign(self, data):
        for key, value in data.items():
            setattr(self, "_" + key, value)

    def as_dict(self):
        return {key: getattr(self, key) for key in MEAL_FIELDS}

    def validate_edit(self, **changes):
        if set(changes) - set(MEAL_FIELDS):
            raise ValueError("Unknown meal field.")
        return self._validated(
            self.as_dict() | {k: v for k, v in changes.items() if v is not None}
        )

    def edit(self, **changes):
        self._assign(self.validate_edit(**changes))

    def save(self):
        return MealSnapshot(**{"_" + k: v for k, v in self.as_dict().items()})

    def restore(self, snap):
        self._assign({k: getattr(snap, "_" + k) for k in MEAL_FIELDS})

    @property
    def name(self):
        return self._name

    @property
    def calories(self):
        return self._calories

    @property
    def portion(self):
        return self._portion

    @property
    def sodium_mg(self):
        return self._sodium_mg

    @property
    def potassium_mg(self):
        return self._potassium_mg

    @property
    def phosphorus_mg(self):
        return self._phosphorus_mg

    @property
    def protein(self):
        return self._protein

    @property
    def carbs(self):
        return self._carbs

    @property
    def fat(self):
        return self._fat

    @property
    def photos(self):
        return self._photos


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
        self._undo = self._undo[-self._limit :]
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
