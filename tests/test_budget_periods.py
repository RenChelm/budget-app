from datetime import datetime, timedelta

import pytest

from core.budget_periods import (
    carry_over_choice,
    category_totals,
    format_money,
    format_period,
    format_range,
    four_week_period_start,
    history_periods,
    name_totals,
    next_period_start,
    next_weekly_period_start,
    pending_carry_over,
    period_bounds,
    period_start,
    period_weeks,
    set_carry_over,
    set_weekly_max,
    summarize_week,
    week_start,
    week_summary,
    weekly_max_for,
    weekly_period_start,
    with_period_changes,
)
from helpers import make_entry

FOOD = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
GAS = {"name": "Gas", "color": [0.3, 0.6, 0.9, 1]}


def make_settings(mode="monthly", start_day=1, start_weekday=0, weekly_max_history=None,
                  long_week_max_history=None, carry_overs=None):
    return {
        "mode": mode,
        "start_day": start_day,
        "start_weekday": start_weekday,
        "weekly_max_history": weekly_max_history or [],
        "long_week_max_history": long_week_max_history or [],
        "carry_overs": carry_overs or [],
    }


## PERIOD BOUNDARIES ##

@pytest.mark.parametrize("moment, expected", [
    (datetime(2026, 10, 22, 9, 30), datetime(2026, 10, 15)),
    (datetime(2026, 10, 15, 0, 0), datetime(2026, 10, 15)),        # Starts at midnight on the start day #
    (datetime(2026, 10, 14, 23, 59), datetime(2026, 9, 15)),       # Last minute of the previous period #
    (datetime(2027, 1, 3), datetime(2026, 12, 15)),                # Crosses the year boundary #
])
def test_period_start_on_the_15th(moment, expected):
    assert period_start(moment, 15) == expected


@pytest.mark.parametrize("moment, expected", [
    (datetime(2026, 2, 10), datetime(2026, 1, 31)),
    (datetime(2026, 2, 28, 8, 0), datetime(2026, 2, 28)),          # 31st falls back to Feb 28 #
    (datetime(2026, 3, 15), datetime(2026, 2, 28)),
    (datetime(2028, 2, 29, 8, 0), datetime(2028, 2, 29)),          # Leap year #
    (datetime(2026, 4, 30), datetime(2026, 4, 30)),
])
def test_period_start_clamps_start_day_to_short_months(moment, expected):
    assert period_start(moment, 31) == expected


def test_next_period_start_returns_to_full_start_day_after_short_month():
    assert next_period_start(datetime(2026, 2, 28), 31) == datetime(2026, 3, 31)
    assert next_period_start(datetime(2026, 12, 15), 15) == datetime(2027, 1, 15)


def test_period_weeks_gives_leftover_days_to_week_four():
    start = datetime(2026, 10, 15)
    weeks = period_weeks(start, next_period_start(start, 15))

    assert [(we - ws).days for ws, we in weeks] == [7, 7, 7, 10]
    assert weeks[0][0] == start
    assert weeks[-1][1] == datetime(2026, 11, 15)


def test_period_weeks_in_february_are_all_seven_days():
    start = datetime(2026, 2, 1)
    weeks = period_weeks(start, next_period_start(start, 1))

    assert [(we - ws).days for ws, we in weeks] == [7, 7, 7, 7]


## WEEKLY MODE BOUNDARIES ##

@pytest.mark.parametrize("moment, start_weekday, expected", [
    (datetime(2026, 10, 29, 15, 0), 0, datetime(2026, 10, 26)),    # Thursday, weeks start Monday #
    (datetime(2026, 10, 26, 0, 0), 0, datetime(2026, 10, 26)),     # Starts at midnight on the start weekday #
    (datetime(2026, 10, 25, 23, 59), 0, datetime(2026, 10, 19)),   # Sunday is the last day of a Monday week #
    (datetime(2026, 10, 29), 6, datetime(2026, 10, 25)),           # Weeks start Sunday #
    (datetime(2027, 1, 2), 0, datetime(2026, 12, 28)),             # Crosses the year boundary #
])
def test_week_start(moment, start_weekday, expected):
    assert week_start(moment, start_weekday) == expected


@pytest.mark.parametrize("moment, expected", [
    (datetime(2026, 10, 29), datetime(2026, 10, 5)),
    (datetime(2026, 11, 1, 20, 0), datetime(2026, 10, 5)),         # Its week started Oct 26, so it's October's #
    (datetime(2026, 10, 3), datetime(2026, 9, 7)),                 # Its week started Sep 28, so it's September's #
    (datetime(2026, 11, 2), datetime(2026, 11, 2)),
    (datetime(2027, 1, 2), datetime(2026, 12, 7)),
])
def test_weekly_period_start_is_the_month_the_week_starts_in(moment, expected):
    assert weekly_period_start(moment, 0) == expected


def test_next_weekly_period_start_is_next_months_first_start_weekday():
    assert next_weekly_period_start(datetime(2026, 10, 5), 0) == datetime(2026, 11, 2)
    assert next_weekly_period_start(datetime(2026, 12, 7), 0) == datetime(2027, 1, 4)
    assert next_weekly_period_start(datetime(2026, 10, 4), 6) == datetime(2026, 11, 1)  # Nov 1 is a Sunday #


def test_weekly_period_weeks_are_all_seven_days_four_or_five_of_them():
    october = period_weeks(*period_bounds(datetime(2026, 10, 29), make_settings("weekly")))
    november = period_weeks(*period_bounds(datetime(2026, 11, 20), make_settings("weekly")))

    assert [(we - ws).days for ws, we in october] == [7, 7, 7, 7]
    assert [(we - ws).days for ws, we in november] == [7, 7, 7, 7, 7]
    assert november[0][0] == datetime(2026, 11, 2)
    assert november[-1][1] == datetime(2026, 12, 7)
    assert all(ws.weekday() == 0 for ws, we in october + november)


