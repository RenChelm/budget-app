#!/usr/bin/env python3
"""Fill the app with dummy data for testing every feature by hand.

Writes the app's JSON files (the same ones the app saves) into its data folder:
  - Desktop (default): $XDG_CONFIG_HOME/budget, normally ~/.config/budget
  - Emulator/phone (--emulator): the debug APK's files folder, through adb

Whatever is there first is backed up (the path is printed), so it can be put back.

What it makes, from about 8 months back up to today:
  - Everyday: monthly budget starting on the 1st, with weekly maxes that changed partway, a long week max,
    carry-overs answered on most past months (some added, some declined), and last month left unanswered so
    the carry-over question shows when the app opens
  - Weekend Trip: monthly budget starting on the 15th with one monthly max, over budget this month
  - Side Hustle: weekly budget, weeks starting on Sunday, with a small weekly max and weekly carry-overs
  - Gifts: no max set and only a few transactions
  - Categories (defaults plus custom ones, one with a color-wheel color), saved colors, and retailers/platforms,
    brands/creators and payment methods with and without colors, including names too long to fit
  - Transactions with every mix of note length, category, retailer, brand and payment method (or none),
    refunds (full and partial), transactions left out of the budget, money coming in (negative amounts),
    several on the same day, and older ones saved without a budget (they belong to the first budget)

--old-format writes a single budget the way the app saved it before there could be more than one, with no
budget on any transaction, so the app asks for the budget's name when it opens.

Run with the project's interpreter from anywhere: kivyenv/bin/python scripts/dummy_data.py
"""

import argparse
import os
import random
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta

PROJECT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_DIR)

from budget_periods import history_periods, set_carry_over          # noqa: E402
from budgets import for_budget                                      # noqa: E402
from storage import DEFAULT_BUDGET_SETTINGS, write_json             # noqa: E402

DATA_FILES = [
    "transactions.json", "categories.json", "budget.json", "colors.json",
    "retailers.json", "brands.json", "payment_methods.json",
]
APP_PACKAGE = "org.ren.budgetapp"

## IDENTIFIERS ##

FOOD = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
ENTERTAINMENT = {"name": "Entertainment", "color": [0.6, 0.4, 0.9, 1]}
APPAREL = {"name": "Apparel", "color": [0.9, 0.4, 0.7, 1]}
HOME = {"name": "Home Goods", "color": [0.3, 0.6, 0.9, 1]}
OTHER = {"name": "Other", "color": [0.6, 0.6, 0.6, 1]}
GAS = {"name": "Gas", "color": [0.9, 0.3, 0.3, 1]}
COFFEE = {"name": "Coffee", "color": [0.7, 0.5, 0.3, 1]}
SUBSCRIPTIONS = {"name": "Subscriptions", "color": [0.21, 0.83, 0.77, 1]}       # From the color wheel #
TRAVEL = {"name": "Travel", "color": [0.3, 0.7, 0.5, 1]}
SUPPLIES = {"name": "Work Supplies", "color": [0.9, 0.8, 0.2, 1]}

CATEGORIES = [SUPPLIES, TRAVEL, SUBSCRIPTIONS, COFFEE, GAS, FOOD, ENTERTAINMENT, APPAREL, HOME, OTHER]
SAVED_COLORS = [[0.21, 0.83, 0.77, 1], [0.55, 0.12, 0.35, 1], [0.95, 0.75, 0.6, 1]]

