import importlib.util
import os
from datetime import datetime

import pytest

from budgets import for_budget
from storage import SavedData

SCRIPT = os.path.join(os.path.dirname(os.path.dirname(__file__)), "scripts", "dummy_data.py")
NOW = datetime(2026, 12, 8, 17, 30)


@pytest.fixture(scope="module")
def dummy_data():
    spec = importlib.util.spec_from_file_location("dummy_data", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class DataApp(SavedData):
    pass


def _load(dummy_data, tmp_path, **kwargs):
    dummy_data.write_desktop(dummy_data.build(NOW, seed=7, **kwargs), str(tmp_path))
    app = DataApp()
    app.load_saved_data(str(tmp_path), ["retailer", "brand", "payment_method"])
    return app


def test_dummy_data_loads_four_budgets_with_transactions_up_to_now(dummy_data, tmp_path):
    app = _load(dummy_data, tmp_path)

    assert [budget["name"] for budget in app.budgets] == ["Everyday", "Weekend Trip", "Side Hustle", "Gifts"]
    assert app.budget_needs_name is False
    assert all(entry["timestamp"] <= NOW for entry in app.saved_amounts)
    for budget in app.budgets:
        assert for_budget(app.saved_amounts, budget["name"], "Everyday")
    assert app.budgets[1]["settings"]["max_per"] == "month"
    assert app.budgets[2]["settings"]["mode"] == "weekly"


def test_dummy_data_covers_refunds_money_coming_in_and_older_transactions_without_a_budget(dummy_data, tmp_path):
    app = _load(dummy_data, tmp_path)
    entries = app.saved_amounts

    assert any(entry["amount"] < 0 and entry["note"].startswith("Refund") for entry in entries)
    assert any(entry["amount"] < 0 and entry["note"] == "Paid back by Sam" for entry in entries)
    assert any(entry["in_budget"] is False for entry in entries)
    assert any("budget" not in entry for entry in entries)
    assert any(entry["category"] is None for entry in entries)


def test_dummy_data_in_the_old_format_asks_for_the_budgets_name(dummy_data, tmp_path):
    app = _load(dummy_data, tmp_path, old_format=True)

    assert [budget["name"] for budget in app.budgets] == ["Budget"]
    assert app.budget_needs_name is True
    assert all("budget" not in entry for entry in app.saved_amounts)


def test_writing_dummy_data_backs_up_whats_there(dummy_data, tmp_path):
    data_dir = tmp_path / "budget"
    data_dir.mkdir()
    (data_dir / "transactions.json").write_text("[]")

    dummy_data.write_desktop(dummy_data.build(NOW, seed=7), str(data_dir))

    backups = [path for path in tmp_path.iterdir() if path.name.startswith("budget-backup-")]
    assert len(backups) == 1
    assert (backups[0] / "transactions.json").read_text() == "[]"