def test_period_bounds_follows_the_mode():
    moment = datetime(2026, 10, 29)

    assert period_bounds(moment, make_settings("monthly", start_day=15)) == (datetime(2026, 10, 15), datetime(2026, 11, 15))
    assert period_bounds(moment, make_settings("weekly", start_day=15)) == (datetime(2026, 10, 5), datetime(2026, 11, 2))
    assert period_bounds(moment, make_settings("weekly", start_weekday=6)) == (datetime(2026, 10, 4), datetime(2026, 11, 1))


## 4-WEEK MONTHS (MONTHLY, STARTING ON A WEEKDAY) ##

NOV_29 = datetime(2026, 11, 29)     # A Sunday #
DEC_13 = datetime(2026, 12, 13, 9, 0)


def four_week_settings(four_week_start=NOV_29, start_weekday=6, **kwargs):
    return {**make_settings(start_weekday=start_weekday, **kwargs), "start_on": "weekday", "four_week_start": four_week_start}


@pytest.mark.parametrize("moment, expected", [
    (datetime(2026, 12, 13, 9, 30), NOV_29),
    (datetime(2026, 12, 26, 23, 59), NOV_29),                      # Last minute of it #
    (datetime(2026, 12, 27), datetime(2026, 12, 27)),               # 4 weeks on #
    (datetime(2026, 11, 28, 23, 59), datetime(2026, 11, 1)),        # Before the one they're counted from #
])
def test_four_week_period_start_counts_four_weeks_either_way(moment, expected):
    assert four_week_period_start(moment, NOV_29) == expected


def test_four_week_months_are_four_seven_day_weeks_starting_on_the_weekday():
    start, end = period_bounds(DEC_13, four_week_settings())
    weeks = period_weeks(start, end)

    assert (start, end) == (NOV_29, datetime(2026, 12, 27))
    assert [(we - ws).days for ws, we in weeks] == [7, 7, 7, 7]
    assert all(ws.weekday() == 6 for ws, we in weeks)


def test_four_week_months_only_apply_to_monthly_mode_starting_on_a_weekday():
    weekly = {**four_week_settings(), "mode": "weekly"}
    by_day = {**four_week_settings(), "start_on": "day"}

    assert period_bounds(DEC_13, weekly) == (datetime(2026, 12, 6), datetime(2027, 1, 3))
    assert period_bounds(DEC_13, by_day) == (datetime(2026, 12, 1), datetime(2027, 1, 1))


def test_turning_on_four_week_months_starts_the_current_one_with_the_week_holding_the_months_start():
    # Dec 1 is a Tuesday, so the month starts the Sunday before #
    settings = with_period_changes(make_settings(), {"start_on": "weekday", "start_weekday": 6}, DEC_13)

    assert settings["four_week_start"] == NOV_29
    assert period_bounds(DEC_13, settings) == (NOV_29, datetime(2026, 12, 27))


def test_turning_on_four_week_months_from_weekly_mode_starts_with_that_months_first_week():
    settings = with_period_changes(make_settings("weekly", start_weekday=6), {"mode": "monthly", "start_on": "weekday"}, DEC_13)

    assert settings["four_week_start"] == datetime(2026, 12, 6)


def test_four_week_months_on_the_same_weekday_stay_where_they_are():
    # Even after switching to weekly mode and back months later #
    weekly = {**four_week_settings(), "mode": "weekly"}

    assert with_period_changes(weekly, {"mode": "monthly"}, datetime(2027, 3, 1))["four_week_start"] == NOV_29
    assert with_period_changes(four_week_settings(), {"start_day": 20}, DEC_13)["four_week_start"] == NOV_29


def test_picking_another_weekday_moves_four_week_months_to_the_week_holding_the_current_ones_start():
    settings = with_period_changes(four_week_settings(), {"start_weekday": 0}, DEC_13)     # Monday #

    assert settings["four_week_start"] == datetime(2026, 11, 23)
    assert period_bounds(DEC_13, settings) == (datetime(2026, 11, 23), datetime(2026, 12, 21))


def test_period_changes_without_four_week_months_leave_them_alone():
    assert with_period_changes(make_settings(), {"start_day": 15}, DEC_13) == {**make_settings(), "start_day": 15}
    assert "four_week_start" not in with_period_changes(make_settings(), {"mode": "weekly", "start_on": "weekday"}, DEC_13)


def test_four_week_months_in_history_have_no_long_week_and_add_leftovers_as_months():
    settings = four_week_settings(
        weekly_max_history=[{"from": datetime(2026, 11, 1), "amount": 100.0}],
        long_week_max_history=[{"from": datetime(2026, 11, 1), "amount": 200.0}],
    )
    transactions = [make_entry(300.0, datetime(2026, 11, 10))]

    periods = history_periods(transactions, settings, DEC_13)
    last, current = pending_carry_over(periods, "monthly")

    assert [(p["start"], p["end"]) for p in periods] == [(datetime(2026, 11, 1), NOV_29), (NOV_29, datetime(2026, 12, 27))]
    assert [w["budget"] for w in periods[0]["weeks"]] == [100.0] * 4
    assert (last["start"], last["carry_over"]["amount"], current["start"]) == (datetime(2026, 11, 1), 100.0, NOV_29)

    settings["carry_overs"] = [answer(datetime(2026, 11, 1), NOV_29, mode="monthly")]
    current = history_periods(transactions, settings, DEC_13)[-1]

    assert [w["carried_in"] for w in current["weeks"]] == [25.0] * 4
    assert current["budget"] == 500.0


