"""HTTP presentation layer for the local calorIQ classroom application."""

import json
from datetime import date
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from mealplanner.database import Database
from mealplanner.planner import PlannerService
from mealplanner.services import GoalService, MealService, UserService, WaterService
from mealplanner.vision import VisionService

ROOT = Path(__file__).resolve().parent


class Application:
    """Dispatch browser actions to public service methods, never to private SQL."""

    def __init__(self, db, vision=None):
        self.meals = MealService(db)
        self.goals = GoalService(db)
        self.users = UserService(db)
        self.water = WaterService(db)
        self.vision = vision or VisionService()
        self.planner = PlannerService(db)

    def dispatch(self, p):
        action = p["action"]
        if action == "register":
            return self.users.register(p["username"], p["password"])
        if action == "login":
            return self.users.login(p["username"], p["password"])
        if action == "logout":
            self.users.logout(p.get("token"))
            return {"logged_out": True}
        user, day = p["user"], p["day"]
        self.users.authorize(user, p.get("token"))
        date.fromisoformat(day)
        if action in ("edit", "delete", "undo", "redo"):
            mid = int(p["id"])
            self.meals.require_meal(user, day, mid)
        if action == "add":
            self.meals.log_meal(user, day, **p["meal"])
        elif action == "edit":
            self.meals.edit_meal(mid, **p["meal"])
        elif action == "delete":
            self.meals.delete_meal(mid)
        elif action in ("undo", "redo"):
            if not getattr(self.meals, action)(mid):
                raise ValueError("No more edits to " + action)
        elif action == "export":
            format_name = p["format"]
            return {
                "content": self.meals.export_meals(user, day, format_name),
                "filename": f"calorIQ-{day}.{format_name}",
            }
        elif action == "goal":
            self.goals.set_goal(user, float(p["value"]))
        elif action == "weight":
            self.goals.log_weight(user, day, float(p["value"]))
        elif action == "water":
            self.water.set_water(user, day, p["value"])
        elif action == "profile":
            self.meals.set_profile(user, p["value"])
        elif action in ("simulate", "recognize"):
            return {
                "foods": self.vision.scan(
                    p.get("image"), simulated=action == "simulate"
                )
            }
        elif action == "local_recognize":
            return {"foods": self.vision.local_scan(p.get("image"))}
        elif action == "plan_preferences":
            self.planner.save_preferences(user, p["preferences"])
        elif action == "ai_plan":
            ranks = self.vision.rank_recipes(
                self.planner.candidates(user), self.planner.preferences(user)
            )
            return {"plan": self.planner.suggest(user, day, ranks)}
        elif action == "grocery_add":
            self.planner.add_grocery(user, p["name"])
        elif action == "grocery_check":
            self.planner.update_grocery(user, p["name"], p["checked"])
        elif action == "grocery_remove":
            self.planner.remove_grocery(user, p["name"])
        elif action == "grocery_plan":
            recipe_ids = p["ids"]
            for recipe in self.planner.candidates(user):
                if recipe["id"] in recipe_ids:
                    for ingredient in recipe["ingredients"]:
                        self.planner.add_grocery(user, ingredient)
        elif action == "barcode":
            return {"foods": self.vision.barcode(p["code"])}
        elif action != "state":
            raise ValueError("Unknown action.")
        state = self.meals.dashboard(user, day)
        state.update(
            preferences=self.planner.preferences(user),
            plan=self.planner.suggest(user, day),
            grocery=self.planner.grocery(user),
        )
        return state


def make_handler(app):
    class Handler(BaseHTTPRequestHandler):
        def send_json(self, data, status=200):
            body = json.dumps(data, allow_nan=False).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/":
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write((ROOT / "index.html").read_bytes())
            elif self.path == "/zxing.min.js":
                self.send_response(200)
                self.send_header("Content-Type", "application/javascript")
                self.end_headers()
                self.wfile.write((ROOT / "vendor" / "zxing.min.js").read_bytes())
            else:
                self.send_json({"error": "Not found"}, 404)

        def do_POST(self):
            if self.path != "/api":
                self.send_json({"error": "Not found"}, 404)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 12_000_000:
                    raise ValueError("Invalid request or upload too large.")
                if not self.headers.get("Content-Type", "").startswith(
                    "application/json"
                ):
                    raise ValueError("Expected JSON request.")
                p = json.loads(self.rfile.read(size))
                if not isinstance(p, dict):
                    raise ValueError("Expected JSON object.")
                self.send_json(app.dispatch(p))
            except PermissionError as exc:
                self.send_json({"error": str(exc)}, 403)
            except (
                ValueError,
                TypeError,
                KeyError,
                OverflowError,
                AttributeError,
            ) as exc:
                self.send_json({"error": str(exc)}, 400)
            except Exception:
                self.send_json({"error": "Unexpected server error."}, 500)

    return Handler


def serve(path=None, port=8000):
    with Database(str(path or ROOT / "web_demo.db")) as db:
        with HTTPServer(("127.0.0.1", port), make_handler(Application(db))) as server:
            print(f"calorIQ: http://127.0.0.1:{server.server_port}", flush=True)
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    serve()
