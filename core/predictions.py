from datetime import datetime

from core.budget_periods import history_periods, to_cents
from core.budgets import for_budget, settings_for
from core.past_months import PAST_MONTHS

## PREDICTED SPENDING (THE PREDICTED SPENDING SCREEN; NO KIVY) ##
# Worked out from each budget's past months (its budget periods; weekly mode's months of weeks), up to the last #
# PAST_MONTHS that have finished, the same ones Spending History's past months section shows (see past_months.py). #
# Transactions left out of the budget don't count, as everywhere else #
# - This month: what's been spent so far, plus the past months' usual spending per day over the days left. With no #
#   finished months yet, this month's own pace stands in for it #
# - Next month: the past months' average, the most recent counting most #

def _midnight(moment):
    return datetime(moment.year, moment.month, moment.day)

def weighted_average(amounts):
    # Oldest first; the most recent counts n times as much as the oldest #
    weights = range(1, len(amounts) + 1)
    return sum(weight * amount for weight, amount in zip(weights, amounts)) / sum(weights)

def predict(transactions, settings, now):
    # One budget's predictions from its own `transactions` and `settings` #
    periods = history_periods(transactions, settings, now)
    current = periods[-1]
    past = [period for period in periods if period["status"] == "past"][-PAST_MONTHS:]
    amounts = [period["spent"] for period in past]

    today = _midnight(now)
    days_total = (current["end"] - current["start"]).days
    days_left = (current["end"] - today).days
    days_gone = days_total - days_left + 1          # Today counts as gone: it's spent in #

    if past:
        days_in_past = sum((period["end"] - period["start"]).days for period in past)
        per_day = sum(amounts) / days_in_past
        based_on = len(past)
    else:
        per_day = current["spent"] / days_gone if current["spent"] > 0 else 0
        based_on = 0
    # The time left in the month, in days (the rest of today counts as part of one) #
    time_left = max((current["end"] - now).total_seconds() / 86400, 0)
    projected = to_cents(current["spent"] + per_day * time_left)

    budget = current["budget"]
    return {
        "start": current["start"],
        "end": current["end"],
        "spent": current["spent"],
        "days_left": days_left,
        "based_on": based_on,                       # How many finished months it's from (0: this month only) #
        "projected": projected,
        "budget": budget,
        "projected_left": to_cents(budget - projected) if budget is not None else None,
        "next_month": to_cents(weighted_average(amounts)) if amounts else None,
        "has_data": bool(past) or current["spent"] != 0,
    }

def predict_budgets(budgets, transactions, default, now):
    # [(budget, its predictions)] for every budget, A-Z like the budget menu #
    # `default` is the first budget's name, which older transactions without a budget belong to #
    return [
        (budget, predict(for_budget(transactions, budget["name"], default), settings_for(budgets, budget["name"]), now))
        for budget in sorted(budgets, key=lambda budget: budget["name"].casefold())
    ]

## WORDING ##

def based_on_text(months):
    if months == 0:
        return "From this month's spending so far"
    return f"From the last {months} month{'' if months == 1 else 's'}"
