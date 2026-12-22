"""HTTP integration and regression tests. External API calls are mocked."""

import base64
import json
import sqlite3
import threading
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from http.server import HTTPServer

import pytest

from main import demo
from mealplanner.database import Database
from mealplanner.vision import VisionService
from webapp import Application, make_handler

DAY = "2026-12-21"
PHOTO = "data:image/png;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\nfake").decode()


@pytest.fixture
def api(tmp_path):
    ready = threading.Event()
    info = {}

    def run():
        with Database(str(tmp_path / "test.db")) as db:
            with HTTPServer(("127.0.0.1", 0), make_handler(Application(db))) as server:
                info["server"] = server
                ready.set()
                server.serve_forever(poll_interval=0.01)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(run)
        assert ready.wait(5)
        server = info["server"]
        url = f"http://127.0.0.1:{server.server_port}"

        def call(action, status=200, user="Alex", **kw):
            req = urllib.request.Request(
                url + "/api",
                json.dumps({"action": action, "user": user, "day": DAY, **kw}).encode(),
                {"Content-Type": "application/json"},
            )
            try:
                with urllib.request.urlopen(req, timeout=5) as response:
                    assert response.status == status
                    return json.load(response)
            except urllib.error.HTTPError as exc:
                assert exc.code == status
                return json.load(exc)

        call.url = url
        try:
            yield call
        finally:
            server.shutdown()
            future.result(timeout=5)


def test_http_photo_dashboard_and_macro_history(api):
    empty = api("state")
    assert empty["meals"] == [] and empty["totals"]["protein"] == 0
    foods = api("simulate", image=PHOTO)["foods"]
    assert foods[0]["protein"] == 43
    s = api("add", meal=foods[0])
    mid = s["meals"][0]["id"]
    assert s["totals"]["calories"] == 280
    assert s["totals"]["protein"] == 43 and s["week"][-1]["calories"] == 280
    s = api("edit", id=mid, meal={"calories": 350, "protein": 51, "carbs": 4, "fat": 9})
    assert s["totals"]["protein"] == 51
    assert api("undo", id=mid)["totals"]["protein"] == 43
    assert api("redo", id=mid)["totals"]["carbs"] == 4
    assert api("edit", 400, id=mid, meal={"sodium_mg": -1})["error"]
    assert api("redo", 400, id=mid)["error"] == "No more edits to redo"
    api("undo", id=mid)
    api("edit", 400, id=mid, meal={"protein": -2})
    assert api("redo", id=mid)["totals"]["fat"] == 9
    assert api("delete", id=mid)["meals"] == []


def test_goal_strategy_water_and_isolation(api):
    assert api("goal", value=1800)["remaining"]["calories"] == 1800
    assert api("goal", 400, value=0)["error"]
    s = api("add", meal={"name": "Example", "calories": 300, "sodium_mg": 2500})
    assert s["profile"] == "standard" and "sodium_mg" not in s["remaining"]
    s = api("profile", value="renal")
    assert s["remaining"]["calories"] == 1500 and "sodium_mg" in s["exceeded"]
    assert api("state", user="Jordan")["profile"] == "standard"
    assert api(
        "edit", 400, user="Jordan", id=s["meals"][0]["id"], meal={"calories": 400}
    )["error"]
    assert api("profile", 400, value="invalid")["error"]
    assert api("water", value=3)["water"] == 3
    assert api("water", 400, value=-1)["error"]
    assert api("weight", value=73)["weights"] == [[DAY, 73]]


def test_registration_login_logout(api):
    assert api("register", 400, username="Yash", password="password123")["error"]
    assert api("register", 400, username="new", password="short")["error"]
    assert api("register", 400, username="x!", password="password123")["error"]
    d = api("register", username="Student1", password="password123")
    u, t = d["user"], d["token"]
    assert api("register", 400, username="student1", password="password123")["error"]
    assert api("state", 403, user=u)["error"]
    assert api("goal", user=u, token=t, value=2100)["goal"] == 2100
    assert api("login", 400, username="Student1", password="incorrect")["error"]
    assert api("logout", token=t)["logged_out"]
    assert api("state", 403, user=u, token=t)["error"]
    login = api("login", username="STUDENT1", password="password123")
    assert api("state", user=u, token=login["token"])["goal"] == 2100


