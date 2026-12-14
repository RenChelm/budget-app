from datetime import timedelta

from core.budget_periods import format_money, period_bounds, period_weeks, to_cents
from core.transactions import in_budget

## SEARCHING TRANSACTIONS (THE SEARCH SCREEN; NO KIVY) ##
# A search looks through a transaction's amount, date and time, category, note, retailer/platform, brand/creator and #
# payment method (never its budget), or just one of them. Every word typed has to be found somewhere in what's #
# searched, ignoring case, so "coffee debit" finds coffee paid for by debit card #

FIELDS = {                          # What can be searched, as the Search In menu words it, Everything first #
    "all": "Everything",
    "amount": "Amount",
    "date": "Date & Time",
    "category": "Category",
    "note": "Note",
    "retailer": "Retailer/Platform",
    "brand": "Brand/Creator",
    "payment_method": "Payment Method",
}

SCOPES = {"all": "All Time", "month": "Month", "week": "Week"}

NOT_IN_BUDGET = "Not in budget"     # Found by Everything, as the row says it #

def _date_texts(moment):
    # The ways a date or time might be typed: "Monday", "December 8, 2026", "Dec 8", "Dec 08", "12/8/2026", #
    # "12/08/2026", "2026-12-08", "5:30 PM" and "05:30 PM" #
    hour = moment.hour % 12 or 12
    return [
        f"{moment:%A}",
        f"{moment:%B} {moment.day}, {moment.year}",
        f"{moment:%b} {moment.day}",
        f"{moment:%b %d}",
        f"{moment.month}/{moment.day}/{moment.year}",
        f"{moment:%m/%d/%Y}",
        f"{moment:%Y-%m-%d}",
        f"{hour}:{moment:%M} {moment:%p}",
        f"{moment:%I:%M %p}",
    ]

def field_texts(entry, field):
    # The text one field of a transaction is searched by #
    if field == "amount":
        amount = to_cents(entry["amount"])
        return [format_money(amount), f"{amount:.2f}"]      # "$12.50" and "12.50" ("-$5.00" and "-5.00" for refunds) #
    if field == "date":
        return _date_texts(entry["timestamp"])
    if field == "category":
        category = entry.get("category")
        return [category["name"] if category else "Uncategorized"]
    return [entry.get(field) or ""]

def searched_text(entry, field="all"):
    # Everything the search looks through for `field`, in lower case, one piece to a line #
    fields = [key for key in FIELDS if key != "all"] if field == "all" else [field]
    texts = [text for key in fields for text in field_texts(entry, key)]
    if field == "all" and not in_budget(entry):
        texts.append(NOT_IN_BUDGET)
    return "\n".join(texts).lower()

def matches(entry, query, field="all"):
    # True when every word of `query` is in the transaction's `field`; a blank query matches nothing #
    words = query.lower().split()
    if not words:
        return False
    text = searched_text(entry, field)
    return all(word in text for word in words)

def search_transactions(transactions, query, field="all", bounds=None, keep=None, sort_by="date", descending=True):
    # The (index, transaction) pairs that match, sorted like the week lists (see sorted_transactions) #
    # `bounds`, if given, is the (start, end) to search within; `keep`, if given, picks which transactions to search #
    # (the budget being shown's). The index is the transaction's place in the full list, for opening it to edit #
    def key(pair):
        entry = pair[1]
        return (entry["amount"], entry["timestamp"]) if sort_by == "amount" else entry["timestamp"]

    found = (
        (i, entry) for i, entry in enumerate(transactions)
        if (bounds is None or bounds[0] <= entry["timestamp"] < bounds[1])
        and (keep is None or keep(entry))
        and matches(entry, query, field)
    )
    return sorted(found, key=key, reverse=descending)

def total_spent(pairs):
    # What the found transactions add up to, leaving out those that aren't in the budget #
    return to_cents(sum(entry["amount"] for _, entry in pairs if in_budget(entry)))

def results_text(pairs):
    # "3 transactions · $42.10 spent" #
    count = len(pairs)
    return f"{count} transaction{'' if count == 1 else 's'} · {format_money(total_spent(pairs))} spent"

## THE MONTH OR WEEK BEING SEARCHED ##
# Months are the budget's own periods (All Budgets' are set in Settings; weekly mode's are months of weeks), and weeks #
# are the weeks the main page shows #

def scope_bounds(scope, moment, settings):
    # The (start, end) of the month or week holding `moment`; None for All Time #
    if scope == "all":
        return None
    start, end = period_bounds(moment, settings)
    if scope == "month":
        return start, end
    return next(week for week in period_weeks(start, end) if week[0] <= moment < week[1])

def step_scope(scope, bounds, settings, step):
    # The month or week before (`step` -1) or after (`step` 1) `bounds` #
    moment = bounds[0] - timedelta(microseconds=1) if step < 0 else bounds[1]
    return scope_bounds(scope, moment, settings)
