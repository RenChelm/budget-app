## LISTS OF NAMED THINGS: CATEGORIES, RETAILERS, BRANDS, PAYMENT METHODS (AND BUDGETS, SEE budgets.py) ##
# Each entry is {"name": ..., "color": [r, g, b, a]}; only a category has to have a color (otherwise None) #
# Names are matched ignoring case, and each change returns a new list and leaves the old one as it was #

# Optional transaction details picked from a saved list; there are no defaults, the user adds every one #
NAME_KINDS = {"retailer": "Retailer/Platform", "brand": "Brand/Creator", "payment_method": "Payment Method"}
NAME_KIND_PLURALS = {"retailer": "Retailers/Platforms", "brand": "Brands/Creators", "payment_method": "Payment Methods"}

DEFAULT_CATEGORIES = [
    {"name": "Food",          "color": [1, 0.6, 0.2, 1]},
    {"name": "Entertainment", "color": [0.6, 0.4, 0.9, 1]},
    {"name": "Apparel",       "color": [0.9, 0.4, 0.7, 1]},
    {"name": "Home Goods",    "color": [0.3, 0.6, 0.9, 1]},
    {"name": "Other",         "color": [0.6, 0.6, 0.6, 1]},
]

def find_entry(entries, name):
    # The entry called `name` ignoring case, or None #
    key = name.casefold()
    return next((entry for entry in entries if entry["name"].casefold() == key), None)

def matching(entries, query):
    # Entries with `query` anywhere in their name #
    key = query.strip().casefold()
    return [entry for entry in entries if key in entry["name"].casefold()]

def sorted_by_name(entries):
    return sorted(entries, key=lambda entry: entry["name"].casefold())

def delete_entry(entries, name):
    return [entry for entry in entries if entry["name"] != name]

## RETAILERS, BRANDS AND PAYMENT METHODS (KEPT A-Z) ##
# Transactions store just the name, so a color change shows everywhere at once #

def name_color(entries, name):
    # The color picked for `name`, or None if it has none or is no longer in the list #
    entry = find_entry(entries, name) if name else None
    return entry["color"] if entry else None

def add_name(entries, name, color=None):
    # Returns the new list and the name to use; one already saved in a different case is reused as it is #
    existing = find_entry(entries, name)
    if existing is not None:
        return entries, existing["name"]
    return sorted_by_name(entries + [{"name": name, "color": color}]), name

def edit_name(entries, old, new, color):
    # Renaming onto another saved name merges the two, keeping the color just picked #
    others = delete_entry(entries, old)
    existing = find_entry(others, new)
    if existing is not None:
        others.remove(existing)
        new = existing["name"]
    return sorted_by_name(others + [{"name": new, "color": color}]), new

## CATEGORIES (KEPT NEWEST FIRST) ##

def add_category(categories, category):
    # Returns the new list and the category to use; one already saved under that name is reused as it is #
    existing = find_entry(categories, category["name"])
    if existing is not None:
        return categories, existing
    return [category] + categories, category

def edit_category(categories, old_name, category):
    # Returns the new list and the category to use, which takes the old one's place in the list #
    # Renaming onto another saved category merges the two, keeping that one's name and the color just picked #
    # A name that's no longer in the list leaves the list as it was #
    index = next((i for i, c in enumerate(categories) if c["name"] == old_name), None)
    if index is None:
        return categories, category
    existing = find_entry([c for c in categories if c["name"] != old_name], category["name"])
    if existing is not None:
        category = {**category, "name": existing["name"]}
    merged = (old_name, category["name"])
    return [category if i == index else c for i, c in enumerate(categories) if i == index or c["name"] not in merged], category
