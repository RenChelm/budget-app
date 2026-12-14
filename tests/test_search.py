from datetime import datetime

import pytest

from core.search import matches, results_text, scope_bounds, search_transactions, step_scope

COFFEE = {"name": "Coffee", "color": [0.5, 0.3, 0.1, 1]}
MONTHLY = {"mode": "monthly", "start_day": 1}
WEEKLY = {"mode": "weekly", "start_weekday": 0}


def entry(amount=4.5, when=datetime(2026, 12, 8, 17, 30), category=COFFEE, **details):
    return {"amount": amount, "timestamp": when, "category": category, "note": None, **details}


## WHAT EACH FIELD IS SEARCHED BY ##

@pytest.mark.parametrize("query", [
    "coffee", "COFFEE", "$4.50", "4.50", "Dec 8", "dec 08", "December 8, 2026", "12/8/2026", "12/08/2026",
    "2026-12-08", "Tuesday", "5:30 PM", "05:30 pm", "latte", "Corner", "bean co", "debit",
])
def test_everything_searches_every_field(query):
    found = entry(note="Oat latte", retailer="Corner Cafe", brand="Bean Co", payment_method="Debit")
    assert matches(found, query)


@pytest.mark.parametrize("field, hit, miss", [
    ("amount", "4.50", "coffee"),
    ("date", "december", "4.50"),
    ("category", "coffee", "latte"),
    ("note", "latte", "coffee"),
    ("retailer", "corner", "bean"),
    ("brand", "bean", "corner"),
    ("payment_method", "debit", "corner"),
])
def test_one_field_searches_only_that_field(field, hit, miss):
    found = entry(note="Oat latte", retailer="Corner Cafe", brand="Bean Co", payment_method="Debit")
    assert matches(found, hit, field)
    assert not matches(found, miss, field)


def test_the_budget_is_never_searched():
    assert not matches(entry(budget="Holiday"), "holiday")


def test_every_word_has_to_be_found_somewhere():
    found = entry(retailer="Corner Cafe", payment_method="Debit")
    assert matches(found, "corner debit")
    assert not matches(found, "corner credit")


def test_a_blank_search_finds_nothing():
    assert not matches(entry(), "")
    assert not matches(entry(), "   ")


def test_uncategorized_refunds_and_left_out_transactions_can_be_found():
    assert matches(entry(category=None), "uncategorized")
    assert matches(entry(amount=-5.0), "-$5.00")
    assert matches(entry(in_budget=False), "not in budget")
    assert not matches(entry(), "not in budget")


## SEARCHING A LIST ##

def test_search_lists_matches_with_their_place_in_the_list_newest_first():
    transactions = [
        entry(when=datetime(2026, 12, 1)), entry(category=None), entry(when=datetime(2026, 12, 20)),
    ]
    found = search_transactions(transactions, "coffee")
    assert [index for index, _ in found] == [2, 0]


def test_search_can_be_sorted_by_amount_and_kept_to_dates_and_a_budget():
    transactions = [
        entry(9.0, datetime(2026, 11, 30)), entry(3.0, datetime(2026, 12, 2)), entry(6.0, datetime(2026, 12, 3)),
        entry(1.0, datetime(2026, 12, 4), budget="Other"),
    ]
    found = search_transactions(
        transactions, "coffee", bounds=(datetime(2026, 12, 1), datetime(2027, 1, 1)),
        keep=lambda e: e.get("budget") != "Other", sort_by="amount", descending=False,
    )
    assert [index for index, _ in found] == [1, 2]


def test_results_text_counts_and_adds_up_only_whats_in_the_budget():
    pairs = [(0, entry(4.5)), (1, entry(2.0, in_budget=False))]
    assert results_text(pairs) == "2 transactions · $4.50 spent"
    assert results_text(pairs[:1]) == "1 transaction · $4.50 spent"


## MONTHS AND WEEKS ##

def test_all_time_has_no_bounds():
    assert scope_bounds("all", datetime(2026, 12, 8), MONTHLY) is None


def test_a_month_is_the_budget_period_and_a_week_is_one_of_its_weeks():
    assert scope_bounds("month", datetime(2026, 12, 8), MONTHLY) == (datetime(2026, 12, 1), datetime(2027, 1, 1))
    assert scope_bounds("week", datetime(2026, 12, 8), MONTHLY) == (datetime(2026, 12, 8), datetime(2026, 12, 15))
    # The month's last week takes its leftover days #
    assert scope_bounds("week", datetime(2026, 12, 30), MONTHLY) == (datetime(2026, 12, 22), datetime(2027, 1, 1))


def test_stepping_moves_a_month_or_week_at_a_time():
    month = scope_bounds("month", datetime(2026, 12, 8), MONTHLY)
    assert step_scope("month", month, MONTHLY, -1) == (datetime(2026, 11, 1), datetime(2026, 12, 1))
    assert step_scope("month", month, MONTHLY, 1) == (datetime(2027, 1, 1), datetime(2027, 2, 1))

    week = (datetime(2026, 12, 1), datetime(2026, 12, 8))
    assert step_scope("week", week, MONTHLY, -1) == (datetime(2026, 11, 22), datetime(2026, 12, 1))


def test_weekly_mode_weeks_are_seven_days():
    week = scope_bounds("week", datetime(2026, 12, 9), WEEKLY)
    assert (week[1] - week[0]).days == 7 and week[0].weekday() == 0
    assert step_scope("week", week, WEEKLY, 1)[0] == week[1]
