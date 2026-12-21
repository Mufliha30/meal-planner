"""Service layer: business rules. Talks only to the data-access layer."""
from mealplanner.database import Database
from mealplanner.factory import RecordFactory
from mealplanner.memento import EditHistory, MealEntry
from mealplanner.strategy import LimitStrategy, StandardLimits


class MealService:
    """Logs, edits, undoes meals and computes daily totals."""

    def __init__(self, db: Database, strategy: LimitStrategy = None) -> None:
        self._db = db
        self._strategy = strategy or StandardLimits()
        self._sessions: dict[int, tuple[MealEntry, EditHistory]] = {}

    def set_strategy(self, strategy: LimitStrategy) -> None:
        """Swap the diet profile at runtime."""
        self._strategy = strategy

    def log_meal(self, user: str, day: str, **data) -> int:
        entry = RecordFactory.create("meal", **data)
        return self._db.add_meal(user, day, entry)

    def _session(self, meal_id: int) -> tuple[MealEntry, EditHistory]:
        if meal_id not in self._sessions:
            entry = self._db.get_meal(meal_id)
            if entry is None:
                raise KeyError(f"No meal with id {meal_id}")
            self._sessions[meal_id] = (entry, EditHistory(entry))
        return self._sessions[meal_id]

    def edit_meal(self, meal_id: int, **changes) -> None:
        entry, history = self._session(meal_id)
        history.checkpoint()
        try:
            entry.edit(**changes)
        except ValueError:
            history.undo()
            raise
        self._db.update_meal(meal_id, entry)

    def undo(self, meal_id: int) -> bool:
        entry, history = self._session(meal_id)
        ok = history.undo()
        if ok:
            self._db.update_meal(meal_id, entry)
        return ok

    def redo(self, meal_id: int) -> bool:
        entry, history = self._session(meal_id)
        ok = history.redo()
        if ok:
            self._db.update_meal(meal_id, entry)
        return ok

    def daily_totals(self, user: str, day: str) -> dict[str, float]:
        totals = {"calories": 0.0, "sodium_mg": 0.0, "potassium_mg": 0.0,
                  "phosphorus_mg": 0.0}
        for _, m in self._db.get_meals(user, day):
            totals["calories"] += m.calories
            totals["sodium_mg"] += m.sodium_mg
            totals["potassium_mg"] += m.potassium_mg
            totals["phosphorus_mg"] += m.phosphorus_mg
        return totals

    def progress(self, user: str, day: str) -> dict:
        totals = self.daily_totals(user, day)
        return {"totals": totals, "remaining": self._strategy.check(totals),
                "exceeded": self._strategy.exceeded(totals)}


class GoalService:
    """Sets and reads calorie goals and weight entries."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def set_goal(self, user: str, calories: float) -> None:
        goal = RecordFactory.create("goal", calories=calories)
        self._db.set_goal(user, goal.calories)

    def get_goal(self, user: str):
        return self._db.get_goal(user)

    def log_weight(self, user: str, day: str, kg: float) -> None:
        w = RecordFactory.create("weight", kg=kg)
        self._db.add_weight(user, day, w.kg)

    def weight_history(self, user: str):
        return self._db.get_weights(user)
