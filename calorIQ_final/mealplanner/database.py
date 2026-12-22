"""Data access: all SQL is contained here, including legacy migration."""

import json
import sqlite3

from mealplanner.memento import MEAL_FIELDS, MealEntry

COLUMNS = "name, calories, portion, sodium, potassium, phosphorus, protein, carbs, fat, photos"


class Database:
    def __init__(self, path=":memory:"):
        self._conn = sqlite3.connect(path)
        with self._conn:
            self._conn.executescript("""
                CREATE TABLE IF NOT EXISTS meals (id INTEGER PRIMARY KEY, user TEXT,
                    day TEXT, name TEXT, calories REAL, portion REAL, sodium REAL,
                    potassium REAL, phosphorus REAL, protein REAL DEFAULT 0,
                    carbs REAL DEFAULT 0, fat REAL DEFAULT 0, photos TEXT DEFAULT '[]');
                CREATE TABLE IF NOT EXISTS goals (user TEXT PRIMARY KEY, calories REAL);
                CREATE TABLE IF NOT EXISTS weights (id INTEGER PRIMARY KEY, user TEXT, day TEXT, kg REAL);
                CREATE TABLE IF NOT EXISTS settings (user TEXT, day TEXT, water INTEGER, PRIMARY KEY(user,day));
                CREATE TABLE IF NOT EXISTS profiles (user TEXT PRIMARY KEY, profile TEXT);
                CREATE TABLE IF NOT EXISTS accounts (user TEXT PRIMARY KEY, display TEXT, password_hash TEXT);
                CREATE TABLE IF NOT EXISTS planner_preferences (user TEXT PRIMARY KEY, preferences TEXT);
                CREATE TABLE IF NOT EXISTS groceries (user TEXT, name TEXT COLLATE NOCASE, checked INTEGER DEFAULT 0, PRIMARY KEY(user,name));
            """)
            cols = {r[1] for r in self._conn.execute("PRAGMA table_info(meals)")}
            for field in ("protein", "carbs", "fat"):
                if field not in cols:
                    self._conn.execute(
                        f"ALTER TABLE meals ADD COLUMN {field} REAL DEFAULT 0"
                    )
            if "photos" not in cols:
                self._conn.execute(
                    "ALTER TABLE meals ADD COLUMN photos TEXT DEFAULT '[]'"
                )
            if self._conn.execute(
                "SELECT name FROM sqlite_master WHERE name='extras' AND type='table'"
            ).fetchone():
                self._conn.execute("""UPDATE meals SET
                    protein=COALESCE((SELECT protein FROM extras WHERE extras.id=meals.id),protein),
                    carbs=COALESCE((SELECT carbs FROM extras WHERE extras.id=meals.id),carbs),
                    fat=COALESCE((SELECT fat FROM extras WHERE extras.id=meals.id),fat)""")
                self._conn.execute("DROP TABLE extras")

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    @staticmethod
    def _meal_values(entry):
        return tuple(
            json.dumps(entry.photos) if key == "photos" else getattr(entry, key)
            for key in MEAL_FIELDS
        )

    @staticmethod
    def _meal_from_row(row):
        return MealEntry(*row[:-1], photos=json.loads(row[-1] or "[]"))

    def add_meal(self, user, day, e):
        with self._conn:
            cur = self._conn.execute(
                f"INSERT INTO meals (user,day,{COLUMNS}) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (user, day, *self._meal_values(e)),
            )
        return int(cur.lastrowid)

    def update_meal(self, meal_id, e):
        with self._conn:
            self._conn.execute(
                "UPDATE meals SET name=?,calories=?,portion=?,sodium=?,potassium=?,phosphorus=?,protein=?,carbs=?,fat=?,photos=? WHERE id=?",
                (*self._meal_values(e), meal_id),
            )

    def get_meal(self, meal_id):
        row = self._conn.execute(
            f"SELECT {COLUMNS} FROM meals WHERE id=?", (meal_id,)
        ).fetchone()
        return self._meal_from_row(row) if row else None

    def get_meals(self, user, day):
        rows = self._conn.execute(
            f"SELECT id,{COLUMNS} FROM meals WHERE user=? AND day=? ORDER BY id",
            (user, day),
        ).fetchall()
        return [(r[0], self._meal_from_row(r[1:])) for r in rows]

    def meal_context(self, meal_id):
        return self._conn.execute(
            "SELECT user,day FROM meals WHERE id=?", (meal_id,)
        ).fetchone()

    def delete_meal(self, meal_id):
        with self._conn:
            self._conn.execute("DELETE FROM meals WHERE id=?", (meal_id,))

    def set_goal(self, user, calories):
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO goals VALUES (?,?)", (user, calories)
            )

    def get_goal(self, user):
        row = self._conn.execute(
            "SELECT calories FROM goals WHERE user=?", (user,)
        ).fetchone()
        return row[0] if row else None

    def add_weight(self, user, day, kg):
        with self._conn:
            self._conn.execute(
                "INSERT INTO weights (user,day,kg) VALUES (?,?,?)", (user, day, kg)
            )

    def get_weights(self, user):
        return self._conn.execute(
            "SELECT day,kg FROM weights WHERE user=? ORDER BY day,id", (user,)
        ).fetchall()

    def set_water(self, user, day, value):
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO settings VALUES (?,?,?)", (user, day, value)
            )

    def get_water(self, user, day):
        row = self._conn.execute(
            "SELECT water FROM settings WHERE user=? AND day=?", (user, day)
        ).fetchone()
        return row[0] if row else 0

    def set_profile(self, user, profile):
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO profiles VALUES (?,?)", (user, profile)
            )

    def get_profile(self, user):
        row = self._conn.execute(
            "SELECT profile FROM profiles WHERE user=?", (user,)
        ).fetchone()
        return row[0] if row else "standard"

    def add_account(self, user, display, password_hash):
        try:
            with self._conn:
                self._conn.execute(
                    "INSERT INTO accounts VALUES (?,?,?)",
                    (user, display, password_hash),
                )
        except sqlite3.IntegrityError as exc:
            raise ValueError("Username already exists.") from exc

    def get_account(self, user):
        return self._conn.execute(
            "SELECT display,password_hash FROM accounts WHERE user=?", (user,)
        ).fetchone()

    def get_planner_preferences(self, user):
        row = self._conn.execute(
            "SELECT preferences FROM planner_preferences WHERE user=?", (user,)
        ).fetchone()
        return (
            json.loads(row[0])
            if row
            else {"cuisine": "Any", "style": "Any", "minutes": 30}
        )

    def set_planner_preferences(self, user, prefs):
        with self._conn:
            self._conn.execute(
                "INSERT OR REPLACE INTO planner_preferences VALUES (?,?)",
                (user, json.dumps(prefs)),
            )

    def get_grocery(self, user):
        return [
            {"name": r[0], "checked": bool(r[1])}
            for r in self._conn.execute(
                "SELECT name,checked FROM groceries WHERE user=? ORDER BY name", (user,)
            )
        ]

    def add_grocery(self, user, name):
        with self._conn:
            self._conn.execute(
                "INSERT OR IGNORE INTO groceries (user,name) VALUES (?,?)", (user, name)
            )

    def update_grocery(self, user, name, checked):
        with self._conn:
            self._conn.execute(
                "UPDATE groceries SET checked=? WHERE user=? AND name=?",
                (int(checked), user, name),
            )

    def remove_grocery(self, user, name):
        with self._conn:
            self._conn.execute(
                "DELETE FROM groceries WHERE user=? AND name=?", (user, name)
            )
