"""Demo: log meals from a simulated photo, edit, undo/redo, renal check."""
from mealplanner.database import Database
from mealplanner.services import GoalService, MealService
from mealplanner.strategy import RenalLimits
from mealplanner.vision import FakeVisionService

db = Database("mealplanner.db")
meals, goals = MealService(db), GoalService(db)
goals.set_goal("mufliha", 2000)
ids = [meals.log_meal("mufliha", "2026-12-06", **s)
       for s in FakeVisionService().analyze("lunch.jpg")]
print("Totals:", meals.daily_totals("mufliha", "2026-12-06"))
meals.edit_meal(ids[0], calories=350)
print("After edit:", meals.daily_totals("mufliha", "2026-12-06")["calories"])
meals.undo(ids[0])
print("After undo:", meals.daily_totals("mufliha", "2026-12-06")["calories"])
meals.set_strategy(RenalLimits(sodium_mg=300))
print("Renal check:", meals.progress("mufliha", "2026-12-06")["exceeded"])
