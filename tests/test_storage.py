import json
from datetime import datetime

import pytest

from storage import (
    DEFAULT_BUDGET_SETTINGS,
    SavedData,
    decode_budget_settings,
    decode_budgets,
    decode_names,
    decode_transactions,
    read_json,
    write_json,
)


## READING AND WRITING ##

@pytest.mark.parametrize("content", [None, "", "   \n", "{not valid json"])
def test_read_json_gives_none_for_a_missing_empty_or_broken_file(tmp_path, content):
    path = tmp_path / "data.json"
    if content is not None:
        path.write_text(content)

    assert read_json(str(path)) is None


def test_read_json_gives_the_files_contents(tmp_path):
    path = tmp_path / "data.json"
    path.write_text(json.dumps([{"name": "Food"}]))

    assert read_json(str(path)) == [{"name": "Food"}]


def test_written_dates_decode_back_to_the_same_dates(tmp_path):
    path = str(tmp_path / "transactions.json")
    transactions = [{"amount": 5.0, "timestamp": datetime(2026, 8, 30, 18, 45), "category": None, "note": None}]

    write_json(path, transactions)

    assert read_json(path)[0]["timestamp"] == "2026-08-30 18:45:00"
    assert decode_transactions(read_json(path)) == transactions


## DECODING ##

def test_decode_transactions_turns_saved_text_into_dates_without_changing_what_was_read():
    raw = [{"amount": 9.99, "timestamp": "2026-07-01T12:00:00"}, {"amount": 1.0}]

    decoded = decode_transactions(raw)

    assert decoded == [{"amount": 9.99, "timestamp": datetime(2026, 7, 1, 12, 0)}, {"amount": 1.0}]
    assert raw[0]["timestamp"] == "2026-07-01T12:00:00"


def test_decode_names_loads_older_plain_names_with_no_color():
    raw = ["Lay's", {"name": "Nike", "color": [0.9, 0.3, 0.3, 1]}]

    assert decode_names(raw) == [{"name": "Lay's", "color": None}, {"name": "Nike", "color": [0.9, 0.3, 0.3, 1]}]


@pytest.mark.parametrize("decode", [decode_transactions, decode_names])
def test_decoding_nothing_saved_gives_an_empty_list(decode):
    assert decode(None) == []


def test_decode_budget_settings_with_nothing_saved_gives_the_defaults():
    assert decode_budget_settings(None) == DEFAULT_BUDGET_SETTINGS


def test_decode_budget_settings_keeps_defaults_for_anything_missing_and_turns_text_into_dates():
    raw = {
        "start_day": 15,
        "weekly_max_history": [{"from": "2026-10-15 00:00:00", "amount": 150.0}],
        "carry_overs": [{"mode": "weekly", "start": "2026-10-05", "end": "2026-10-12", "over": False, "carried": True}],
    }

    settings = decode_budget_settings(raw)

    assert settings["mode"] == "monthly" and settings["start_weekday"] == 0
    assert settings["start_day"] == 15
    assert settings["weekly_max_history"] == [{"from": datetime(2026, 10, 15), "amount": 150.0}]
    assert settings["long_week_max_history"] == []
    assert (settings["carry_overs"][0]["start"], settings["carry_overs"][0]["end"]) == (datetime(2026, 10, 5), datetime(2026, 10, 12))


def test_decoded_budget_settings_never_share_the_defaults_lists():
    settings = decode_budget_settings(None)

    assert all(settings[key] is not DEFAULT_BUDGET_SETTINGS[key] for key in ("weekly_max_history", "long_week_max_history", "carry_overs"))


## THE APP'S SAVED DATA ##

class DataApp(SavedData):
    pass


@pytest.fixture
def app(tmp_path):
    instance = DataApp()
    instance.load_saved_data(str(tmp_path), ["retailer", "brand"])
    return instance


def test_load_saved_data_with_no_files_starts_empty(app, tmp_path):
    assert (app.saved_amounts, app.saved_categories, app.saved_colors) == ([], [], [])
    assert app.saved_names == {"retailer": [], "brand": []}
    assert app.budget_settings == DEFAULT_BUDGET_SETTINGS
    assert app.names_files == {"retailer": str(tmp_path / "retailers.json"), "brand": str(tmp_path / "brands.json")}


@pytest.mark.parametrize("save, attribute, file, value", [
    ("save_transactions", "saved_amounts", "transactions.json", [{"amount": 5.0, "timestamp": datetime(2026, 10, 1)}]),
    ("save_categories", "saved_categories", "categories.json", [{"name": "Food", "color": [1, 0.6, 0.2, 1]}]),
    ("save_colors", "saved_colors", "colors.json", [[0.8, 0.4, 0.4, 1]]),
    ("save_budget_settings", "budget_settings", "budget.json", {**DEFAULT_BUDGET_SETTINGS, "start_day": 15}),
])
def test_each_save_keeps_the_new_value_and_reloads_the_same(app, tmp_path, save, attribute, file, value):
    getattr(app, save)(value)

    assert getattr(app, attribute) is value
    assert (tmp_path / file).exists()

    reloaded = DataApp()
    reloaded.load_saved_data(str(tmp_path), ["retailer", "brand"])
    assert getattr(reloaded, attribute) == value


