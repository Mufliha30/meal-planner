"""Factory Method pattern: create the right record from the form the user chose."""

from dataclasses import dataclass
from math import isfinite

from mealplanner.memento import MealEntry


@dataclass(frozen=True)
class GoalRecord:
    """A daily calorie goal."""

    calories: float


@dataclass(frozen=True)
class WeightRecord:
    """A weight measurement in kg."""

    kg: float


class RecordFactory:  # Creator
    """Builds MealEntry, GoalRecord, or WeightRecord from form data."""

    @staticmethod
    def create(kind: str, **data):
        """Create a record by kind: 'meal', 'goal', or 'weight'."""
        if kind == "meal":
            return MealEntry(**data)
        if kind == "goal":
            if not isfinite(data.get("calories", 0)) or data.get("calories", 0) <= 0:
                raise ValueError("Goal must be a positive number.")
            return GoalRecord(**data)
        if kind == "weight":
            if not isfinite(data.get("kg", 0)) or data.get("kg", 0) <= 0:
                raise ValueError("Weight must be a positive number.")
            return WeightRecord(**data)
        raise ValueError(f"Unknown record kind: {kind}")
