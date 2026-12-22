import dataclasses

import pytest

from mealplanner.database import Database
from mealplanner.factory import GoalRecord, RecordFactory, WeightRecord
from mealplanner.memento import EditHistory, MealEntry, MealSnapshot
from mealplanner.services import GoalService, MealService
from mealplanner.strategy import RenalLimits, StandardLimits
from mealplanner.vision import FakeVisionService


def test_memento_undo_redo_restores_exact_state():
    m = MealEntry("Soup", 200)
    h = EditHistory(m)
    h.checkpoint()
    m.edit(calories=300)
    h.checkpoint()
    m.edit(name="Big soup", portion=2)
    assert h.undo() and (m.name, m.calories, m.portion) == ("Soup", 300, 1.0)
    assert h.undo() and m.calories == 200
    assert not h.undo()
    assert h.redo() and m.calories == 300
    assert h.redo() and m.name == "Big soup"
    assert not h.redo()


def test_snapshot_is_immutable():
    snap = MealEntry("A", 10).save()
    with pytest.raises(dataclasses.FrozenInstanceError):
        snap._name = "B"
    assert isinstance(snap, MealSnapshot)


def test_history_limit_and_redo_cleared():
    m = MealEntry("A", 10)
    h = EditHistory(m, limit=2)
    for c in (20, 30, 40):
        h.checkpoint()
        m.edit(calories=c)
    assert h.undo() and h.undo() and not h.undo()
    h.redo()
    h.checkpoint()
    assert not h.redo()


def test_meal_validation_and_all_fields():
    with pytest.raises(ValueError):
        MealEntry("", 100)
    with pytest.raises(ValueError):
        MealEntry("A", -1)
    m = MealEntry("A", 100, 1, 10, 20, 30)
    m.edit(sodium_mg=1, potassium_mg=2, phosphorus_mg=3)
    assert (m.sodium_mg, m.potassium_mg, m.phosphorus_mg) == (1, 2, 3)
    with pytest.raises(ValueError):
        m.edit(calories=0)
    assert m.calories == 100


def test_strategies():
    s = StandardLimits(2000)
    assert s.name == "Standard" and s.exceeded({"calories": 2500}) == ["calories"]
    r = RenalLimits(override={"sodium_mg": 500})
    assert r.name == "Renal" and r.limits()["sodium_mg"] == 500
    assert "sodium_mg" in r.exceeded({"sodium_mg": 600})
    assert r.check({"calories": 500})["calories"] == 1500
    with pytest.raises(ValueError):
        StandardLimits(0)
    with pytest.raises(ValueError):
        RenalLimits(sodium_mg=-1)


def test_factory():
    assert isinstance(RecordFactory.create("meal", name="A", calories=5), MealEntry)
    assert isinstance(RecordFactory.create("goal", calories=1800), GoalRecord)
    assert isinstance(RecordFactory.create("weight", kg=70), WeightRecord)
    for kind, data in [("goal", {"calories": 0}), ("weight", {"kg": 0}), ("x", {})]:
        with pytest.raises(ValueError):
            RecordFactory.create(kind, **data)


@pytest.fixture
def db():
    with Database() as database:
        yield database


def test_service_log_edit_undo_persist(db):
    svc = MealService(db)
    i = svc.log_meal("u", "d", name="A", calories=100)
    svc.edit_meal(i, calories=250)
    assert svc.daily_totals("u", "d")["calories"] == 250
    assert svc.undo(i) and svc.daily_totals("u", "d")["calories"] == 100
    assert svc.redo(i) and svc.daily_totals("u", "d")["calories"] == 250
    assert not svc.redo(i)
    with pytest.raises(ValueError):
        svc.edit_meal(i, calories=-5)
    assert svc.daily_totals("u", "d")["calories"] == 250
    with pytest.raises(KeyError):
        svc.undo(999)


def test_dashboard_empty_day_and_renal_progress(db):
    svc = MealService(db)
    assert svc.daily_totals("u", "d")["calories"] == 0
    svc.log_meal("u", "d", name="Ham", calories=300, sodium_mg=900)
    svc.set_strategy(RenalLimits(sodium_mg=500))
    assert svc.progress("u", "d")["exceeded"] == ["sodium_mg"]


def test_goals_and_weights_and_restart(tmp_path):
    path = str(tmp_path / "t.db")
    with Database(path) as first:
        g = GoalService(first)
        g.set_goal("u", 1800)
        g.log_weight("u", "2026-01-02", 70)
        g.log_weight("u", "2026-01-01", 71)
        with pytest.raises(ValueError):
            g.set_goal("u", -1)
    with Database(path) as second:
        g2 = GoalService(second)
        assert g2.get_goal("u") == 1800
        assert g2.weight_history("u") == [("2026-01-01", 71), ("2026-01-02", 70)]
        assert g2.get_goal("nobody") is None


def test_vision():
    assert len(FakeVisionService().analyze("a.jpg")) == 2
    with pytest.raises(ValueError):
        FakeVisionService().analyze("")
