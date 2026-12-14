import json
import math
import os
import shutil
from datetime import datetime

from core.budget_periods import history_periods, period_bounds, with_period_changes
from core.budgets import DEFAULT_BUDGET_NAME, budget_of, for_budget, replace_settings, settings_for
from core.statement_import import hash_readable_keys

## READING AND WRITING THE APP'S JSON FILES ##
# The only place they're read or written; everything else works on plain lists and dicts #

# Calendar months with no weekly max until the user sets one #
# Weekly mode instead keeps every week 7 days, starting on `start_weekday` (0 = Monday) #
# `carry_overs` records each answer to moving a week's/period's leftover or overspend onto the next one #
# Monthly mode can instead have one max for the whole month (`max_per` "month", from `monthly_max_history`) #
# Monthly mode can also start on `start_weekday` (`start_on` "weekday"), making every month 4 weeks counted from #
# `four_week_start` (see budget_periods.py) #
DEFAULT_BUDGET_SETTINGS = {
    "mode": "monthly",
    "start_day": 1,
    "start_weekday": 0,
    "start_on": "day",
    "four_week_start": None,
    "max_per": "week",
    "weekly_max_history": [],
    "long_week_max_history": [],
    "monthly_max_history": [],
    "carry_overs": []
}

def _backup_path(path):
    # The first free name beside the file, so an earlier backup is never written over #
    number = 1
    while os.path.exists(f"{path}.{number}.bak"):
        number += 1
    return f"{path}.{number}.bak"

def read_json(path):
    # The file's contents, or None when it's missing, empty or not valid JSON #
    # One that isn't valid is renamed to a .bak, so the next save doesn't write over what's left of it #
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read().strip()
        return json.loads(content) if content else None
    except FileNotFoundError:
        return None
    except ValueError:      # Broken JSON or text #
        os.replace(path, _backup_path(path))
        return None

def write_json(path, data):
    # Dates are written as text ("2026-08-30 18:45:00"), which the decoders below turn back into dates #
    # Written to a file beside it that then takes its place, so closing the app partway never leaves half a file #
    text = json.dumps(data, default=str)
    unfinished = f"{path}.tmp"
    with open(unfinished, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(unfinished, path)

## DECODING (A FILE'S PLAIN JSON INTO WHAT THE APP WORKS WITH; NONE MEANS NOTHING WAS SAVED) ##
# Anything that can't be used is left out (or put back to its default) instead of crashing the app, and added to #
# `damaged`, so the caller knows to keep a copy of the file #

def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)

def _is_color(value):
    return isinstance(value, (list, tuple)) and len(value) in (3, 4) and all(_is_number(part) for part in value)

def _is_category(value):
    return isinstance(value, dict) and isinstance(value.get("name"), str) and _is_color(value.get("color"))

def _decode_each(raw, decode, damaged):
    # Every record of a list that `decode` can read; it raises an error for one it can't #
    if raw is None:
        return []
    if not isinstance(raw, list):
        damaged.append(raw)
        return []
    decoded = []
    for record in raw:
        try:
            decoded.append(decode(record))
        except (KeyError, TypeError, ValueError):
            damaged.append(record)
    return decoded

def _require(usable):
    if not usable:
        raise ValueError("Unusable record")

def _with_dates(record, keys):
    # A copy with each of `keys` turned from text back into a date #
    dates = {key: datetime.fromisoformat(record[key]) if isinstance(record[key], str) else record[key] for key in keys}
    _require(all(isinstance(date, datetime) and date.tzinfo is None for date in dates.values()))
    return {**record, **dates}

def decode_transactions(raw, damaged=None):
    damaged = [] if damaged is None else damaged

    def decode(entry):
        decoded = _with_dates(entry, ("timestamp",))
        _require(_is_number(entry["amount"]))

        # The rest is optional, so a transaction is kept without any of it that can't be used #
        usable = {
            "category": _is_category,
            "in_budget": lambda value: isinstance(value, bool),
            **{key: lambda value: isinstance(value, str) for key in ("note", "retailer", "brand", "payment_method", "budget")}
        }
        for key, is_usable in usable.items():
            value = decoded.get(key, True if key == "in_budget" else None)
            if not is_usable(value) and (value is not None or key == "in_budget"):
                damaged.append(entry)
                decoded[key] = True if key == "in_budget" else None
        return decoded

    return _decode_each(raw, decode, damaged)