def test_save_names_replaces_one_kind_without_changing_the_old_dict(app, tmp_path):
    old = app.saved_names
    walmart = [{"name": "Walmart", "color": None}]

    app.save_names("retailer", walmart)

    assert app.saved_names == {"retailer": walmart, "brand": []}
    assert old == {"retailer": [], "brand": []}
    assert json.loads((tmp_path / "retailers.json").read_text()) == walmart


## MULTIPLE BUDGETS ##

def test_decode_budgets_with_nothing_saved_gives_one_default_budget_that_needs_no_name():
    assert decode_budgets(None) == {
        "budgets": [{"name": "Budget", "color": None, "settings": DEFAULT_BUDGET_SETTINGS}],
        "current": "Budget",
        "needs_name": False,
        "show_all": False
    }


def test_decode_budgets_keeps_a_budget_saved_before_there_could_be_more_than_one_and_asks_for_its_name():
    decoded = decode_budgets({"start_day": 15, "weekly_max_history": [{"from": "2026-10-15 00:00:00", "amount": 150.0}]})

    assert [budget["name"] for budget in decoded["budgets"]] == ["Budget"]
    assert decoded["budgets"][0]["settings"]["start_day"] == 15
    assert decoded["budgets"][0]["settings"]["weekly_max_history"] == [{"from": datetime(2026, 10, 15), "amount": 150.0}]
    assert decoded["current"] == "Budget"
    assert decoded["needs_name"] is True


def test_decode_budgets_reads_every_budget_and_turns_their_text_into_dates():
    decoded = decode_budgets({
        "budgets": [
            {"name": "Home", "settings": {"start_day": 15}},
            {"name": "Trip", "settings": {"mode": "weekly", "weekly_max_history": [{"from": "2026-10-05 00:00:00", "amount": 90.0}]}}
        ],
        "current": "Trip",
        "needs_name": False
    })

    assert [budget["name"] for budget in decoded["budgets"]] == ["Home", "Trip"]
    assert decoded["budgets"][0]["settings"] == {**DEFAULT_BUDGET_SETTINGS, "start_day": 15}
    assert decoded["budgets"][1]["settings"]["weekly_max_history"] == [{"from": datetime(2026, 10, 5), "amount": 90.0}]
    assert (decoded["current"], decoded["needs_name"]) == ("Trip", False)


def test_decode_budgets_shows_the_first_budget_when_the_saved_one_is_missing():
    decoded = decode_budgets({"budgets": [{"name": "Home", "settings": {}}], "current": "Gone"})

    assert decoded["current"] == "Home"


def test_save_budgets_keeps_every_budget_and_the_one_shown(app, tmp_path):
    budgets = [
        {"name": "Home", "color": [0.3, 0.6, 0.9, 1], "settings": {**DEFAULT_BUDGET_SETTINGS, "start_day": 15}},
        {"name": "Trip", "color": None, "settings": {**DEFAULT_BUDGET_SETTINGS, "mode": "weekly"}}
    ]
    app.save_budgets(budgets, "Trip", needs_name=False)

    assert app.budget_settings["mode"] == "weekly"

    reloaded = DataApp()
    reloaded.load_saved_data(str(tmp_path), ["retailer", "brand"])
    assert reloaded.budgets == budgets
    assert reloaded.current_budget == "Trip"
    assert reloaded.budget_settings == budgets[1]["settings"]


def test_save_budget_settings_changes_only_the_budget_shown(app, tmp_path):
    app.save_budgets(app.budgets + [{"name": "Trip", "settings": DEFAULT_BUDGET_SETTINGS}], "Trip")
    app.save_budget_settings({**DEFAULT_BUDGET_SETTINGS, "start_day": 20})

    reloaded = DataApp()
    reloaded.load_saved_data(str(tmp_path), ["retailer", "brand"])
    assert reloaded.budgets[0]["settings"] == DEFAULT_BUDGET_SETTINGS
    assert reloaded.budgets[1]["settings"]["start_day"] == 20


def test_budget_transactions_are_the_budget_shown_with_older_ones_in_the_first_budget(app):
    old = {"amount": 5.0, "timestamp": datetime(2026, 10, 1)}
    home = {**old, "budget": "Budget"}
    trip = {**old, "budget": "Trip"}
    app.saved_amounts = [old, home, trip]
    app.save_budgets(app.budgets + [{"name": "Trip", "settings": DEFAULT_BUDGET_SETTINGS}], "Budget")

    assert app.budget_transactions() == [old, home]
    assert app.in_current_budget(old) and not app.in_current_budget(trip)

    app.save_budgets(app.budgets, "Trip")
    assert app.budget_transactions() == [trip]