def test_http_errors_and_html(api, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert "valid" in api("recognize", 400, image="bad")["error"]
    assert "OPENAI_API_KEY" in api("recognize", 400, image=PHOTO)["error"]
    assert api("simulate", 400, image="data:image/png;base64,!!")["error"]
    assert api("barcode", 400, code="bad")["error"]
    assert api("unrecognized", 400)["error"]
    with urllib.request.urlopen(api.url) as response:
        page = response.read().decode()
    assert "calorIQ" in page and "theme-toggle" in page and "Mufliha" in page
    for path in ("/missing",):
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(api.url + path)
        assert exc.value.code == 404
    for body in (b"bad", b"[]", b""):
        req = urllib.request.Request(
            api.url + "/api", body, {"Content-Type": "application/json"}
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(req)
        assert exc.value.code == 400


def test_real_recognition_responses(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-test-key")
    svc = VisionService()
    for data, expected in [
        (dict(foods=[]), "No food detected"),
        (dict(foods=[{"name": "X", "calories": -2}]), "invalid results"),
    ]:
        monkeypatch.setattr(
            VisionService,
            "_request",
            staticmethod(
                lambda *args: {"choices": [{"message": {"content": json.dumps(data)}}]}
            ),
        )
        with pytest.raises(ValueError, match=expected):
            svc.scan(PHOTO)
    monkeypatch.setattr(
        VisionService,
        "_request",
        staticmethod(
            lambda *args: {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {"foods": [{"name": "Rice", "calories": 200}]}
                            )
                        }
                    }
                ]
            }
        ),
    )
    assert svc.scan(PHOTO)[0]["name"] == "Rice"
    monkeypatch.setattr(
        VisionService,
        "_request",
        staticmethod(
            lambda *args: {
                "product": {
                    "product_name": "Rice",
                    "nutriments": {"energy-kcal_100g": 200, "sodium_100g": 0.1},
                }
            }
        ),
    )
    assert svc.barcode("12345678")[0]["sodium_mg"] == 100
    monkeypatch.setattr(VisionService, "_request", staticmethod(lambda *args: {}))
    with pytest.raises(ValueError, match="Product not found"):
        svc.barcode("12345678")


@pytest.mark.parametrize(
    "code,message",
    [(429, "quota"), (401, "denied"), (404, "not found"), (503, "unavailable")],
)
def test_provider_http_errors(monkeypatch, code, message):
    def fail(*args, **kwargs):
        raise urllib.error.HTTPError("https://example.test", code, "error", {}, None)

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    with pytest.raises(ValueError, match=message):
        VisionService._request("https://example.test", 1)


def test_legacy_database_migration(tmp_path):
    path = str(tmp_path / "legacy.db")
    with sqlite3.connect(path) as c:
        c.executescript("""
        CREATE TABLE meals(id INTEGER PRIMARY KEY,user TEXT,day TEXT,name TEXT,calories REAL,portion REAL,sodium REAL,potassium REAL,phosphorus REAL);
        INSERT INTO meals VALUES (1,'Alex','2026-12-21','Old',100,1,0,0,0);
        CREATE TABLE extras(id INTEGER PRIMARY KEY,protein REAL,carbs REAL,fat REAL);
        INSERT INTO extras VALUES(1,10,20,3);
        """)
    with Database(path) as db:
        app = Application(db)
        assert app.meals.daily_totals("Alex", DAY)["protein"] == 10
        app.meals.edit_meal(1, protein=20)
    with Database(path) as db:
        assert db.get_meal(1).protein == 20


def test_demo_repeatable(capsys):
    demo()
    one = capsys.readouterr().out
    demo()
    assert capsys.readouterr().out == one
    assert "480.0" in one


def test_registered_account_persistence_and_hash(tmp_path):
    path = str(tmp_path / "accounts.db")
    with Database(path) as db:
        app = Application(db)
        account = app.users.register("persisted", "password123")
        user = account["user"]
        assert "password123" not in db.get_account(user)[1]
        app.goals.set_goal(user, 2200)
        app.meals.set_profile(user, "renal")
    with Database(path) as db:
        app = Application(db)
        with pytest.raises(PermissionError):
            app.users.authorize(user, account["token"])
        login = app.users.login("persisted", "password123")
        app.users.authorize(user, login["token"])
        assert app.meals.dashboard(user, DAY)["goal"] == 2200
        assert app.meals.dashboard(user, DAY)["profile"] == "renal"