RETAILERS = [
    {"name": "Amazon", "color": [1.0, 0.6, 0.2, 1]},
    {"name": "Costco", "color": [0.3, 0.5, 0.8, 1]},
    {"name": "Shell", "color": [0.9, 0.8, 0.2, 1]},
    {"name": "Starbucks", "color": [0.3, 0.7, 0.5, 1]},
    {"name": "Steam", "color": None},
    {"name": "Target", "color": [0.9, 0.3, 0.3, 1]},
    {"name": "The Corner Bakery & Coffee House on Main Street", "color": None},     # Too long to fit #
    {"name": "Trader Joe's", "color": None},
    {"name": "Walmart", "color": [0.3, 0.6, 0.9, 1]},
    {"name": "Etsy", "color": [0.55, 0.12, 0.35, 1]},
]
BRANDS = [
    {"name": "Apple", "color": [0.6, 0.6, 0.6, 1]},
    {"name": "Kirkland", "color": None},
    {"name": "Lay's", "color": [0.9, 0.8, 0.2, 1]},
    {"name": "Nike", "color": None},
    {"name": "Nintendo", "color": [0.9, 0.3, 0.3, 1]},
    {"name": "Patagonia", "color": [0.3, 0.7, 0.5, 1]},
    {"name": "Supergiant Games", "color": [0.6, 0.4, 0.9, 1]},
    {"name": "Some Independent Creator With A Really Long Name", "color": None},    # Too long to fit #
]
PAYMENT_METHODS = [
    {"name": "Visa", "color": [0.3, 0.5, 0.8, 1]},
    {"name": "Mastercard", "color": [1.0, 0.6, 0.2, 1]},
    {"name": "Debit", "color": None},
    {"name": "Cash", "color": [0.3, 0.8, 0.4, 1]},
    {"name": "Gift Card", "color": [0.9, 0.4, 0.7, 1]},
]

def names(entries):
    return [entry["name"] for entry in entries]

## WHAT EACH CATEGORY'S TRANSACTIONS LOOK LIKE ##
# (category, weight, amount range, notes, retailers, brands) #

SHORT_NOTES = ["Lunch", "Snacks", "Refill", "Gift", "Parking", "Tip"]
LONG_NOTES = [
    "Birthday dinner for Mom at the Italian place downtown with the whole family",
    "Replacement charger after the old one stopped working halfway through the trip",
    "Split the cost of the cabin deposit with everyone, pay back later",
]

EVERYDAY_KINDS = [
    (FOOD, 8, (6, 95), ["Groceries", "Groceries for the week", "Takeout", "Pizza night", "Lunch"],
     ["Costco", "Trader Joe's", "Walmart", "Target"], ["Kirkland", "Lay's"]),
    (COFFEE, 6, (3, 9), ["Latte", "Coffee with Sam", "Cold brew", None],
     ["Starbucks", "The Corner Bakery & Coffee House on Main Street"], []),
    (GAS, 3, (30, 70), ["Fill up", None], ["Shell", "Costco"], []),
    (ENTERTAINMENT, 3, (5, 70), ["Movie", "New game", "Concert tickets", None],
     ["Steam", "Amazon"], ["Nintendo", "Supergiant Games"]),
    (SUBSCRIPTIONS, 1, (5, 20), ["Streaming", "Music", "Cloud storage"], ["Amazon"], ["Apple"]),
    (APPAREL, 1, (15, 140), ["New shoes", "Jacket", "Socks"], ["Target", "Amazon"], ["Nike", "Patagonia"]),
    (HOME, 2, (8, 120), ["Cleaning stuff", "Lamp", "Towels", "Plants"], ["Target", "Walmart", "Amazon"], []),
    (OTHER, 1, (2, 40), ["Haircut", "Stamps", "Pharmacy"], [], []),
    (None, 1, (1, 30), ["Misc", None], [], []),        # Uncategorized #
]
TRIP_KINDS = [
    (TRAVEL, 4, (40, 260), ["Hotel", "Gas for the drive", "Train tickets", "Cabin deposit"], ["Amazon", "Shell"], []),
    (FOOD, 4, (12, 90), ["Dinner out", "Breakfast", "Road snacks"], ["Trader Joe's", "Starbucks"], ["Lay's"]),
    (ENTERTAINMENT, 2, (15, 80), ["Museum", "Mini golf", "Boat rental"], [], []),
]
HUSTLE_KINDS = [
    (SUPPLIES, 5, (4, 45), ["Packaging", "Stickers", "Printer ink", "Shipping labels"], ["Amazon", "Etsy", "Walmart"], []),
    (SUBSCRIPTIONS, 1, (10, 25), ["Website hosting", "Design app"], [], ["Apple"]),
    (GAS, 1, (15, 40), ["Market day drive"], ["Shell"], []),
]
GIFT_KINDS = [
    (OTHER, 1, (20, 120), ["Birthday present", "Wedding gift", "Thank-you flowers"], ["Etsy", "Amazon", "Target"], []),
]

