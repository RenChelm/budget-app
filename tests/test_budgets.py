from datetime import datetime

from budgets import (
    add_budget,
    budget_names,
    budget_of,
    find_budget,
    for_budget,
    name_problem,
    rename_budget,
    replace_settings,
    settings_for,
)

HOME = {"name": "Home", "color": [0.3, 0.6, 0.9, 1], "settings": {"mode": "monthly"}}
TRIP = {"name": "Trip", "color": None, "settings": {"mode": "weekly"}}


def test_find_budget_ignores_case():
    assert find_budget([HOME, TRIP], "trip") is TRIP
    assert find_budget([HOME, TRIP], "Work") is None


def test_name_problem_rejects_blank_names():
    assert name_problem([HOME], "") == "Please enter a budget name."


def test_name_problem_rejects_a_name_already_used_ignoring_case():
    assert name_problem([HOME, TRIP], "home") == "There's already a\nbudget named Home."


def test_name_problem_lets_a_budget_keep_or_recase_its_own_name():
    assert name_problem([HOME, TRIP], "Home", old="Home") is None
    assert name_problem([HOME, TRIP], "HOME", old="Home") is None
    assert name_problem([HOME, TRIP], "Trip", old="Home") is not None


def test_add_budget_returns_a_new_list_at_the_end():
    budgets = [HOME]
    added = add_budget(budgets, "Trip", {"mode": "weekly"})

    assert added == [HOME, TRIP]
    assert budgets == [HOME]


def test_rename_budget_keeps_its_place_and_settings():
    renamed = rename_budget([HOME, TRIP], "Home", "House")

    assert budget_names(renamed) == ["House", "Trip"]
    assert renamed[0]["settings"] is HOME["settings"]
    assert HOME["name"] == "Home"


def test_replace_settings_changes_only_that_budget():
    budgets = replace_settings([HOME, TRIP], "Trip", {"mode": "monthly"})

    assert settings_for(budgets, "Trip") == {"mode": "monthly"}
    assert settings_for(budgets, "Home") is HOME["settings"]
    assert TRIP["settings"] == {"mode": "weekly"}


def test_older_transactions_without_a_budget_belong_to_the_first_one():
    old = {"amount": 5.0, "timestamp": datetime(2026, 10, 1)}
    trip = {**old, "budget": "Trip"}

    assert budget_of(old, "Home") == "Home"
    assert budget_of(trip, "Home") == "Trip"
    assert for_budget([old, trip], "Home", "Home") == [old]
    assert for_budget([old, trip], "Trip", "Home") == [trip]
