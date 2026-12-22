"""Regression tests for the three Phase 3 change requests."""

import csv
import io
import json

import pytest

from mealplanner.database import Database
from mealplanner.memento import EditHistory, MealEntry
from mealplanner.services import MealService
from webapp import Application

DAY = "2026-12-21"


def call(app, action, user="Alex", **kwargs):
    return app.dispatch({"action": action, "day": DAY, "user": user, **kwargs})


def test_observer_notifications_and_undo():
    class Recorder:
        def __init__(self):
            self.events = []

        def update(self, user, day, alerts):
            self.events.append((user, day, alerts))

    with Database() as db:
        app = Application(db)
        recorder = Recorder()
        app.meals.alerts.subscribe(recorder)
        app.meals.alerts.subscribe(recorder)
        call(app, "profile", value="renal")
        # Direct service mutation also notifies the observer, without a dashboard.
        mid = app.meals.log_meal(
            "Alex", DAY, name="Test meal", calories=250, sodium_mg=2500
        )
        user, day, alerts = recorder.events[-1]
        assert (user, day) == ("Alex", DAY)
        assert len(alerts) == 1 and alerts[0].nutrient == "sodium_mg"
        state = call(app, "state")
        assert state["alerts"] == [
            {"nutrient": "sodium_mg", "total": 2500, "limit": 2000}
        ]
        assert not call(app, "state", user="Jordan")["alerts"]
        assert not call(app, "edit", id=mid, meal={"sodium_mg": 100})["alerts"]
        assert call(app, "undo", id=mid)["alerts"]
        assert not call(app, "redo", id=mid)["alerts"]
        assert call(app, "edit", id=mid, meal={"sodium_mg": 2500})["alerts"]
        assert not call(app, "profile", value="standard")["alerts"]
        assert call(app, "profile", value="renal")["alerts"]
        assert not call(app, "delete", id=mid)["alerts"]
        app.meals.alerts.unsubscribe(recorder)
        count = len(recorder.events)
        call(app, "state")
        assert len(recorder.events) == count


def test_export_strategies_and_isolation():
    with Database() as db:
        app = Application(db)
        call(
            app,
            "add",
            meal={"name": "=Test meal", "calories": 250, "photos": ["a.jpg", "b.jpg"]},
        )
        call(app, "add", user="Jordan", meal={"name": "Other", "calories": 123})
        result = call(app, "export", format="json")
        assert result["filename"].endswith(".json")
        data = json.loads(result["content"])
        assert data["day"] == DAY
        assert len(data["meals"]) == 1
        assert data["meals"][0]["photos"] == ["a.jpg", "b.jpg"]
        result = call(app, "export", format="csv")
        assert result["filename"].endswith(".csv")
        rows = list(csv.DictReader(io.StringIO(result["content"])))
        assert len(rows) == 1
        assert rows[0]["name"] == "'=Test meal"
        assert json.loads(rows[0]["photos"]) == ["a.jpg", "b.jpg"]
        assert (
            json.loads(call(app, "export", user="Sam", format="json")["content"])[
                "meals"
            ]
            == []
        )
        with pytest.raises(ValueError, match="JSON or CSV"):
            call(app, "export", format="xml")


def test_photo_snapshot_immutable_and_validation():
    names = ["a.jpg", "b.jpg"]
    entry = MealEntry("Test", 250, photos=names)
    history = EditHistory(entry)
    snapshot = entry.save()
    names.append("c.jpg")
    assert entry.photos == ("a.jpg", "b.jpg")
    history.checkpoint()
    entry.edit(photos=["c.jpg"])
    assert history.undo() and entry.photos == snapshot._photos
    assert history.redo() and entry.photos == ("c.jpg",)
    for invalid in ("bad.jpg", ["../bad.jpg"], ["bad\n.jpg"], [""]):
        with pytest.raises(ValueError):
            entry.edit(photos=invalid)


def test_photo_edits_persist_and_validate_before_checkpoint(tmp_path):
    path = tmp_path / "photos.db"
    with Database(path) as db:
        app = Application(db)
        state = call(
            app,
            "add",
            meal={"name": "Photo test", "calories": 300, "photos": ["a.jpg", "b.jpg"]},
        )
        mid = state["meals"][0]["id"]
        call(app, "edit", id=mid, meal={"photos": ["c.jpg"]})
        assert call(app, "undo", id=mid)["meals"][0]["photos"] == ("a.jpg", "b.jpg")
        with pytest.raises(ValueError):
            call(app, "edit", id=mid, meal={"photos": ["../bad.jpg"]})
        assert call(app, "redo", id=mid)["meals"][0]["photos"] == ("c.jpg",)
        call(app, "undo", id=mid)
        with pytest.raises(ValueError):
            call(app, "edit", user="Jordan", id=mid, meal={"photos": []})
    with Database(path) as db:
        assert db.get_meal(mid).photos == ("a.jpg", "b.jpg")
        svc = MealService(db)
        assert svc.list_meals("Alex", DAY)[0]["photos"] == ("a.jpg", "b.jpg")
