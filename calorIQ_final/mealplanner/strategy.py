"""Strategy pattern: swappable nutrient-limit rules (standard vs. renal).

Limits for medical diets must be entered or confirmed by a clinician or
dietitian; the defaults below are placeholders, not medical advice.
"""

from abc import ABC, abstractmethod
from math import isfinite


class LimitStrategy(ABC):  # Strategy
    """Defines daily nutrient limits and checks totals against them."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Display name of the diet profile."""

    @abstractmethod
    def limits(self) -> dict[str, float]:
        """Return nutrient limits per day."""

    def check(self, totals: dict[str, float]) -> dict[str, float]:
        """Return remaining amount per limited nutrient (negative = exceeded)."""
        return {k: lim - totals.get(k, 0.0) for k, lim in self.limits().items()}

    def exceeded(self, totals: dict[str, float]) -> list[str]:
        """Return names of nutrients over their limit."""
        return [k for k, v in self.check(totals).items() if v < 0]


class StandardLimits(LimitStrategy):  # ConcreteStrategy
    """Calories only."""

    def __init__(self, calories: float = 2000) -> None:
        if not isfinite(calories) or calories <= 0:
            raise ValueError("Calorie target must be positive.")
        self._calories = calories

    @property
    def name(self) -> str:
        return "Standard"

    def limits(self) -> dict[str, float]:
        return {"calories": self._calories}


class RenalLimits(LimitStrategy):  # ConcreteStrategy
    """Calories plus sodium, potassium, phosphorus (clinician-supplied)."""

    def __init__(
        self,
        calories: float = 2000,
        sodium_mg: float = 2000,
        potassium_mg: float = 2000,
        phosphorus_mg: float = 1000,
        override: dict[str, float] | None = None,
    ) -> None:
        self._limits = {
            "calories": calories,
            "sodium_mg": sodium_mg,
            "potassium_mg": potassium_mg,
            "phosphorus_mg": phosphorus_mg,
        }
        if override:
            self._limits.update(override)
        if any(not isfinite(v) or v <= 0 for v in self._limits.values()):
            raise ValueError("All limits must be positive.")

    @property
    def name(self) -> str:
        return "Renal"

    def limits(self) -> dict[str, float]:
        return dict(self._limits)