## WEEKLY MAX ##

def test_weekly_max_for_without_history_is_none():
    assert weekly_max_for(datetime(2026, 10, 15), []) is None


def test_weekly_max_for_uses_the_change_in_effect():
    history = [
        {"from": datetime(2026, 9, 15), "amount": 150.0},
        {"from": datetime(2026, 11, 15), "amount": 200.0},
    ]

    assert weekly_max_for(datetime(2026, 7, 15), history) == 150.0    # Earliest also covers older periods #
    assert weekly_max_for(datetime(2026, 10, 15), history) == 150.0
    assert weekly_max_for(datetime(2026, 11, 15), history) == 200.0


def test_set_weekly_max_keeps_past_periods_and_replaces_same_period_edits():
    history = set_weekly_max([], datetime(2026, 9, 15), 150.0)
    history = set_weekly_max(history, datetime(2026, 10, 15), 175.0)
    history = set_weekly_max(history, datetime(2026, 10, 15), 200.0)

    assert history == [
        {"from": datetime(2026, 9, 15), "amount": 150.0},
        {"from": datetime(2026, 10, 15), "amount": 200.0},
    ]


def test_set_weekly_max_skips_unchanged_amount():
    history = [{"from": datetime(2026, 9, 15), "amount": 150.0}]

    assert set_weekly_max(history, datetime(2026, 10, 15), 150.0) is history


def test_set_weekly_max_can_clear_the_limit():
    history = set_weekly_max([{"from": datetime(2026, 9, 15), "amount": 150.0}], datetime(2026, 10, 15), None)

    assert weekly_max_for(datetime(2026, 10, 15), history) is None
    assert weekly_max_for(datetime(2026, 9, 15), history) == 150.0


## WEEK SUMMARY ##

WEEK_START, WEEK_END = datetime(2026, 10, 15), datetime(2026, 10, 22)


def test_summarize_week_totals_only_entries_inside_the_week():
    transactions = [
        make_entry(10.0, WEEK_START - timedelta(minutes=1)),
        make_entry(20.0, WEEK_START, FOOD),
        make_entry(30.0, WEEK_END - timedelta(minutes=1), FOOD),
        make_entry(40.0, WEEK_END),
    ]

    week = summarize_week(transactions, WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1))

    assert week["spent"] == 50.0
    assert week["count"] == 2
    assert week["left"] == 50.0
    assert week["status"] == "past"


def test_summarize_week_picks_top_category_by_amount():
    transactions = [
        make_entry(5.0, WEEK_START, FOOD),
        make_entry(5.0, WEEK_START, FOOD),
        make_entry(30.0, WEEK_START, GAS),
    ]

    week = summarize_week(transactions, WEEK_START, WEEK_END, None, datetime(2026, 11, 1))

    assert week["top_category"]["name"] == "Gas"
    assert week["top_category"]["color"] == GAS["color"]
    assert week["top_share"] == pytest.approx(0.75)
    assert week["left"] is None


def test_summarize_week_groups_uncategorized_entries():
    transactions = [make_entry(8.0, WEEK_START), make_entry(4.0, WEEK_START), make_entry(10.0, WEEK_START, FOOD)]

    week = summarize_week(transactions, WEEK_START, WEEK_END, None, datetime(2026, 11, 1))

    assert week["top_category"] == {"name": None, "color": None, "amount": 12.0}


def test_summarize_week_with_no_spending_has_no_top_category():
    week = summarize_week([], WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1))

    assert week["top_category"] is None
    assert week["spent"] == 0
    assert week["left"] == 100.0


def test_summarize_week_adds_carried_in_budget():
    week = summarize_week([make_entry(30.0, WEEK_START)], WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1), carried_in=25.0)

    assert week["weekly_max"] == 100.0
    assert week["carried_in"] == 25.0
    assert week["budget"] == 125.0
    assert week["left"] == 95.0


def test_summarize_week_ignores_carried_in_without_a_max():
    week = summarize_week([], WEEK_START, WEEK_END, None, datetime(2026, 11, 1), carried_in=25.0)

    assert week["carried_in"] == 0
    assert week["budget"] is None
    assert week["left"] is None


def test_summarize_week_reports_overspending_as_negative_left():
    week = summarize_week([make_entry(130.0, WEEK_START)], WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1))

    assert week["left"] == -30.0


@pytest.mark.parametrize("now, status, days_left", [
    (datetime(2026, 10, 14, 23, 0), "upcoming", 0),
    (datetime(2026, 10, 15, 8, 0), "current", 7),
    (datetime(2026, 10, 21, 23, 0), "current", 1),     # Last day still counts today #
    (datetime(2026, 10, 22, 0, 0), "past", 0),
])
def test_summarize_week_status_and_days_left(now, status, days_left):
    week = summarize_week([], WEEK_START, WEEK_END, 100.0, now)

    assert week["status"] == status
    assert week["days_left"] == days_left


def test_summarize_week_leaves_out_transactions_not_in_the_budget():
    transactions = [make_entry(30.0, WEEK_START, FOOD), {**make_entry(500.0, WEEK_START, GAS), "in_budget": False}]

    week = summarize_week(transactions, WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1))

    assert (week["spent"], week["count"], week["left"]) == (30.0, 1, 70.0)
    assert week["top_category"]["name"] == "Food"
    assert week["top_share"] == 1


## HISTORY ##