def decode_categories(raw, damaged=None):
    def decode(category):
        _require(_is_category(category))
        return category
    return _decode_each(raw, decode, [] if damaged is None else damaged)

def decode_colors(raw, damaged=None):
    def decode(color):
        _require(_is_color(color))
        return color
    return _decode_each(raw, decode, [] if damaged is None else damaged)

def _decode_color(record, damaged):
    # An optional color; one that can't be used counts as none picked #
    color = record.get("color")
    if color is None or _is_color(color):
        return color
    damaged.append(record)
    return None

def decode_names(raw, damaged=None):
    # Retailer and brand lists used to be plain names, which load as names with no color #
    damaged = [] if damaged is None else damaged

    def decode(entry):
        entry = {"name": entry} if isinstance(entry, str) else entry
        _require(isinstance(entry, dict) and isinstance(entry.get("name"), str))
        return {**entry, "color": _decode_color(entry, damaged)}

    return _decode_each(raw, decode, damaged)

def _decode_date(value):
    # A date saved as text, or None if it can't be used #
    try:
        date = datetime.fromisoformat(value) if isinstance(value, str) else value
    except ValueError:
        return None
    return date if isinstance(date, datetime) and date.tzinfo is None else None

def _decode_max_change(change):
    decoded = _with_dates(change, ("from",))
    _require(change["amount"] is None or _is_number(change["amount"]))
    return decoded

def _decode_carry_over(choice):
    _require(choice["mode"] in ("monthly", "weekly"))
    _require(isinstance(choice["over"], bool) and isinstance(choice["carried"], bool))
    return _with_dates(choice, ("start", "end"))

def decode_budget_settings(raw, damaged=None):
    # Anything missing from the file, or that can't be used, keeps its default #
    damaged = [] if damaged is None else damaged
    if raw is not None and not isinstance(raw, dict):
        damaged.append(raw)
        raw = None
    settings = {**DEFAULT_BUDGET_SETTINGS, **(raw or {})}

    choices = {
        "mode": ("monthly", "weekly"),
        "start_day": range(1, 32),
        "start_weekday": range(7),
        "start_on": ("day", "weekday"),
        "max_per": ("week", "month")
    }
    for key, allowed in choices.items():
        if isinstance(settings[key], (bool, float)) or settings[key] not in allowed:
            damaged.append(settings[key])
            settings[key] = DEFAULT_BUDGET_SETTINGS[key]

    # 4-week months are counted from `four_week_start`, so they can't start on a weekday without it #
    four_week_start = _decode_date(settings["four_week_start"])
    if four_week_start is None and settings["four_week_start"] is not None:
        damaged.append(settings["four_week_start"])
    if four_week_start is None and settings["start_on"] == "weekday":
        damaged.append(settings["start_on"])
        settings["start_on"] = DEFAULT_BUDGET_SETTINGS["start_on"]

    return {
        **settings,
        "four_week_start": four_week_start,
        "weekly_max_history": _decode_each(settings["weekly_max_history"], _decode_max_change, damaged),
        "long_week_max_history": _decode_each(settings["long_week_max_history"], _decode_max_change, damaged),
        "monthly_max_history": _decode_each(settings["monthly_max_history"], _decode_max_change, damaged),
        "carry_overs": _decode_each(settings["carry_overs"], _decode_carry_over, damaged)
    }

