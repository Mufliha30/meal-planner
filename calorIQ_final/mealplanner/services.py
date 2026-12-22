"""Service layer: business rules. Talks only to the data-access layer."""

import hashlib
import hmac
import re
import secrets
from datetime import date, timedelta

from mealplanner.database import Database
from mealplanner.export import CsvExport, JsonExport
from mealplanner.factory import RecordFactory
from mealplanner.memento import EditHistory, MealEntry
from mealplanner.observer import AlertListener, AlertPublisher, LimitAlert
from mealplanner.strategy import LimitStrategy, RenalLimits, StandardLimits


class MealService:
    """Logs, edits, undoes meals and computes daily totals."""

    def __init__(self, db: Database, strategy: LimitStrategy = None) -> None:
        self._db = db
        self._strategy = strategy or StandardLimits()
        self._sessions: dict[int, tuple[MealEntry, EditHistory]] = {}
        self.alerts = AlertPublisher()
        self._alert_listener = AlertListener()
        self.alerts.subscribe(self._alert_listener)

    def set_strategy(self, strategy: LimitStrategy) -> None:
        """Swap the diet profile at runtime."""
        self._strategy = strategy

    def log_meal(self, user: str, day: str, **data) -> int:
        entry = RecordFactory.create("meal", **data)
        meal_id = self._db.add_meal(user, day, entry)
        self.refresh_alerts(user, day)
        return meal_id

    def _session(self, meal_id: int) -> tuple[MealEntry, EditHistory]:
        if meal_id not in self._sessions:
            entry = self._db.get_meal(meal_id)
            if entry is None:
                raise KeyError(f"No meal with id {meal_id}")
            self._sessions[meal_id] = (entry, EditHistory(entry))
        return self._sessions[meal_id]

    def edit_meal(self, meal_id: int, **changes) -> None:
        entry, history = self._session(meal_id)
        entry.validate_edit(**changes)
        history.checkpoint()
        entry.edit(**changes)
        self._db.update_meal(meal_id, entry)
        self.refresh_alerts(*self._db.meal_context(meal_id))

    def undo(self, meal_id: int) -> bool:
        entry, history = self._session(meal_id)
        ok = history.undo()
        if ok:
            self._db.update_meal(meal_id, entry)
            self.refresh_alerts(*self._db.meal_context(meal_id))
        return ok

    def redo(self, meal_id: int) -> bool:
        entry, history = self._session(meal_id)
        ok = history.redo()
        if ok:
            self._db.update_meal(meal_id, entry)
            self.refresh_alerts(*self._db.meal_context(meal_id))
        return ok

    def daily_totals(self, user: str, day: str) -> dict[str, float]:
        totals = dict.fromkeys(
            (
                "calories",
                "sodium_mg",
                "potassium_mg",
                "phosphorus_mg",
                "protein",
                "carbs",
                "fat",
            ),
            0.0,
        )
        for _, meal in self._db.get_meals(user, day):
            for key in totals:
                totals[key] += getattr(meal, key)
        return totals

    def progress(self, user: str, day: str) -> dict:
        totals = self.daily_totals(user, day)
        return {
            "totals": totals,
            "remaining": self._strategy.check(totals),
            "exceeded": self._strategy.exceeded(totals),
        }

    def list_meals(self, user, day):
        return [
            dict(id=i, **meal.as_dict()) for i, meal in self._db.get_meals(user, day)
        ]

    def require_meal(self, user, day, meal_id):
        if not any(i == meal_id for i, _ in self._db.get_meals(user, day)):
            raise ValueError("Meal not found for this account and date.")

    def delete_meal(self, meal_id):
        context = self._db.meal_context(meal_id)
        self._db.delete_meal(meal_id)
        self._sessions.pop(meal_id, None)
        if context:
            self.refresh_alerts(*context)

    def set_profile(self, user, profile):
        if profile not in ("standard", "renal"):
            raise ValueError("Choose standard or renal demo profile.")
        self._db.set_profile(user, profile)

    def export_meals(self, user, day, format_name):
        strategy = {"json": JsonExport(), "csv": CsvExport()}.get(format_name)
        if strategy is None:
            raise ValueError("Choose JSON or CSV export.")
        return strategy.export(day, self.list_meals(user, day))

    def refresh_alerts(self, user, day):
        goal = self._db.get_goal(user) or 2000
        strategy = (
            RenalLimits(calories=goal)
            if self._db.get_profile(user) == "renal"
            else StandardLimits(goal)
        )
        totals = self.daily_totals(user, day)
        limits = strategy.limits()
        alerts = tuple(
            LimitAlert(nutrient, totals[nutrient], limits[nutrient])
            for nutrient in strategy.exceeded(totals)
            if nutrient != "calories"
        )
        self.alerts.publish(user, day, alerts)
        return self._alert_listener.current(user, day)

    def dashboard(self, user, day):
        goal = self._db.get_goal(user) or 2000
        profile = self._db.get_profile(user)
        self.set_strategy(
            RenalLimits(calories=goal) if profile == "renal" else StandardLimits(goal)
        )
        progress = self.progress(user, day)
        alerts = self.refresh_alerts(user, day)
        week = [
            {"day": str(d), "calories": self.daily_totals(user, str(d))["calories"]}
            for d in [
                date.fromisoformat(day) - timedelta(days=i) for i in range(6, -1, -1)
            ]
        ]
        return dict(
            meals=self.list_meals(user, day),
            alerts=alerts,
            goal=goal,
            profile=profile,
            weights=self._db.get_weights(user),
            water=self._db.get_water(user, day),
            renal=progress["exceeded"],
            week=week,
            **progress,
        )


class WaterService:
    def __init__(self, db):
        self._db = db

    def set_water(self, user, day, value):
        if (
            isinstance(value, bool)
            or int(value) != float(value)
            or not 0 <= int(value) <= 100
        ):
            raise ValueError("Water entry must be a whole number from 0 to 100.")
        self._db.set_water(user, day, int(value))


DEMO_USERS = {"Alex": "Yash", "Jordan": "Malik", "Sam": "Mufliha"}


class UserService:
    """Local account registration and ephemeral authenticated sessions."""

    def __init__(self, db):
        self._db = db
        self._tokens = {}

    def register(self, username, password):
        name = username.strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", name):
            raise ValueError(
                "Username must contain 3–32 letters, numbers or underscores."
            )
        if name.lower() in {n.lower() for n in [*DEMO_USERS, *DEMO_USERS.values()]}:
            raise ValueError("That name belongs to a demo account.")
        if not 8 <= len(password) <= 128:
            raise ValueError("Password must contain 8–128 characters.")
        salt = secrets.token_hex(16)
        digest = self._hash(password, salt)
        user = "registered:" + name.lower()
        self._db.add_account(user, name, salt + ":" + digest)
        return self._session(user, name)

    @staticmethod
    def _hash(password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 310000
        ).hex()

    def login(self, username, password):
        user = "registered:" + username.strip().lower()
        row = self._db.get_account(user)
        if row:
            display, encoded = row
            salt, digest = encoded.split(":")
            if hmac.compare_digest(self._hash(password, salt), digest):
                return self._session(user, display)
        raise ValueError("Invalid username or password.")

    def _session(self, user, display):
        token = secrets.token_urlsafe(32)
        self._tokens[token] = user
        return {"token": token, "user": user, "display": display}

    def authorize(self, user, token):
        if isinstance(user, str) and (
            user in DEMO_USERS or (token and self._tokens.get(token) == user)
        ):
            return
        raise PermissionError("Please log in to access that account.")

    def logout(self, token):
        self._tokens.pop(token, None)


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
