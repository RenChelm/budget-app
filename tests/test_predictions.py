from datetime import datetime

import pytest

from core.budget_periods import with_maxes
from core.past_months import months_text, past_months, past_stats, top_category, trend, trend_text
from core.predictions import based_on_text, predict, predict_budgets, weighted_average
from core.storage import decode_budget_settings

FOOD = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
GAS = {"name": "Gas", "color": [0.3, 0.6, 0.9, 1]}
NOW = datetime(2026, 12, 11, 12, 0)       # Dec 1 - Jan 1 is the current month (31 days) #


def settings(**changes):
    return {**decode_budget_settings(None), **changes}


def entry(amount, when, category=FOOD, **details):
    return {"amount": amount, "timestamp": when, "category": category, "note": None, **details}


def month_of(amount, year, month, category=FOOD):
    return entry(amount, datetime(year, month, 10), category)


## SMALL PIECES ##

def test_weighted_average_counts_recent_months_most():
    assert weighted_average([100, 100]) == 100
    assert weighted_average([0, 300]) == 200         # 2/3 of the weight on the last #


@pytest.mark.parametrize("amounts, expected", [
    ([100], None),
    ([100, 150], 0.5),
    ([200, 200, 100, 100], -0.5),
    ([0, 100], None),               # Nothing to compare with #
])
def test_trend_compares_the_recent_half_with_the_earlier_half(amounts, expected):
    assert trend(amounts) == (pytest.approx(expected) if expected is not None else None)


@pytest.mark.parametrize("share, text", [
    (None, "Not enough months yet"), (0.02, "Steady"), (-0.04, "Steady"), (0.123, "Up 12%"), (-0.5, "Down 50%"),
])
def test_trend_text(share, text):
    assert trend_text(share) == text


def test_based_on_text():
    assert based_on_text(0) == "From this month's spending so far"
    assert based_on_text(1) == "From the last 1 month"
    assert based_on_text(6) == "From the last 6 months"


def test_top_category_is_the_most_spent_across_the_months_per_month():
    periods = [{"categories": [{"name": "Food", "color": None, "amount": 60}, {"name": "Gas", "color": None, "amount": 50}]},
               {"categories": [{"name": "Gas", "color": None, "amount": 30}]}]
    assert top_category(periods) == {"name": "Gas", "color": None, "amount": 80, "per_month": 40}
    assert top_category([{"categories": []}]) is None


## ONE BUDGET ##

def test_this_month_is_whats_spent_plus_the_past_daily_rate_for_the_time_left():
    # Nov (30 days) spent $300: $10 a day. 20.5 days are left of December #
    transactions = [month_of(300, 2026, 11), entry(50, datetime(2026, 12, 2))]
    prediction = predict(transactions, settings(), NOW)

    assert prediction["spent"] == 50
    assert prediction["based_on"] == 1
    assert prediction["days_left"] == 21
    assert prediction["projected"] == pytest.approx(50 + 10 * 20.5)
    assert prediction["next_month"] == 300


def test_with_no_finished_months_this_months_pace_is_used():
    # $110 over 11 days so far (today counts): $10 a day #
    prediction = predict([entry(110, datetime(2026, 12, 3))], settings(), NOW)

    assert prediction["based_on"] == 0
    assert prediction["projected"] == pytest.approx(110 + 10 * 20.5)
    assert prediction["next_month"] is None


def test_only_the_last_six_finished_months_count_and_left_out_transactions_dont():
    transactions = [month_of(1000, 2026, 1)] + [month_of(100 * m, 2026, m) for m in range(6, 12)]
    transactions.append({**month_of(500, 2026, 11), "in_budget": False})
    prediction = predict(transactions, settings(), NOW)

    assert prediction["based_on"] == 6
    weights = range(1, 7)
    expected = sum(w * 100 * m for w, m in zip(weights, range(6, 12))) / sum(weights)
    assert prediction["next_month"] == round(expected, 2)


def test_the_max_says_whats_predicted_left_or_over():
    under = with_maxes(settings(), datetime(2026, 1, 1), weekly_max=200.0, long_week_max=None)
    prediction = predict([month_of(300, 2026, 11)], under, NOW)
    assert prediction["budget"] == 800
    assert prediction["projected_left"] == pytest.approx(800 - prediction["projected"])

    over = with_maxes(settings(), datetime(2026, 1, 1), weekly_max=10.0, long_week_max=None)
    assert predict([month_of(300, 2026, 11)], over, NOW)["projected_left"] < 0


def test_no_max_and_no_spending():
    prediction = predict([], settings(), NOW)
    assert prediction["projected_left"] is None
    assert prediction["projected"] == 0
    assert not prediction["has_data"]


def test_weekly_mode_months_are_months_of_weeks():
    prediction = predict([month_of(280, 2026, 11)], settings(mode="weekly"), NOW)
    assert (prediction["end"] - prediction["start"]).days % 7 == 0
    assert prediction["based_on"] >= 1


## EVERY BUDGET ##

def test_every_budget_is_predicted_from_its_own_transactions_a_to_z():
    budgets = [{"name": "trip", "color": None, "settings": settings()},
               {"name": "Everyday", "color": None, "settings": settings()}]
    transactions = [month_of(300, 2026, 11), {**month_of(90, 2026, 11), "budget": "trip"}]
    found = predict_budgets(budgets, transactions, "Everyday", NOW)

    assert [budget["name"] for budget, _ in found] == ["Everyday", "trip"]
    assert [prediction["next_month"] for _, prediction in found] == [300, 90]


def test_predictions_leave_out_how_past_months_went():
    prediction = predict([month_of(300, 2026, 11)], settings(), NOW)
    assert not {"average", "trend", "top_category"} & prediction.keys()


## HOW THE PAST MONTHS WENT (SPENDING HISTORY) ##

def test_past_months_are_up_to_six_before_the_page():
    periods = list(range(10))
    assert past_months(periods, 9) == [3, 4, 5, 6, 7, 8]
    assert past_months(periods, 2) == [0, 1]
    assert past_months(periods, 0) == []


def test_past_stats_average_trend_and_biggest_category():
    periods = [{"spent": 100, "categories": [{"name": "Food", "color": None, "amount": 100}]},
               {"spent": 150, "categories": [{"name": "Food", "color": None, "amount": 150}]}]
    stats = past_stats(periods)
    assert stats["months"] == 2 and stats["average"] == 125
    assert stats["trend"] == pytest.approx(0.5)
    assert stats["top_category"]["name"] == "Food" and stats["top_category"]["per_month"] == 125
    assert past_stats([]) is None


def test_months_text():
    assert months_text(1) == "1 month" and months_text(6) == "6 months"