def test_history_periods_runs_from_oldest_transaction_to_current_period():
    transactions = [make_entry(12.0, datetime(2026, 8, 20)), make_entry(3.0, datetime(2026, 10, 16), FOOD)]
    history = [{"from": datetime(2026, 9, 15), "amount": 150.0}]

    periods = history_periods(transactions, make_settings(start_day=15, weekly_max_history=history), datetime(2026, 10, 22, 9, 0))

    assert [p["start"] for p in periods] == [datetime(2026, 8, 15), datetime(2026, 9, 15), datetime(2026, 10, 15)]
    assert periods[-1]["end"] == datetime(2026, 11, 15)
    assert all(len(p["weeks"]) == 4 for p in periods)
    assert all(p["weekly_max"] == 150.0 for p in periods)
    assert periods[0]["weeks"][0]["spent"] == 12.0
    assert [w["status"] for w in periods[-1]["weeks"]] == ["past", "current", "upcoming", "upcoming"]


def test_history_periods_break_each_periods_spending_down_by_category():
    transactions = [
        make_entry(5.0, datetime(2026, 9, 20), GAS),                # Last period, so not counted #
        make_entry(8.0, datetime(2026, 10, 16), FOOD),
        make_entry(4.0, datetime(2026, 10, 18)),
        make_entry(20.0, datetime(2026, 10, 21), GAS),
        make_entry(6.0, datetime(2026, 11, 2), FOOD),               # Later week of the same period #
    ]

    periods = history_periods(transactions, make_settings(start_day=15), datetime(2026, 11, 3))

    assert [(c["name"], c["amount"]) for c in periods[-1]["categories"]] == [("Gas", 20.0), ("Food", 14.0), (None, 4.0)]
    assert periods[-1]["categories"][0]["color"] == GAS["color"]
    assert [(c["name"], c["amount"]) for c in periods[0]["categories"]] == [("Gas", 5.0)]


def test_name_totals_add_up_each_name_biggest_first_leaving_out_entries_without_one():
    entries = [
        {"amount": 4.0, "retailer": "Target"},
        {"amount": 9.0, "retailer": "Walmart"},
        {"amount": 3.0, "retailer": None},
        {"amount": 2.0},                                    # From before retailers existed #
        {"amount": 4.0, "retailer": "Target"},
        {"amount": 8.0, "retailer": "Aldi"},
    ]

    assert name_totals(entries, "retailer") == [
        {"name": "Walmart", "amount": 9.0}, {"name": "Target", "amount": 8.0}, {"name": "Aldi", "amount": 8.0}
    ]
    assert name_totals(entries, "brand") == []


def test_history_periods_break_each_periods_spending_down_by_retailer_and_brand():
    transactions = [
        {**make_entry(5.0, datetime(2026, 9, 20)), "retailer": "Costco", "brand": "Kirkland"},     # Last period #
        {**make_entry(8.0, datetime(2026, 10, 16)), "retailer": "Walmart", "brand": "Lay's"},
        {**make_entry(3.0, datetime(2026, 10, 18)), "retailer": None, "brand": "Lay's"},
        make_entry(20.0, datetime(2026, 10, 21)),
        {**make_entry(6.0, datetime(2026, 11, 2)), "retailer": "Walmart", "brand": None},
    ]

    periods = history_periods(transactions, make_settings(start_day=15), datetime(2026, 11, 3))

    assert periods[-1]["retailers"] == [{"name": "Walmart", "amount": 14.0}]
    assert periods[-1]["brands"] == [{"name": "Lay's", "amount": 11.0}]
    assert periods[0]["retailers"] == [{"name": "Costco", "amount": 5.0}]
    assert periods[0]["brands"] == [{"name": "Kirkland", "amount": 5.0}]


def test_history_periods_break_each_periods_spending_down_by_payment_method():
    transactions = [
        {**make_entry(8.0, datetime(2026, 10, 16)), "payment_method": "Visa"},
        {**make_entry(3.0, datetime(2026, 10, 18)), "payment_method": "Cash"},
        {**make_entry(4.0, datetime(2026, 10, 19)), "payment_method": "Visa"},
        make_entry(20.0, datetime(2026, 10, 21)),     # Saved before payment methods, so it has none #
        {**make_entry(9.0, datetime(2026, 10, 22)), "payment_method": "Cash", "in_budget": False},
    ]

    period = history_periods(transactions, make_settings(start_day=15), datetime(2026, 11, 3))[-1]

    assert period["payment_methods"] == [{"name": "Visa", "amount": 12.0}, {"name": "Cash", "amount": 3.0}]


def test_history_periods_without_transactions_is_just_the_current_period():
    periods = history_periods([], make_settings(), datetime(2026, 10, 22))

    assert len(periods) == 1
    assert periods[0]["start"] == datetime(2026, 10, 1)
    assert periods[0]["weekly_max"] is None


def test_history_periods_in_weekly_mode_groups_weeks_by_month():
    transactions = [make_entry(12.0, datetime(2026, 10, 1)), make_entry(3.0, datetime(2026, 11, 1), FOOD)]
    history = [{"from": datetime(2026, 9, 7), "amount": 150.0}]

    periods = history_periods(transactions, make_settings("weekly", weekly_max_history=history), datetime(2026, 11, 20))

    assert [p["start"] for p in periods] == [datetime(2026, 9, 7), datetime(2026, 10, 5), datetime(2026, 11, 2)]
    assert [len(p["weeks"]) for p in periods] == [4, 4, 5]
    assert periods[0]["weeks"][-1]["spent"] == 12.0      # Oct 1 is in the week starting Sep 28 #
    assert periods[1]["weeks"][-1]["spent"] == 3.0       # Nov 1 is in the week starting Oct 26 #
    assert [w["status"] for w in periods[-1]["weeks"]] == ["past", "past", "current", "upcoming", "upcoming"]


## LONG WEEK MAX ##