def decode_budgets(raw, damaged=None):
    # budget.json holds {"budgets": [{"name", "settings"}, ...], "current": name, "needs_name": bool} #
    # Before there could be more than one budget it held just the one budget's settings; that budget is kept #
    # under the default name, with `needs_name` set so the app asks the user to name it the next time it opens #
    damaged = [] if damaged is None else damaged
    if raw is not None and not isinstance(raw, dict):
        damaged.append(raw)
        raw = None

    def decode(budget):
        _require(isinstance(budget, dict) and isinstance(budget.get("name"), str) and budget["name"])
        return {
            "name": budget["name"],
            "color": _decode_color(budget, damaged),
            "settings": decode_budget_settings(budget.get("settings"), damaged)
        }

    budgets = _decode_each(raw.get("budgets"), decode, damaged) if raw else []
    if budgets:
        names = [budget["name"] for budget in budgets]
        current = raw.get("current") if raw.get("current") in names else names[0]
        return {
            "budgets": budgets,
            "current": current,
            "needs_name": bool(raw.get("needs_name", False)),
            "show_all": bool(raw.get("show_all", False))
        }

    old_settings = raw is not None and "budgets" not in raw
    return {
        "budgets": [{"name": DEFAULT_BUDGET_NAME, "color": None, "settings": decode_budget_settings(raw if old_settings else None, damaged)}],
        "current": DEFAULT_BUDGET_NAME,
        "needs_name": old_settings,
        "show_all": False
    }

## THE APP'S OWN SETTINGS (THE SETTINGS SCREEN), IN settings.json ##
# `list_by`: the main page's transactions a week at a time ("week") or the whole month in one list ("month") #
# (All Budgets always lists the whole month) #
# `category_text`: whether rows show their category's name; `category_opacity` is how solid it's drawn (0-1) #
# `color_scheme`: the scheme's name (see ui/theme.py); `match_budget`: use the shown budget's color for it instead #
# `all_budgets_start_on`: All Budgets' months are calendar months ("day") or 4 weeks starting on #
# `all_budgets_start_weekday` ("weekday"), counted from `all_budgets_four_week_start` like a budget's (see budget_periods.py) #

DEFAULT_APP_SETTINGS = {
    "list_by": "week",
    "category_text": True,
    "category_opacity": 0.1,
    "color_scheme": "Forest",
    "match_budget": False,
    "all_budgets_start_on": "day",
    "all_budgets_start_weekday": 0,
    "all_budgets_four_week_start": None
}
CATEGORY_OPACITY_RANGE = (0.03, 1)

def decode_app_settings(raw, damaged=None):
    # Anything missing, or that can't be used, keeps its default; an opacity out of range is brought into it #
    damaged = [] if damaged is None else damaged
    if raw is not None and not isinstance(raw, dict):
        damaged.append(raw)
        raw = None
    settings = {**DEFAULT_APP_SETTINGS, **(raw or {})}
    usable = {
        "list_by": lambda value: value in ("week", "month"),
        "category_text": lambda value: isinstance(value, bool),
        "category_opacity": _is_number,
        "color_scheme": lambda value: isinstance(value, str),
        "match_budget": lambda value: isinstance(value, bool),
        "all_budgets_start_on": lambda value: value in ("day", "weekday"),
        "all_budgets_start_weekday": lambda value: type(value) is int and 0 <= value <= 6
    }
    for key, is_usable in usable.items():
        if not is_usable(settings[key]):
            damaged.append(settings[key])
            settings[key] = DEFAULT_APP_SETTINGS[key]
    low, high = CATEGORY_OPACITY_RANGE
    settings["category_opacity"] = min(max(settings["category_opacity"], low), high)

    # 4-week months are counted from their start, so they can't be used without it #
    four_week_start = _decode_date(settings["all_budgets_four_week_start"])
    if four_week_start is None and settings["all_budgets_four_week_start"] is not None:
        damaged.append(settings["all_budgets_four_week_start"])
    if four_week_start is None and settings["all_budgets_start_on"] == "weekday":
        damaged.append(settings["all_budgets_start_on"])
        settings["all_budgets_start_on"] = DEFAULT_APP_SETTINGS["all_budgets_start_on"]
    settings["all_budgets_four_week_start"] = four_week_start

    return {key: settings[key] for key in DEFAULT_APP_SETTINGS}

## BANK STATEMENTS IMPORTED SO FAR, IN imports.json ##
# {payment method: {"spending_is_negative", "date_format", "seen"}}: how to read that account's files, as last picked #
# (None when the file didn't need it picked), and how many of each row its files have had, by its hashed key (see #
# statement_import.py) #

