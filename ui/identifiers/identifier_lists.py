from named_lists import NAME_KIND_PLURALS
from ui.identifiers.category_select_popup import CategorySelectPopup
from ui.identifiers.name_select_popup import NameSelectPopup

## THE USER'S OWN LISTS: CATEGORIES, RETAILERS, BRANDS AND PAYMENT METHODS ##
# Listed in the app menu (the three bars) under "IDENTIFIERS"; each opens its list for managing, not picking #

# What each list is called, by its kind ("category", or a NAME_KINDS kind), in the order they're listed #
IDENTIFIER_LISTS = {"category": "Categories", **NAME_KIND_PLURALS}

def open_identifier_list(app, kind):
    # Without a category button or `on_select`, the list manages its entries instead of picking one #
    # Returns the list, now open #
    popup = CategorySelectPopup(app) if kind == "category" else NameSelectPopup(app, kind)
    popup.open()
    return popup
