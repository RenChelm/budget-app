## BUDGET LISTS (EACH CHANGE RETURNS A NEW LIST AND LEAVES THE OLD ONE AS IT WAS) ##
# A budget is {"name": ..., "color": [r, g, b, a] or None, "settings": {...}}, with the settings budget_periods.py works #
# from (mode, weekly max, carry-overs...); like a retailer or brand, picking a color is optional #
# Names are unique ignoring case; a transaction stores the name of the budget it belongs to in its "budget" field #
# Transactions saved before there could be more than one budget have no "budget" field and belong to the first budget #

DEFAULT_BUDGET_NAME = "Budget"

def budget_names(budgets):
    return [budget["name"] for budget in budgets]

def find_budget(budgets, name):
    # The budget called `name` ignoring case, or None #
    key = name.casefold()
    return next((budget for budget in budgets if budget["name"].casefold() == key), None)

def name_problem(budgets, name, old=None):
    # Why `name` can't be used (for a new budget, or renaming `old`), or None if it can #
    if not name:
        return "Please enter a budget name."
    existing = find_budget(budgets, name)
    if existing is not None and existing["name"] != old:
        return f"There's already a\nbudget named {existing['name']}."
    return None

def add_budget(budgets, name, settings, color=None):
    return budgets + [{"name": name, "color": color, "settings": settings}]

def edit_budget(budgets, old, new, color):
    # Renames and recolors `old`; returns the new list and the name to use #
    # Renaming onto another budget's name merges the two like the other lists do: that budget stays (with its #
    # settings) and takes the color just picked, and `old` is removed (its transactions are moved over separately) #
    existing = find_budget(budgets, new)
    if existing is not None and existing["name"] != old:
        merged = [budget for budget in budgets if budget["name"] != old]
        return [{**budget, "color": color} if budget is existing else budget for budget in merged], existing["name"]
    return [{**budget, "name": new, "color": color} if budget["name"] == old else budget for budget in budgets], new

def delete_budget(budgets, name):
    return [budget for budget in budgets if budget["name"] != name]

def as_entries(budgets):
    # The budgets as {"name", "color"} entries, for the list shared with retailers, brands and payment methods #
    return [{"name": budget["name"], "color": budget.get("color")} for budget in budgets]

def rename_budget(budgets, old, new):
    # Keeps its place in the list, so the first budget stays first #
    return [{**budget, "name": new} if budget["name"] == old else budget for budget in budgets]

def replace_settings(budgets, name, settings):
    return [{**budget, "settings": settings} if budget["name"] == name else budget for budget in budgets]

def settings_for(budgets, name):
    return next(budget["settings"] for budget in budgets if budget["name"] == name)

## WHICH BUDGET A TRANSACTION BELONGS TO ##

def budget_of(entry, default):
    # `default` is the first budget's name, which older transactions without a budget belong to #
    return entry.get("budget") or default

def for_budget(transactions, name, default):
    return [entry for entry in transactions if budget_of(entry, default) == name]

def with_budgets_filled_in(transactions, default):
    # Older transactions given the first budget's name, before a change that could make another budget first #
    # (removing or merging away the first one), so they stay with the budget they belonged to #
    if all(entry.get("budget") for entry in transactions):
        return transactions
    return [entry if entry.get("budget") else {**entry, "budget": default} for entry in transactions]