## MAKING TRANSACTIONS ##

class Maker:
    def __init__(self, rng, now):
        self.rng = rng
        self.now = now

    def moment(self, day):
        # A time of day that isn't in the future #
        latest = self.now if day.date() == self.now.date() else day.replace(hour=23, minute=59)
        earliest = day.replace(hour=7, minute=0)
        if latest <= earliest:
            return latest.replace(second=0, microsecond=0)
        seconds = self.rng.randint(0, int((latest - earliest).total_seconds()))
        return (earliest + timedelta(seconds=seconds)).replace(microsecond=0)

    def entry(self, kinds, day, budget):
        rng = self.rng
        category, _, (low, high), notes, retailers, brands = rng.choices(kinds, weights=[k[1] for k in kinds])[0]

        note = rng.choice(notes)
        roll = rng.random()
        if roll < 0.06:
            note = rng.choice(LONG_NOTES)
        elif roll < 0.15:
            note = rng.choice(SHORT_NOTES)
        elif roll < 0.22:
            note = None

        entry = {
            "amount": round(rng.uniform(low, high), 2),
            "timestamp": self.moment(day),
            "category": category,
            "note": note,
            "retailer": rng.choice(retailers) if retailers and rng.random() < 0.75 else None,
            "brand": rng.choice(brands) if brands and rng.random() < 0.5 else None,
            "payment_method": rng.choice(names(PAYMENT_METHODS)) if rng.random() < 0.7 else None,
            "in_budget": rng.random() > 0.04,       # A few left out of the budget #
        }
        if budget is not None:
            entry["budget"] = budget
        return entry

    def days(self, start, end, per_week):
        # Random days from `start` to today (or `end`), about `per_week` transactions a week #
        day = start
        last = min(end, self.now)
        while day <= last:
            if self.rng.random() < per_week / 7:
                yield day
                # Some days get a second or third transaction #
                if self.rng.random() < 0.25:
                    yield day
            day += timedelta(days=1)

def refund(entry, amount):
    note = entry.get("note")
    return {**entry, "amount": -amount, "note": f"Refund: {note}" if note else "Refund"}

def midnight(moment):
    return datetime(moment.year, moment.month, moment.day)

def months_back(now, count, day=1):
    month = now.month - count
    year = now.year + (month - 1) // 12
    return datetime(year, (month - 1) % 12 + 1, day)

## BUDGET SETTINGS ##

def everyday_settings(now):
    return {
        **DEFAULT_BUDGET_SETTINGS,
        "mode": "monthly",
        "start_day": 1,
        "weekly_max_history": [
            {"from": months_back(now, 8), "amount": 150.0},
            {"from": months_back(now, 3), "amount": 175.0},     # Raised partway, so older months keep $150 #
        ],
        "long_week_max_history": [{"from": months_back(now, 8), "amount": 210.0}],
    }

def trip_settings(now):
    return {
        **DEFAULT_BUDGET_SETTINGS,
        "mode": "monthly",
        "start_day": 15,
        "max_per": "month",
        "weekly_max_history": [{"from": months_back(now, 4, 15), "amount": 80.0}],     # Kept for switching back #
        "monthly_max_history": [{"from": months_back(now, 4, 15), "amount": 400.0}],
    }

def hustle_settings(now):
    return {
        **DEFAULT_BUDGET_SETTINGS,
        "mode": "weekly",
        "start_weekday": 6,     # Sunday #
        "weekly_max_history": [{"from": months_back(now, 4), "amount": 60.0}],
    }

