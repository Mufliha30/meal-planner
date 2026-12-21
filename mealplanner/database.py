"""Data-access layer: the only class that writes SQL."""
import sqlite3

from mealplanner.memento import MealEntry


class Database:
    """SQLite persistence for meals, goals, and weights."""

    def __init__(self, path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(path)
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS meals (id INTEGER PRIMARY KEY, user TEXT, "
            "day TEXT, name TEXT, calories REAL, portion REAL, sodium REAL, "
            "potassium REAL, phosphorus REAL)")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS goals (user TEXT PRIMARY KEY, calories REAL)")
        self._conn.execute(
            "CREATE TABLE IF NOT EXISTS weights (id INTEGER PRIMARY KEY, user TEXT, "
            "day TEXT, kg REAL)")
        self._conn.commit()

    def add_meal(self, user: str, day: str, e: MealEntry) -> int:
        cur = self._conn.execute(
            "INSERT INTO meals (user, day, name, calories, portion, sodium, potassium, "
            "phosphorus) VALUES (?,?,?,?,?,?,?,?)",
            (user, day, e.name, e.calories, e.portion, e.sodium_mg,
             e.potassium_mg, e.phosphorus_mg))
        self._conn.commit()
        return int(cur.lastrowid)

    def update_meal(self, meal_id: int, e: MealEntry) -> None:
        self._conn.execute(
            "UPDATE meals SET name=?, calories=?, portion=?, sodium=?, potassium=?, "
            "phosphorus=? WHERE id=?",
            (e.name, e.calories, e.portion, e.sodium_mg, e.potassium_mg,
             e.phosphorus_mg, meal_id))
        self._conn.commit()

    def get_meal(self, meal_id: int) -> MealEntry | None:
        row = self._conn.execute(
            "SELECT name, calories, portion, sodium, potassium, phosphorus "
            "FROM meals WHERE id=?", (meal_id,)).fetchone()
        return MealEntry(*row) if row else None

    def get_meals(self, user: str, day: str) -> list[tuple[int, MealEntry]]:
        rows = self._conn.execute(
            "SELECT id, name, calories, portion, sodium, potassium, phosphorus "
            "FROM meals WHERE user=? AND day=?", (user, day)).fetchall()
        return [(r[0], MealEntry(*r[1:])) for r in rows]

    def set_goal(self, user: str, calories: float) -> None:
        self._conn.execute("INSERT OR REPLACE INTO goals VALUES (?,?)", (user, calories))
        self._conn.commit()

    def get_goal(self, user: str) -> float | None:
        row = self._conn.execute(
            "SELECT calories FROM goals WHERE user=?", (user,)).fetchone()
        return row[0] if row else None

    def add_weight(self, user: str, day: str, kg: float) -> None:
        self._conn.execute(
            "INSERT INTO weights (user, day, kg) VALUES (?,?,?)", (user, day, kg))
        self._conn.commit()

    def get_weights(self, user: str) -> list[tuple[str, float]]:
        return self._conn.execute(
            "SELECT day, kg FROM weights WHERE user=? ORDER BY day", (user,)).fetchall()