def test_long_week_max_applies_to_monthly_modes_long_last_week():
    settings = make_settings(
        start_day=15,
        weekly_max_history=[{"from": datetime(2026, 10, 15), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2026, 10, 15), "amount": 200.0}],
    )

    period = history_periods([], settings, datetime(2026, 10, 22))[-1]

    assert [w["budget"] for w in period["weeks"]] == [150.0, 150.0, 150.0, 200.0]
    assert period["budget"] == 650.0


def test_long_week_max_skips_a_last_week_that_is_only_seven_days():
    settings = make_settings(
        weekly_max_history=[{"from": datetime(2026, 2, 1), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2026, 2, 1), "amount": 200.0}],
    )

    period = history_periods([], settings, datetime(2026, 2, 10))[-1]

    assert [w["budget"] for w in period["weeks"]] == [150.0] * 4


def test_long_week_max_is_ignored_without_a_weekly_max_or_in_weekly_mode():
    long_max = [{"from": datetime(2026, 10, 1), "amount": 200.0}]

    monthly = history_periods([], make_settings(long_week_max_history=long_max), datetime(2026, 10, 22))[-1]
    weekly = history_periods([], make_settings("weekly", weekly_max_history=[{"from": datetime(2026, 10, 5), "amount": 150.0}],
                                               long_week_max_history=long_max), datetime(2026, 10, 22))[-1]

    assert [w["budget"] for w in monthly["weeks"]] == [None] * 4
    assert [w["budget"] for w in weekly["weeks"]] == [150.0] * 4


## CARRY-OVERS ##

WEEKLY_MAX_100 = [{"from": datetime(2026, 9, 7), "amount": 100.0}]
OCT_5, OCT_12, OCT_19, OCT_26 = (datetime(2026, 10, d) for d in (5, 12, 19, 26))


def answer(start, end, carried=True, over=False, mode="weekly"):
    return {"mode": mode, "start": start, "end": end, "over": over, "carried": carried}


def weekly_weeks(transactions, carry_overs, now=datetime(2026, 10, 22), mode="weekly"):
    settings = make_settings(mode, weekly_max_history=WEEKLY_MAX_100, carry_overs=carry_overs)
    return {w["start"]: w for p in history_periods(transactions, settings, now) for w in p["weeks"]}


def test_set_carry_over_replaces_an_earlier_answer_for_the_same_mode_only():
    carry_overs = set_carry_over([], "monthly", datetime(2026, 9, 1), datetime(2026, 10, 1), False, True)
    carry_overs = set_carry_over(carry_overs, "weekly", OCT_5, OCT_12, False, False)
    carry_overs = set_carry_over(carry_overs, "weekly", OCT_5, OCT_12, True, True)

    assert carry_overs == [
        answer(datetime(2026, 9, 1), datetime(2026, 10, 1), mode="monthly"),
        answer(OCT_5, OCT_12, over=True),
    ]
    assert carry_over_choice(carry_overs, "weekly", OCT_5, OCT_12, True) is True
    assert carry_over_choice(carry_overs, "weekly", OCT_5, OCT_12, False) is None     # That answer was about overspending #
    assert carry_over_choice(carry_overs, "monthly", OCT_5, OCT_12, True) is None


def test_weekly_carry_over_adds_what_was_left_onto_the_next_week_and_chains():
    transactions = [make_entry(70.0, datetime(2026, 10, 6)), make_entry(50.0, datetime(2026, 10, 13))]

    weeks = weekly_weeks(transactions, [answer(OCT_5, OCT_12), answer(OCT_12, OCT_19)])

    assert weeks[OCT_5]["carry_over"] == {"amount": 30.0, "over": False, "carried": True, "answered": True}
    assert weeks[OCT_12]["carried_in"] == 30.0
    assert weeks[OCT_12]["left"] == 80.0
    assert weeks[OCT_19]["carried_in"] == 80.0      # 30 from the first week rides along #
    assert weeks[OCT_19]["budget"] == 180.0
    assert weeks[OCT_19]["carry_over"] is None      # Current week; it hasn't finished yet #
    assert weeks[OCT_26]["carried_in"] == 0


def test_declined_carry_over_adds_nothing_but_counts_as_answered():
    weeks = weekly_weeks([make_entry(70.0, datetime(2026, 10, 6))], [answer(OCT_5, OCT_12, carried=False)])

    assert weeks[OCT_5]["carry_over"] == {"amount": 30.0, "over": False, "carried": False, "answered": True}
    assert weeks[OCT_12]["carried_in"] == 0


def test_weekly_overspend_can_be_subtracted_from_the_next_week():
    weeks = weekly_weeks([make_entry(130.0, datetime(2026, 10, 6))], [answer(OCT_5, OCT_12, over=True)])

    assert weeks[OCT_5]["carry_over"] == {"amount": -30.0, "over": True, "carried": True, "answered": True}
    assert weeks[OCT_12]["carried_in"] == -30.0
    assert weeks[OCT_12]["budget"] == 70.0
    assert weeks[OCT_12]["left"] == 70.0


def test_a_big_overspend_can_leave_the_next_week_below_zero_and_carry_on():
    weeks = weekly_weeks([make_entry(230.0, datetime(2026, 10, 6))], [answer(OCT_5, OCT_12, over=True)])

    assert weeks[OCT_12]["budget"] == -30.0
    assert weeks[OCT_12]["carry_over"] == {"amount": -30.0, "over": True, "carried": False, "answered": False}