def decode_imports(raw, damaged=None):
    damaged = [] if damaged is None else damaged
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        damaged.append(raw)
        return {}

    imports = {}
    for account, saved in raw.items():
        if not isinstance(saved, dict) or not isinstance(saved.get("seen"), dict):
            damaged.append(saved)
            continue
        negative, date_format = saved.get("spending_is_negative"), saved.get("date_format")
        seen = {key: count for key, count in saved["seen"].items() if type(count) is int and count > 0}
        imports[account] = {
            "spending_is_negative": negative if isinstance(negative, bool) else None,
            "date_format": date_format if isinstance(date_format, str) else None,
            "seen": seen
        }
        if imports[account] != {"spending_is_negative": negative, "date_format": date_format, "seen": saved["seen"]}:
            damaged.append(saved)
    return imports

# All Budgets (every budget's transactions together) has no budget of its own: it's laid out in calendar months, #
# or 4-week months starting on a weekday if Settings says so, with no max, so it shows what was spent without #
# anything left or over #
ALL_BUDGETS_SETTINGS = decode_budget_settings(None)
ALL_BUDGETS_KEYS = {        # The app's settings for All Budgets, and the budget settings they stand for #
    "all_budgets_start_on": "start_on",
    "all_budgets_start_weekday": "start_weekday",
    "all_budgets_four_week_start": "four_week_start"
}

def settings_for_all_budgets(app_settings):
    return {**ALL_BUDGETS_SETTINGS, **{key: app_settings[app_key] for app_key, key in ALL_BUDGETS_KEYS.items()}}

def with_app_changes(app_settings, changes, now):
    # A copy of the app's settings with `changes` made; All Budgets' 4-week months are lined up as a budget's are #
    # (see with_period_changes) #
    changed = {**app_settings, **changes}
    periods = with_period_changes(
        settings_for_all_budgets(app_settings),
        {"start_on": changed["all_budgets_start_on"], "start_weekday": changed["all_budgets_start_weekday"]},
        now
    )
    return {**changed, "all_budgets_four_week_start": periods["four_week_start"]}

## THE APP'S SAVED DATA ##
# Popups work out a new list with pure functions, then hand it to one of these to keep and save #
# Nothing is changed in place, so anything still holding the old list (like a cached History page) sees it as it was #

