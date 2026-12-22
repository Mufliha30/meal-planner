"""Repeatable console demonstration; never modifies the web database."""

from mealplanner.database import Database
from mealplanner.services import GoalService, MealService
from mealplanner.strategy import RenalLimits
from mealplanner.vision import FakeVisionService


def demo():
    with Database() as db:
        meals, goals = MealService(db), GoalService(db)
        goals.set_goal("demo", 2000)
        ids = [
            meals.log_meal("demo", "2026-12-06", **s)
            for s in FakeVisionService().analyze("lunch.jpg")
        ]
        print("Totals:", meals.daily_totals("demo", "2026-12-06"))
        meals.edit_meal(ids[0], calories=350)
        print("After edit:", meals.daily_totals("demo", "2026-12-06")["calories"])
        meals.undo(ids[0])
        print("After undo:", meals.daily_totals("demo", "2026-12-06")["calories"])
        meals.set_strategy(RenalLimits(sodium_mg=300))
        print("Renal check:", meals.progress("demo", "2026-12-06")["exceeded"])


if __name__ == "__main__":
    demo()