def test_moving_money_between_weeks_of_the_same_month_leaves_its_total_alone():
    transactions = [make_entry(130.0, datetime(2026, 10, 6)), make_entry(70.0, datetime(2026, 10, 13))]
    settings = make_settings("weekly", weekly_max_history=WEEKLY_MAX_100, carry_overs=[
        answer(OCT_5, OCT_12, over=True),       # Week 1's $30 overspend comes off week 2 #
        answer(OCT_12, OCT_19),                 # Week 2's leftover goes onto week 3 #
    ])

    october = history_periods(transactions, settings, datetime(2026, 10, 29))[-1]

    assert [w["budget"] for w in october["weeks"]] == [100.0, 70.0, 100.0, 100.0]
    assert october["budget"] == 400.0
    assert october["left"] == 200.0             # $400 given, $200 spent, however it's moved around #


@pytest.mark.parametrize("amount, over", [(60.0, False), (130.0, True)])
def test_weekly_month_total_ignores_money_from_last_months_final_week(amount, over):
    # The week of Sep 28 starts in September, so its amount moves across the month line into Oct 5's week #
    transactions = [make_entry(amount, datetime(2026, 9, 29))]
    settings = make_settings("weekly", weekly_max_history=WEEKLY_MAX_100,
                             carry_overs=[answer(datetime(2026, 9, 28), OCT_5, over=over)])

    september, october = history_periods(transactions, settings, datetime(2026, 10, 29))

    assert october["weeks"][0]["carried_in"] == 100.0 - amount
    assert october["carried_in"] == 0
    assert october["budget"] == 400.0
    assert september["budget"] == 400.0


def test_carry_over_answer_lapses_if_later_edits_flip_the_week_over_budget():
    carry_overs = [answer(OCT_5, OCT_12)]

    under = weekly_weeks([make_entry(70.0, datetime(2026, 10, 6))], carry_overs)
    over = weekly_weeks([make_entry(70.0, datetime(2026, 10, 6)), make_entry(45.0, datetime(2026, 10, 9))], carry_overs)

    assert under[OCT_12]["carried_in"] == 30.0
    assert over[OCT_5]["carry_over"] == {"amount": -15.0, "over": True, "carried": False, "answered": False}
    assert over[OCT_12]["carried_in"] == 0


def test_no_carry_over_for_weeks_before_tracking_began():
    weeks = weekly_weeks([make_entry(70.0, datetime(2026, 10, 13))], [])

    assert weeks[OCT_5]["carry_over"] is None       # Nothing was logged until the week after #
    assert weeks[OCT_12]["carry_over"] == {"amount": 30.0, "over": False, "carried": False, "answered": False}


def test_monthly_carry_over_is_split_evenly_over_next_months_weeks():
    settings = make_settings(
        weekly_max_history=[{"from": datetime(2026, 9, 1), "amount": 100.0}],
        carry_overs=[answer(datetime(2026, 9, 1), datetime(2026, 10, 1), mode="monthly")],
    )

    september, october = history_periods([make_entry(300.0, datetime(2026, 9, 3))], settings, datetime(2026, 10, 22))

    assert september["carry_over"] == {"amount": 100.0, "over": False, "carried": True, "answered": True}
    assert all(w["carry_over"] is None for w in september["weeks"])     # Monthly mode carries whole months #
    assert [w["carried_in"] for w in october["weeks"]] == [25.0] * 4
    assert october["carried_in"] == 100.0
    assert october["budget"] == 500.0
    assert october["carry_over"] is None


def test_monthly_overspend_is_subtracted_evenly_from_next_months_weeks():
    settings = make_settings(
        weekly_max_history=[{"from": datetime(2026, 9, 1), "amount": 100.0}],
        carry_overs=[answer(datetime(2026, 9, 1), datetime(2026, 10, 1), over=True, mode="monthly")],
    )

    september, october = history_periods([make_entry(500.0, datetime(2026, 9, 3))], settings, datetime(2026, 10, 22))

    assert september["carry_over"]["amount"] == -100.0
    assert [w["carried_in"] for w in october["weeks"]] == [-25.0] * 4
    assert october["budget"] == 300.0


def test_each_mode_keeps_its_own_carry_overs():
    transactions = [make_entry(70.0, datetime(2026, 9, 8)), make_entry(60.0, datetime(2026, 10, 6))]
    weekly_answer = answer(OCT_5, OCT_12)
    september = (datetime(2026, 9, 1), datetime(2026, 10, 1))

    weekly = weekly_weeks(transactions, [weekly_answer])
    monthly = weekly_weeks(transactions, [weekly_answer], mode="monthly")
    back_to_weekly = weekly_weeks(transactions, [weekly_answer, answer(*september, mode="monthly")])

    assert weekly[OCT_12]["carried_in"] == 40.0
    assert all(w["carried_in"] == 0 for w in monthly.values())             # Switching resets... #
    assert back_to_weekly[OCT_12]["carried_in"] == 40.0                     # ...until switching back #
    assert weekly_weeks(transactions, [answer(OCT_5, OCT_12, mode="monthly")])[OCT_12]["carried_in"] == 0


def test_pending_carry_over_is_last_week_until_answered():
    settings = make_settings("weekly", weekly_max_history=WEEKLY_MAX_100)
    transactions = [make_entry(60.0, datetime(2026, 10, 13))]

    last, current = pending_carry_over(history_periods(transactions, settings, datetime(2026, 10, 22)), settings["mode"])
    assert (last["start"], last["carry_over"]["amount"]) == (OCT_12, 40.0)
    assert current["start"] == OCT_19

    settings["carry_overs"] = [answer(OCT_12, OCT_19, carried=False)]
    assert pending_carry_over(history_periods(transactions, settings, datetime(2026, 10, 22)), settings["mode"]) is None