class SavedData:
    showing_all = False     # All Budgets instead of the current budget #
    imports = {}        # Replaced by what's saved, and never changed in place #
    app_settings = DEFAULT_APP_SETTINGS         # Replaced by what's saved #
    _history = None     # What history_periods last worked out, and what from #
    _all_budgets = (None, ALL_BUDGETS_SETTINGS)     # All Budgets' settings, and the app settings they were taken from #

    def load_saved_data(self, data_dir, name_kinds):
        self.transactions_file = os.path.join(data_dir, "transactions.json")
        self.categories_file = os.path.join(data_dir, "categories.json")
        self.budget_file = os.path.join(data_dir, "budget.json")
        self.colors_file = os.path.join(data_dir, "colors.json")
        self.app_settings_file = os.path.join(data_dir, "settings.json")
        self.imports_file = os.path.join(data_dir, "imports.json")

        # Retailers, brands and payment methods the user has added for the Advanced section (retailers.json, brands.json, payment_methods.json) #
        self.names_files = {kind: os.path.join(data_dir, f"{kind}s.json") for kind in name_kinds}

        self.saved_amounts = self._load(self.transactions_file, decode_transactions)
        self.saved_categories = self._load(self.categories_file, decode_categories)
        self.saved_colors = self._load(self.colors_file, decode_colors)     # Picked from the color wheel, newest first #
        self.saved_names = {kind: self._load(path, decode_names) for kind, path in self.names_files.items()}
        self.app_settings = self._load(self.app_settings_file, decode_app_settings)    # The Settings screen's #
        self.imports = self._load(self.imports_file, decode_imports)
        hashed = hash_readable_keys(self.imports)
        if hashed != self.imports:
            self.save_imports(hashed)       # Straight away, so nothing readable is left in the file #

        # Every budget, the one being shown (its settings are `budget_settings`), and whether to ask for its name #
        budgets = self._load(self.budget_file, decode_budgets)
        self.budgets = budgets["budgets"]
        self.current_budget = budgets["current"]
        self.budget_needs_name = budgets["needs_name"]
        self.showing_all = budgets["show_all"]      # All Budgets instead of the current budget #
        self.budget_settings = settings_for(self.budgets, self.current_budget)

    def _load(self, path, decode):
        # A file with anything unusable in it is copied to a .bak before a later save leaves that out #
        damaged = []
        decoded = decode(read_json(path), damaged)
        if damaged:
            shutil.copyfile(path, _backup_path(path))
            write_json(path, decoded)       # So it isn't copied again every time the app opens #
        return decoded

    def save_transactions(self, transactions):
        self.saved_amounts = transactions
        write_json(self.transactions_file, transactions)

    def save_categories(self, categories):
        self.saved_categories = categories
        write_json(self.categories_file, categories)

    def save_colors(self, colors):
        self.saved_colors = colors
        write_json(self.colors_file, colors)

    def save_app_settings(self, settings):
        self.app_settings = settings
        write_json(self.app_settings_file, settings)

    def save_imports(self, imports):
        self.imports = imports
        write_json(self.imports_file, imports)

    def rename_import_account(self, old, new):
        # A renamed payment method keeps what was imported for it; renamed onto another one, the two are put together #
        if old == new or old not in self.imports:
            return
        moved, kept = self.imports[old], self.imports.get(new)
        if kept is not None:
            seen = {key: max(moved["seen"].get(key, 0), kept["seen"].get(key, 0)) for key in {**kept["seen"], **moved["seen"]}}
            moved = {**kept, "seen": seen}
        self.save_imports({**{name: saved for name, saved in self.imports.items() if name != old}, new: moved})

    def save_names(self, kind, entries):
        self.saved_names = {**self.saved_names, kind: entries}
        write_json(self.names_files[kind], entries)

    @property
    def budget_settings(self):
        # The settings the main page and History are laid out by: the budget being shown's, or All Budgets' #
        if self.showing_all:
            return self.all_budgets_settings
        return self._budget_settings

    @property
    def all_budgets_settings(self):
        # Taken from the app's settings again only when All Budgets' part of them changes, so they stay the same #
        # dict otherwise and History isn't worked out again for nothing (see history_periods) #
        made_from, settings = self._all_budgets
        if made_from is not self.app_settings:
            new = settings_for_all_budgets(self.app_settings)
            self._all_budgets = (self.app_settings, settings if new == settings else new)
        return self._all_budgets[1]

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
            "show_all": self.showing_all
        })

    ## THE BUDGET BEING SHOWN'S TRANSACTIONS ##

    @property
    def default_budget(self):
        # Older transactions without a budget belong to the first one #
        return self.budgets[0]["name"]

    # All Budgets shows every one, including those of budgets that were removed #

    def in_current_budget(self, entry):
        return self.showing_all or budget_of(entry, self.default_budget) == self.current_budget

    def budget_transactions(self):
        if self.showing_all:
            return self.saved_amounts
        return for_budget(self.saved_amounts, self.current_budget, self.default_budget)

    def history_periods(self, now, since=None):
        # The budget being shown's history (see budget_periods.py), worked out again only when what it's made from changes: #
        # saved data is never changed in place, so a change is always a different list, and periods and weeks begin #
        # at midnight, so the time of day doesn't matter. Everything gets the same periods, so nothing may change them #
        settings = self.budget_settings
        since = period_bounds(min(since or now, now), settings)[0]
        made_from = (self.current_budget, self.default_budget, self.showing_all, now.date(), since)

        if self._history is not None:
            transactions, old_settings, old_made_from, periods = self._history
            if transactions is self.saved_amounts and old_settings is settings and old_made_from == made_from:
                return periods

        periods = history_periods(self.budget_transactions(), settings, now, since=since)
        self._history = (self.saved_amounts, settings, made_from, periods)
        return periods