def answer_carry_overs(transactions, settings, now, rng):
    # Answers every finished week (weekly mode) or month (monthly mode) that ended over or under, oldest first, #
    # since each answer changes the ones after it; the last one is left unanswered so the app asks about it #
    weekly = settings["mode"] == "weekly"
    while True:
        periods = history_periods(transactions, settings, now)
        spans = [week for period in periods for week in period["weeks"]] if weekly else periods
        unanswered = [span for span in spans if span["carry_over"] and not span["carry_over"]["answered"]]
        if len(unanswered) <= 1:
            return settings
        span = unanswered[0]
        settings = {
            **settings,
            "carry_overs": set_carry_over(
                settings["carry_overs"], settings["mode"], span["start"], span["end"],
                span["carry_over"]["over"], rng.random() < 0.65
            )
        }

## ALL OF IT ##

def build(now, seed, old_format=False):
    rng = random.Random(seed)
    make = Maker(rng, now)
    today = midnight(now)
    transactions = []

    # Everyday: the first budget; its older transactions were saved before budgets, so they have none #
    everyday_start = months_back(now, 8)
    legacy_until = months_back(now, 2)
    for day in make.days(everyday_start, today, per_week=3.5):
        budget = None if old_format or day < legacy_until else "Everyday"
        transactions.append(make.entry(EVERYDAY_KINDS, day, budget))

    # Money coming in, refunds (full and partial), and a refund of something left out of the budget #
    purchases = [entry for entry in transactions if entry["amount"] > 20 and entry["category"] in (APPAREL, HOME, ENTERTAINMENT)]
    for entry in rng.sample(purchases, min(4, len(purchases))):
        transactions.append(refund(entry, entry["amount"] if rng.random() < 0.5 else round(entry["amount"] / 3, 2)))
    left_out = [entry for entry in transactions if not entry["in_budget"] and entry["amount"] > 0]
    if left_out:
        transactions.append(refund(left_out[0], left_out[0]["amount"]))
    for weeks_ago in (1, 5, 11):
        day = today - timedelta(weeks=weeks_ago, days=2)
        transactions.append({
            "amount": -round(rng.uniform(15, 60), 2), "timestamp": make.moment(day), "category": None,
            "note": "Paid back by Sam", "retailer": None, "brand": None, "payment_method": "Cash",
            "in_budget": True, **({} if old_format else {"budget": "Everyday"})
        })

    # A busy day this week, so the list scrolls and sorts with ties #
    for _ in range(6):
        transactions.append(make.entry(EVERYDAY_KINDS, today, None if old_format else "Everyday"))

    budgets = [{"name": "Everyday", "color": [0.3, 0.6, 0.9, 1], "settings": everyday_settings(now)}]

    if not old_format:
        # Weekend Trip: light spending in older months, then a big trip this month that goes over its monthly max #
        trip_start = months_back(now, 4, 15)
        for day in make.days(trip_start, today - timedelta(days=12), per_week=0.5):
            transactions.append(make.entry(TRIP_KINDS, day, "Weekend Trip"))
        for days_ago in (9, 8, 8, 2):
            transactions.append(make.entry(TRIP_KINDS, today - timedelta(days=days_ago), "Weekend Trip"))
        transactions.append({
            **make.entry(TRIP_KINDS, today - timedelta(days=9), "Weekend Trip"),
            "amount": 320.0, "category": TRAVEL, "note": "Cabin for the weekend", "payment_method": "Visa", "in_budget": True,
        })

        # Side Hustle: a few supplies most weeks #
        for day in make.days(months_back(now, 4), today, per_week=2):
            transactions.append(make.entry(HUSTLE_KINDS, day, "Side Hustle"))

        # Gifts: no max, just a handful #
        for days_ago in (70, 41, 12):
            transactions.append(make.entry(GIFT_KINDS, today - timedelta(days=days_ago), "Gifts"))

        budgets += [
            {"name": "Weekend Trip", "color": [0.3, 0.7, 0.5, 1], "settings": trip_settings(now)},
            {"name": "Side Hustle", "color": None, "settings": hustle_settings(now)},
            {"name": "Gifts", "color": [0.9, 0.4, 0.7, 1], "settings": dict(DEFAULT_BUDGET_SETTINGS)},
        ]

    transactions.sort(key=lambda entry: entry["timestamp"])

    # Carry-overs are answered against each budget's own transactions #
    default = budgets[0]["name"]
    budgets = [
        {**budget, "settings": answer_carry_overs(for_budget(transactions, budget["name"], default), budget["settings"], now, rng)}
        for budget in budgets
    ]

    if old_format:
        budget_file = budgets[0]["settings"]       # Budgets had no name or color then #
    else:
        budget_file = {"budgets": budgets, "current": "Everyday", "needs_name": False}

    return {
        "transactions.json": transactions,
        "categories.json": CATEGORIES,
        "budget.json": budget_file,
        "colors.json": SAVED_COLORS,
        "retailers.json": RETAILERS,
        "brands.json": BRANDS,
        "payment_methods.json": PAYMENT_METHODS,
    }