def test_planner_preferences_grocery_isolation(api):
    assert len(api("state")["plan"]) == 3
    state = api(
        "plan_preferences",
        preferences={"style": "Vegetarian", "cuisine": "Indian", "minutes": 30},
    )
    assert len(state["plan"]) == 3
    assert all(r["vegetarian"] and r["minutes"] <= 30 for r in state["plan"])
    assert all(r["cuisine"] == "Indian" for r in state["plan"])
    assert api("state", user="Jordan")["preferences"]["cuisine"] == "Any"
    assert api(
        "plan_preferences",
        400,
        preferences={"style": "Invalid", "cuisine": "Any", "minutes": 30},
    )["error"]
    state = api("grocery_plan", ids=[r["id"] for r in state["plan"]])
    assert any(g["name"] == "rice" for g in state["grocery"])
    state = api("grocery_add", name="Apples")
    assert any(g["name"] == "Apples" for g in state["grocery"])
    state = api("grocery_check", name="Apples", checked=True)
    assert next(g for g in state["grocery"] if g["name"] == "Apples")["checked"]
    assert not api("state", user="Jordan")["grocery"]
    assert all(
        g["name"] != "Apples" for g in api("grocery_remove", name="Apples")["grocery"]
    )


def test_local_recognition_and_ai_plan(api, monkeypatch):
    original = VisionService._local_chat
    # Exercise local result parsing and route dispatch without requiring model weights.
    monkeypatch.setattr(
        VisionService,
        "_local_chat",
        lambda self, prompt, image=None: (
            json.dumps(
                {
                    "foods": [
                        {"name": "Apple", "calories": 95, "portion": 1, "protein": 0.5}
                    ]
                }
            )
            if image
            else json.dumps({"ranked": ["oats", "hummus", "tofu"]})
        ),
    )
    assert api("local_recognize", image=PHOTO)["foods"][0]["name"] == "Apple"
    assert api("ai_plan")["plan"][0]["id"] == "oats"
    monkeypatch.setattr(
        VisionService, "_local_chat", lambda *args, **kwargs: '{"foods":[]}'
    )
    assert "No food detected" in api("local_recognize", 400, image=PHOTO)["error"]
    assert api("ai_plan", 400)["error"]
    monkeypatch.setattr(VisionService, "_local_chat", original)


def test_local_chat_transport(monkeypatch):
    import io

    def local_reply(req, timeout):
        assert req.full_url == "http://127.0.0.1:11434/api/chat"
        payload = json.loads(req.data)
        assert payload["stream"] is False
        assert payload["format"] == "json"
        assert payload["messages"][0]["images"]
        return io.BytesIO(
            json.dumps(
                {"message": {"content": '{"foods":[{"name":"Apple","calories":95}]}'}}
            ).encode()
        )

    monkeypatch.setattr(urllib.request, "urlopen", local_reply)
    assert VisionService().local_scan(PHOTO)[0]["name"] == "Apple"

    def fail(*args, **kw):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr(urllib.request, "urlopen", fail)
    with pytest.raises(ValueError, match="Local AI unavailable"):
        VisionService().local_scan(PHOTO)


def test_offline_sample_barcode_and_decoder(api):
    assert api("barcode", code="012345678905")["foods"][0]["name"].startswith(
        "Demo granola"
    )
    with urllib.request.urlopen(api.url + "/zxing.min.js") as response:
        assert response.status == 200 and len(response.read()) > 10000


def test_phase3_http_roundtrip(api):
    api("profile", value="renal")
    s = api(
        "add",
        meal={
            "name": "Classroom test",
            "calories": 300,
            "sodium_mg": 2500,
            "photos": ["a.jpg", "b.jpg"],
        },
    )
    assert s["alerts"][0]["nutrient"] == "sodium_mg"
    mid = s["meals"][0]["id"]
    assert api("edit", id=mid, meal={"photos": ["c.jpg"]})["meals"][0]["photos"] == [
        "c.jpg"
    ]
    assert api("undo", id=mid)["meals"][0]["photos"] == ["a.jpg", "b.jpg"]
    data = json.loads(api("export", format="json")["content"])
    assert data["meals"][0]["photos"] == ["a.jpg", "b.jpg"]
    assert "photos" in api("export", format="csv")["content"]
    assert api("edit", 400, id=mid, meal={"sodium_mg": -1})["error"]
    assert api("redo", id=mid)["meals"][0]["photos"] == ["c.jpg"]