def test_pending_carry_over_offers_to_subtract_an_overspend():
    settings = make_settings("weekly", weekly_max_history=WEEKLY_MAX_100)

    last, current = pending_carry_over(history_periods([make_entry(160.0, datetime(2026, 10, 13))], settings, datetime(2026, 10, 22)), settings["mode"])

    assert last["carry_over"] == {"amount": -60.0, "over": True, "carried": False, "answered": False}


def test_pending_carry_over_skips_weeks_on_budget_or_without_a_max():
    on_budget = [make_entry(100.0, datetime(2026, 10, 13))]
    under = [make_entry(60.0, datetime(2026, 10, 13))]

    assert pending_carry_over(history_periods(on_budget, make_settings("weekly", weekly_max_history=WEEKLY_MAX_100), datetime(2026, 10, 22)), "weekly") is None
    assert pending_carry_over(history_periods(under, make_settings("weekly"), datetime(2026, 10, 22)), "weekly") is None


def test_pending_carry_over_in_monthly_mode_is_last_month():
    settings = make_settings(weekly_max_history=[{"from": datetime(2026, 9, 1), "amount": 100.0}])

    last, current = pending_carry_over(history_periods([make_entry(300.0, datetime(2026, 9, 3))], settings, datetime(2026, 10, 22)), settings["mode"])

    assert (last["start"], last["carry_over"]["amount"]) == (datetime(2026, 9, 1), 100.0)
    assert len(current["weeks"]) == 4


def test_week_summary_includes_carried_in_budget():
    settings = make_settings("weekly", weekly_max_history=WEEKLY_MAX_100, carry_overs=[answer(OCT_12, OCT_19)])

    week = week_summary(history_periods([make_entry(60.0, datetime(2026, 10, 13))], settings, datetime(2026, 10, 22)), OCT_19)

    assert week["carried_in"] == 40.0
    assert week["left"] == 140.0
    january = datetime(2026, 1, 5)
    assert week_summary(history_periods([], settings, datetime(2026, 10, 22), since=january), january)["start"] == datetime(2026, 1, 5)


## FORMATTING ##

@pytest.mark.parametrize("start, end, with_year, expected", [
    (datetime(2026, 10, 15), datetime(2026, 10, 22), False, "Oct 15 – 21"),
    (datetime(2026, 10, 29), datetime(2026, 11, 5), False, "Oct 29 – Nov 4"),
    (datetime(2026, 10, 15), datetime(2026, 11, 15), True, "Oct 15 – Nov 14, 2026"),
    (datetime(2026, 10, 1), datetime(2026, 11, 1), True, "Oct 1 – 31, 2026"),
    (datetime(2026, 12, 15), datetime(2027, 1, 15), True, "Dec 15, 2026 – Jan 14, 2027"),
    (datetime(2026, 12, 29), datetime(2027, 1, 5), False, "Dec 29 – Jan 4"),
])
def test_format_range(start, end, with_year, expected):
    assert format_range(start, end, with_year) == expected


def test_format_money_puts_the_minus_before_the_dollar_sign():
    assert format_money(12.5) == "$12.50"
    assert format_money(-30) == "-$30.00"


def test_format_period_names_weekly_periods_by_month():
    assert format_period(datetime(2026, 10, 5), datetime(2026, 11, 2), "weekly", with_year=True) == "October 2026"
    assert format_period(datetime(2026, 10, 5), datetime(2026, 11, 2), "weekly") == "October"
    assert format_period(datetime(2026, 10, 15), datetime(2026, 11, 15), "monthly", with_year=True) == "Oct 15 – Nov 14, 2026"



## LEFT OUT OF THE BUDGET ##

def test_history_periods_leave_transactions_not_in_the_budget_out_of_totals_and_graphs():
    transactions = [
        {**make_entry(8.0, datetime(2026, 10, 16), FOOD), "retailer": "Walmart", "brand": "Lay's"},
        {**make_entry(900.0, datetime(2026, 10, 16), GAS), "retailer": "Costco", "brand": "Kirkland", "in_budget": False},
    ]

    period = history_periods(transactions, make_settings(start_day=15), datetime(2026, 11, 3))[-1]

    assert period["spent"] == 8.0
    assert [c["name"] for c in period["categories"]] == ["Food"]
    assert period["retailers"] == [{"name": "Walmart", "amount": 8.0}]
    assert period["brands"] == [{"name": "Lay's", "amount": 8.0}]


def test_transactions_not_in_the_budget_dont_change_what_carries_over():
    transactions = [make_entry(70.0, datetime(2026, 10, 6)), {**make_entry(400.0, datetime(2026, 10, 7)), "in_budget": False}]

    weeks = weekly_weeks(transactions, [answer(OCT_5, OCT_12)])

    assert weeks[OCT_5]["carry_over"]["amount"] == 30.0
    assert weeks[OCT_12]["carried_in"] == 30.0


## MONTHLY MAX (MONTHLY MODE'S OTHER CHOICE) ##

def monthly_max_settings(amount=400.0, **kwargs):
    return {
        **make_settings(weekly_max_history=[{"from": datetime(2020, 1, 1), "amount": 100.0}], **kwargs),
        "max_per": "month",
        "monthly_max_history": [{"from": datetime(2020, 1, 1), "amount": amount}] if amount is not None else [],
    }


def test_monthly_max_is_the_months_budget_in_place_of_the_weekly_maxes():
    transactions = [make_entry(150.0, datetime(2026, 10, 3)), make_entry(50.0, datetime(2026, 10, 9))]

    period = history_periods(transactions, monthly_max_settings(), datetime(2026, 10, 10))[-1]

    assert period["max_per"] == "month"
    assert (period["monthly_max"], period["weekly_max"]) == (400.0, None)
    assert (period["budget"], period["spent"], period["left"]) == (400.0, 200.0, 200.0)


