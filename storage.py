import json
import os
from datetime import datetime

from budgets import DEFAULT_BUDGET_NAME, budget_of, for_budget, replace_settings, settings_for

## READING AND WRITING THE APP'S JSON FILES ##
# The only place files are read or written; everything else works on plain lists and dicts #

# Calendar months with no weekly max until the user sets one #
# Weekly mode instead keeps every week 7 days, starting on `start_weekday` (0 = Monday) #
# `carry_overs` records each answer to moving a week's/period's leftover or overspend onto the next one #
# Monthly mode can instead have one max for the whole month (`max_per` "month", from `monthly_max_history`) #
DEFAULT_BUDGET_SETTINGS = {
    "mode": "monthly",
    "start_day": 1,
    "start_weekday": 0,
    "max_per": "week",
    "weekly_max_history": [],
    "long_week_max_history": [],
    "monthly_max_history": [],
    "carry_overs": []
}

def read_json(path):
    # The file's contents, or None when it's missing, empty or not valid JSON #
    try:
        with open(path, "r") as f:
            content = f.read().strip()
        return json.loads(content) if content else None
    except (FileNotFoundError, json.JSONDecodeError):
        return None

def write_json(path, data):
    # Dates are written as text ("2026-08-30 18:45:00"), which the decoders below turn back into dates #
    with open(path, "w") as f:
        json.dump(data, f, default=str)

## DECODING (A FILE'S PLAIN JSON INTO WHAT THE APP WORKS WITH; NONE MEANS NOTHING WAS SAVED) ##

def _with_dates(record, keys):
    # A copy with any of `keys` that were saved as text turned back into dates #
    return {**record, **{key: datetime.fromisoformat(record[key]) for key in keys if isinstance(record.get(key), str)}}

def decode_transactions(raw):
    return [_with_dates(entry, ("timestamp",)) for entry in raw or []]

def decode_names(raw):
    # Retailer and brand lists used to be plain names, which load as names with no color #
    return [entry if isinstance(entry, dict) else {"name": entry, "color": None} for entry in raw or []]

def decode_budget_settings(raw):
    # Anything missing from the file keeps its default #
    settings = {**DEFAULT_BUDGET_SETTINGS, **(raw or {})}
    return {
        **settings,
        "weekly_max_history": [_with_dates(change, ("from",)) for change in settings["weekly_max_history"]],
        "long_week_max_history": [_with_dates(change, ("from",)) for change in settings["long_week_max_history"]],
        "monthly_max_history": [_with_dates(change, ("from",)) for change in settings["monthly_max_history"]],
        "carry_overs": [_with_dates(choice, ("start", "end")) for choice in settings["carry_overs"]]
    }

def decode_budgets(raw):
    # budget.json holds {"budgets": [{"name", "settings"}, ...], "current": name, "needs_name": bool} #
    # Before there could be more than one budget it held just the one budget's settings; that budget is kept #
    # under the default name, with `needs_name` set so the app asks the user to name it the next time it opens #
    if isinstance(raw, dict) and raw.get("budgets"):
        budgets = [
            {"name": budget["name"], "color": budget.get("color"), "settings": decode_budget_settings(budget.get("settings"))}
            for budget in raw["budgets"]
        ]
        names = [budget["name"] for budget in budgets]
        current = raw.get("current") if raw.get("current") in names else names[0]
        return {
            "budgets": budgets,
            "current": current,
            "needs_name": bool(raw.get("needs_name", False)),
            "show_all": bool(raw.get("show_all", False))
        }

    old_settings = isinstance(raw, dict) and "budgets" not in raw
    return {
        "budgets": [{"name": DEFAULT_BUDGET_NAME, "color": None, "settings": decode_budget_settings(raw if old_settings else None)}],
        "current": DEFAULT_BUDGET_NAME,
        "needs_name": old_settings,
        "show_all": False
    }

# All Budgets (every budget's transactions together) has no budget of its own: it's laid out in calendar #
# months with no max, so it shows what was spent without anything left or over #
ALL_BUDGETS_SETTINGS = decode_budget_settings(None)