## WRITING IT ##

def desktop_dir():
    return os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "budget")

def backup_name():
    return f"budget-backup-{datetime.now():%Y%m%d-%H%M%S}"

def write_desktop(files, data_dir):
    if os.path.isdir(data_dir) and os.listdir(data_dir):
        backup = os.path.join(os.path.dirname(data_dir), backup_name())
        shutil.copytree(data_dir, backup)
        print(f"Backed up {data_dir} to {backup}")
    os.makedirs(data_dir, exist_ok=True)
    for name, data in files.items():
        write_json(os.path.join(data_dir, name), data)
    print(f"Wrote dummy data to {data_dir}")

def adb_path():
    sdk = os.environ.get("ANDROID_SDK_ROOT") or os.path.expanduser("~/Android/Sdk")
    path = os.path.join(sdk, "platform-tools", "adb")
    return path if os.path.exists(path) else "adb"

def write_emulator(files):
    # run-as only works on a debug build; the app is stopped so it doesn't keep showing the old data #
    adb = adb_path()
    run = lambda *args, **kwargs: subprocess.run([adb, *args], check=True, **kwargs)
    run("shell", "am", "force-stop", APP_PACKAGE)

    backup = os.path.join(desktop_dir() + "-emulator-backups", backup_name())
    os.makedirs(backup)
    for name in DATA_FILES:
        result = subprocess.run([adb, "exec-out", "run-as", APP_PACKAGE, "cat", f"files/{name}"], capture_output=True)
        if result.returncode == 0 and result.stdout and b"No such file" not in result.stdout:
            with open(os.path.join(backup, name), "wb") as f:
                f.write(result.stdout)
    print(f"Backed up the emulator's data to {backup}")

    with tempfile.TemporaryDirectory() as staging:
        for name, data in files.items():
            path = os.path.join(staging, name)
            write_json(path, data)
            with open(path, "rb") as f:
                run("shell", "run-as", APP_PACKAGE, "sh", "-c", f"'cat > files/{name}'", input=f.read())
    print(f"Wrote dummy data to {APP_PACKAGE} on the emulator; open the app to see it")

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--emulator", action="store_true", help="write to the debug APK on the emulator/phone through adb")
    parser.add_argument("--dir", help="write to this folder instead of the desktop app's data folder")
    parser.add_argument("--old-format", action="store_true",
                        help="one budget saved the old way, so the app asks for its name when it opens")
    parser.add_argument("--seed", type=int, default=7, help="change for different (but repeatable) random data")
    args = parser.parse_args()

    files = build(datetime.now().replace(microsecond=0), args.seed, old_format=args.old_format)
    count = len(files["transactions.json"])
    if args.emulator:
        write_emulator(files)
    else:
        write_desktop(files, args.dir or desktop_dir())
    print(f"{count} transactions")

if __name__ == "__main__":
    main()