def test_with_a_monthly_max_each_weeks_left_is_whats_left_of_the_month():
    transactions = [make_entry(150.0, datetime(2026, 10, 3)), make_entry(50.0, datetime(2026, 10, 9))]

    weeks = history_periods(transactions, monthly_max_settings(), datetime(2026, 10, 10))[-1]["weeks"]

    assert [week["budget"] for week in weeks] == [400.0, 250.0, 200.0, 200.0]
    assert [week["left"] for week in weeks] == [250.0, 200.0, 200.0, 200.0]
    assert all(week["month_budget"] == 400.0 and week["carried_in"] == 0 for week in weeks)


def test_with_a_monthly_max_an_overspent_week_leaves_the_rest_of_the_month_over():
    transactions = [make_entry(450.0, datetime(2026, 10, 3))]

    weeks = history_periods(transactions, monthly_max_settings(), datetime(2026, 10, 10))[-1]["weeks"]

    assert [week["left"] for week in weeks] == [-50.0, -50.0, -50.0, -50.0]


def test_without_a_monthly_max_set_nothing_is_left_or_over():
    period = history_periods([make_entry(5.0, datetime(2026, 10, 3))], monthly_max_settings(None), datetime(2026, 10, 10))[-1]

    assert (period["budget"], period["left"]) == (None, None)
    assert all(week["left"] is None and week["month_budget"] is None for week in period["weeks"])


def test_last_months_leftover_is_added_to_the_whole_month_with_a_monthly_max():
    settings = {
        **monthly_max_settings(),
        "carry_overs": [{"mode": "monthly", "start": datetime(2026, 9, 1), "end": datetime(2026, 10, 1), "over": False, "carried": True}],
    }
    transactions = [make_entry(300.0, datetime(2026, 9, 3)), make_entry(10.0, datetime(2026, 10, 3))]

    period = history_periods(transactions, settings, datetime(2026, 10, 10))[-1]

    assert (period["carried_in"], period["budget"], period["left"]) == (100.0, 500.0, 490.0)
    assert period["weeks"][0]["budget"] == 500.0


def test_a_month_ending_under_its_monthly_max_offers_to_carry_over():
    transactions = [make_entry(300.0, datetime(2026, 9, 3))]

    pending = pending_carry_over(history_periods(transactions, monthly_max_settings(), datetime(2026, 10, 2)), "monthly")

    assert pending is not None
    assert pending[0]["carry_over"]["amount"] == 100.0


def test_weekly_mode_ignores_a_monthly_max():
    settings = {**monthly_max_settings(), "mode": "weekly"}

    period = history_periods([], settings, datetime(2026, 10, 10))[-1]

    assert period["max_per"] == "week"
    assert period["monthly_max"] is None
    assert all(week["weekly_max"] == 100.0 for week in period["weeks"])


def test_every_week_of_a_monthly_mode_period_carries_the_months_left():
    settings = make_settings(weekly_max_history=[{"from": datetime(2020, 1, 1), "amount": 50.0}])
    transactions = [make_entry(230.0, datetime(2026, 10, 3))]

    period = history_periods(transactions, settings, datetime(2026, 10, 10))[-1]

    assert period["left"] == -30.0
    assert [week["month_left"] for week in period["weeks"]] == [-30.0] * 4
    assert period["weeks"][0]["left"] == -180.0     # The week's own is still there #


def test_weekly_mode_weeks_have_no_months_left():
    settings = make_settings(mode="weekly", weekly_max_history=[{"from": datetime(2020, 1, 1), "amount": 50.0}])

    period = history_periods([], settings, datetime(2026, 10, 10))[-1]

    assert all("month_left" not in week for week in period["weeks"])


## ADDING UP TO THE CENT ##

@pytest.mark.parametrize("max_per", ["week", "month"])
def test_spending_exactly_the_max_is_not_over_it(max_per):
    # 0.1 + 0.2 is a tiny bit more than 0.3 #
    from core.storage import decode_budget_settings
    changes = [{"from": "2026-10-01", "amount": 0.3}]
    settings = decode_budget_settings({"max_per": max_per, "weekly_max_history": changes, "monthly_max_history": changes})
    entries = [make_entry(0.1, datetime(2026, 10, 1)), make_entry(0.2, datetime(2026, 10, 2))]

    period = history_periods(entries, settings, datetime(2026, 10, 3))[-1]

    assert period["weeks"][0]["spent"] == 0.3
    assert str(period["weeks"][0]["left"]) == "0.0"     # Not "-0.0", which would read "$-0.00" #


def test_a_category_refunded_in_full_has_nothing_left_in_it():
    entries = [make_entry(amount, datetime(2026, 10, 1), FOOD) for amount in (0.1, 0.2, -0.3)]

    assert category_totals(entries)[0]["amount"] == 0


def test_format_money_never_shows_a_minus_on_nothing():
    assert format_money(-0.001) == "$0.00"


@pytest.mark.parametrize("mode", ["monthly", "weekly"])
def test_history_counts_each_transaction_once_whatever_order_they_were_saved_in(mode):
    moments = [datetime(2026, 10, 5), datetime(2026, 8, 31, 23, 59), datetime(2026, 9, 1), datetime(2026, 10, 4, 23, 59), datetime(2026, 9, 7)]
    entries = [make_entry(2.0 ** i, moment) for i, moment in enumerate(moments)]

    periods = history_periods(entries, make_settings(mode), datetime(2026, 10, 22))

    for period in periods:
        inside = [entry["amount"] for entry in entries if period["start"] <= entry["timestamp"] < period["end"]]
        assert period["spent"] == sum(inside) == sum(category["amount"] for category in period["categories"])
    assert sum(period["spent"] for period in periods) == 31
