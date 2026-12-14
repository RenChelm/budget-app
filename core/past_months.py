from core.budget_periods import to_cents

## HOW THE PAST MONTHS WENT (SPENDING HISTORY'S PAST MONTHS SECTION; NO KIVY) ##
# Each of History's month pages shows the (up to) PAST_MONTHS months before it: what they averaged, whether spending #
# was going up or down across them, and the category with the most spent. Predicted Spending works from the same #
# months (see predictions.py). Months are budget periods (weekly mode's months of weeks), and transactions left out #
# of the budget don't count, as everywhere else #

PAST_MONTHS = 6
STEADY_SHARE = 0.05         # A trend within 5% either way is steady #

def trend(amounts):
    # How much more (positive) or less (negative) the recent half spent than the earlier half, as a share; None with #
    # fewer than two months, or nothing spent in the earlier half to compare with #
    if len(amounts) < 2:
        return None
    half = len(amounts) // 2
    earlier = sum(amounts[:half]) / half
    recent = sum(amounts[-half:]) / half
    if earlier <= 0:
        return None
    return (recent - earlier) / earlier

def top_category(periods):
    # The category with the most spent across `periods`, and how much that is a month on average; None if nothing was #
    totals = {}
    for period in periods:
        for total in period["categories"]:
            name = total["name"]
            if name not in totals:
                totals[name] = {"name": name, "color": total["color"], "amount": 0}
            totals[name]["amount"] += total["amount"]
    if not totals:
        return None
    best = max(totals.values(), key=lambda total: total["amount"])
    if best["amount"] <= 0:
        return None
    return {**best, "per_month": to_cents(best["amount"] / len(periods))}

def past_months(periods, index):
    # The months before `periods[index]` that count (up to PAST_MONTHS), oldest first #
    return periods[max(index - PAST_MONTHS, 0):index]

def past_stats(periods):
    # How the given months went, oldest first; None when there are none #
    if not periods:
        return None
    amounts = [period["spent"] for period in periods]
    return {
        "months": len(periods),
        "average": to_cents(sum(amounts) / len(amounts)),
        "trend": trend(amounts),
        "top_category": top_category(periods),
    }

## WORDING ##

def trend_text(share):
    if share is None:
        return "Not enough months yet"
    if abs(share) < STEADY_SHARE:
        return "Steady"
    return f"{'Up' if share > 0 else 'Down'} {round(abs(share) * 100)}%"

def months_text(months):
    return f"{months} month{'' if months == 1 else 's'}"
