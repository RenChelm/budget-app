import importlib.util
import os
from datetime import datetime

import pytest

from core.budgets import for_budget
from core.storage import SavedData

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


BUDGETS = ["Everyday", "Weekend Trip", "Side Hustle", "Gifts", "Pets", "Holiday Fund"]


def test_dummy_data_loads_six_budgets_with_transactions_up_to_now(dummy_data, tmp_path):
    app = _load(dummy_data, tmp_path)

    assert [budget["name"] for budget in app.budgets] == BUDGETS
    assert app.budget_needs_name is False
    assert all(entry["timestamp"] <= NOW for entry in app.saved_amounts)
    for name in BUDGETS[:-1]:
        assert for_budget(app.saved_amounts, name, "Everyday")
    assert not for_budget(app.saved_amounts, "Holiday Fund", "Everyday")
    assert app.budgets[1]["settings"]["max_per"] == "month"
    assert app.budgets[2]["settings"]["mode"] == "weekly"
    assert app.budgets[3]["settings"]["start_on"] == "weekday" and app.budgets[3]["settings"]["four_week_start"].weekday() == 6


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


## GOING BACK MONTHS ##

def test_dummy_data_goes_back_eighteen_months_or_as_many_as_asked(dummy_data, tmp_path):
    oldest = min(entry["timestamp"] for entry in _load(dummy_data, tmp_path).saved_amounts)
    assert oldest < datetime(2025, 7, 1)

    short = dummy_data.build(NOW, seed=7, months=3)["transactions.json"]
    assert min(entry["timestamp"] for entry in short) >= datetime(2026, 9, 1)


def test_dummy_data_is_busier_around_the_holidays(dummy_data, tmp_path):
    entries = [e for e in _load(dummy_data, tmp_path).saved_amounts if e.get("budget") in (None, "Everyday")]
    count = lambda year, month: sum(1 for e in entries if (e["timestamp"].year, e["timestamp"].month) == (year, month))
    assert count(2025, 12) > count(2026, 1)


## PREDICTED SPENDING ##

def test_each_budget_shows_a_different_side_of_predicted_spending(dummy_data, tmp_path):
    from core.predictions import predict_budgets

    app = _load(dummy_data, tmp_path)
    found = {budget["name"]: prediction for budget, prediction in
             predict_budgets(app.budgets, app.saved_amounts, app.default_budget, NOW)}

    assert found["Everyday"]["based_on"] == 6 and found["Everyday"]["next_month"] is not None
    assert found["Everyday"]["projected_left"] is not None
    assert found["Gifts"]["projected_left"] is None             # No max #
    assert found["Pets"]["based_on"] == 0 and found["Pets"]["has_data"]
    assert not found["Holiday Fund"]["has_data"]


## IMPORTED BANK STATEMENTS ##

def test_dummy_data_remembers_earlier_visa_statements(dummy_data, tmp_path):
    app = _load(dummy_data, tmp_path)

    visa = app.imports["Visa"]
    assert visa["spending_is_negative"] is True and visa["date_format"] == "%m/%d/%Y"
    assert visa["seen"]
    imported = [e for e in app.saved_amounts if e["payment_method"] == "Visa" and e["timestamp"].hour == 0
                and e["note"] and e["note"].isupper()]
    assert len(imported) >= 20


def test_the_dummy_statement_has_a_row_for_every_review_note(dummy_data, tmp_path):
    from core.statement_import import MONEY_IN, SEEN, TRANSFER, TYPED_IN, check_rows, parse_rows, read_statement

    app = _load(dummy_data, tmp_path)
    data = (tmp_path / dummy_data.STATEMENT_FILE).read_bytes()
    statement = read_statement(data)
    rows, problems = parse_rows(statement, "%m/%d/%Y", True, NOW)
    notes = check_rows(rows, app.saved_amounts, "Visa", app.imports["Visa"]["seen"])

    assert {SEEN, TYPED_IN, TRANSFER, MONEY_IN, None} <= set(notes)
    assert len(problems) == 1


def test_the_old_format_has_no_imports_or_statement(dummy_data):
    files = dummy_data.build(NOW, seed=7, old_format=True)
    assert files["imports.json"] == {}
    assert dummy_data.STATEMENT_FILE not in files