## THE APP'S SAVED DATA ##
# Popups work out a new list with pure functions, then hand it to one of these to keep and save #
# Nothing is changed in place, so anything still holding the old list (like a cached History page) sees it as it was #

class SavedData:
    def load_saved_data(self, data_dir, name_kinds):
        self.transactions_file = os.path.join(data_dir, "transactions.json")
        self.categories_file = os.path.join(data_dir, "categories.json")
        self.budget_file = os.path.join(data_dir, "budget.json")
        self.colors_file = os.path.join(data_dir, "colors.json")

        # Retailers, brands and payment methods the user has added for the Advanced section (retailers.json, brands.json, payment_methods.json) #
        self.names_files = {kind: os.path.join(data_dir, f"{kind}s.json") for kind in name_kinds}

        self.saved_amounts = decode_transactions(read_json(self.transactions_file))
        self.saved_categories = read_json(self.categories_file) or []
        self.saved_colors = read_json(self.colors_file) or []     # Picked from the color wheel, newest first #
        self.saved_names = {kind: decode_names(read_json(path)) for kind, path in self.names_files.items()}

        # Every budget, the one being shown (its settings are `budget_settings`), and whether to ask for its name #
        budgets = decode_budgets(read_json(self.budget_file))
        self.budgets = budgets["budgets"]
        self.current_budget = budgets["current"]
        self.budget_needs_name = budgets["needs_name"]
        self.showing_all = budgets["show_all"]      # All Budgets instead of the current budget #
        self.budget_settings = settings_for(self.budgets, self.current_budget)

    def save_transactions(self, transactions):
        self.saved_amounts = transactions
        write_json(self.transactions_file, transactions)

    def save_categories(self, categories):
        self.saved_categories = categories
        write_json(self.categories_file, categories)

    def save_colors(self, colors):
        self.saved_colors = colors
        write_json(self.colors_file, colors)

    def save_names(self, kind, entries):
        self.saved_names = {**self.saved_names, kind: entries}
        write_json(self.names_files[kind], entries)

    @property
    def budget_settings(self):
        # The settings the main page and History are laid out by: the budget being shown's, or All Budgets' #
        if getattr(self, "showing_all", False):
            return ALL_BUDGETS_SETTINGS
        return self._budget_settings

    @budget_settings.setter
    def budget_settings(self, settings):
        self._budget_settings = settings

    def save_show_all(self, showing_all):
        # Kept between visits, so the app opens on All Budgets if that's where it was left #
        self.showing_all = showing_all
        self._write_budgets()

    def save_budget_settings(self, settings):
        # The settings of the budget being shown #
        self.budget_settings = settings
        self.budgets = replace_settings(self.budgets, self.current_budget, settings)
        self._write_budgets()

    def save_budgets(self, budgets, current, needs_name=None):
        # A new list of budgets and the one to show; `needs_name` is left as it was unless given #
        self.budgets = budgets
        self.current_budget = current
        if needs_name is not None:
            self.budget_needs_name = needs_name
        self.budget_settings = settings_for(budgets, current)
        self._write_budgets()

    def _write_budgets(self):
        write_json(self.budget_file, {
            "budgets": self.budgets,
            "current": self.current_budget,
            "needs_name": self.budget_needs_name,
            "show_all": getattr(self, "showing_all", False)
        })

    ## THE BUDGET BEING SHOWN'S TRANSACTIONS ##

    @property
    def default_budget(self):
        # Older transactions without a budget belong to the first one #
        return self.budgets[0]["name"]

    # All Budgets shows every one, including those of budgets that were removed #

    def in_current_budget(self, entry):
        return getattr(self, "showing_all", False) or budget_of(entry, self.default_budget) == self.current_budget

    def budget_transactions(self):
        if getattr(self, "showing_all", False):
            return self.saved_amounts
        return for_budget(self.saved_amounts, self.current_budget, self.default_budget)
