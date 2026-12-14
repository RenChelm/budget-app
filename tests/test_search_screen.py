import time
from datetime import datetime, timedelta

import pytest
from kivy.app import App
from kivy.clock import Clock

from helpers import build_app, make_entry
from core.search import scope_bounds

COFFEE = {"name": "Coffee", "color": [0.5, 0.3, 0.1, 1]}


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def search(app, text, field=None, scope=None):
    screen = app.search_screen
    if field is not None:
        screen.set_field(field)
    if scope is not None:
        screen.set_scope(scope)
    screen.search_box.text = text
    screen.refresh()
    return [row["index"] for row in screen.rv.data]


def menu_button(app):
    from ui.buttons.menu_button import MenuButton

    return next(w for w in app.screen_manager.walk() if isinstance(w, MenuButton))


## OPENING IT ##

def search_button(app):
    from ui.buttons.search_button import SearchButton

    return next(w for w in app.screen_manager.walk() if isinstance(w, SearchButton))


def test_the_search_button_opens_the_search_screen_and_back_returns(app):
    search_button(app).dispatch("on_release")

    assert app.screen_manager.current == "search"
    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "main"


def test_search_is_no_longer_in_the_app_menu(app):
    button = menu_button(app)
    button.open_menu()
    assert "Search" not in [row.label.text for row in button.menu.rows]
    button.menu.dismiss(animation=False)


def test_the_search_button_sits_left_of_the_menu_button_at_the_same_size(app):
    from ui.buttons.rounded_button import RoundedButton

    search, menu = search_button(app), menu_button(app)
    controls = menu.parent
    controls.size = (360, 60)
    controls.do_layout()

    assert search.size == menu.size
    assert search.right < menu.x
    assert search.center_y == menu.center_y
    assert isinstance(search, RoundedButton) and search.text == ""
    assert tuple(search.fill_color) == tuple(menu.fill_color)
    assert tuple(search.border_color) == tuple(menu.border_color)


def test_the_title_stays_clear_of_the_search_button_but_fits_all_budgets(app):
    search = search_button(app)
    top_bar = app.title_label.parent
    top_bar.size = (360, 80)
    top_bar.do_layout()
    search.parent.do_layout()

    app.title_label.text = "A Budget With A Name Far Too Long To Fit Up Here"
    top_bar.do_layout()
    assert app.title_label.right < search.x

    app.title_label.text = "All Budgets"
    assert app.title_label.width < app.title_label.max_width       # Not cut short #


## WHAT'S FOUND ##

def test_nothing_is_listed_until_something_is_typed(app):
    app.save_transactions([make_entry(5.0, datetime.now(), COFFEE)])
    assert search(app, "") == []
    assert app.search_screen.empty_label.text.startswith("Search by")
    assert app.search_screen.results_label.text == ""


def test_search_finds_matching_transactions_of_all_time(app):
    now = datetime.now()
    app.save_transactions([
        make_entry(5.0, now - timedelta(days=400), COFFEE),
        make_entry(7.0, now, note="Lunch"),
        make_entry(3.0, now - timedelta(days=1), COFFEE, note="Latte"),
    ])
    assert search(app, "coffee") == [2, 0]
    assert app.search_screen.results_label.text == "2 transactions · $8.00 spent"
    assert search(app, "nothing like this") == []
    assert app.search_screen.empty_label.text == "No transactions found."


def test_search_in_one_field(app):
    now = datetime.now()
    app.save_transactions([make_entry(5.0, now, COFFEE, note="Not coffee"), make_entry(6.0, now, note="Coffee beans")])
    assert sorted(search(app, "coffee", field="note")) == [0, 1]
    assert search(app, "coffee", field="category") == [0]
    assert app.search_screen.field_button.text == "Category"


def test_search_in_menu_lists_every_field_with_a_check_on_the_one_in_use(app):
    screen = app.search_screen
    screen.set_field("brand")
    screen.open_field_menu()
    menu = screen.field_menu
    assert [row.label.text for row in menu.rows] == [
        "Everything", "Amount", "Date & Time", "Category", "Note", "Retailer/Platform", "Brand/Creator", "Payment Method"
    ]
    assert [row.value for row in menu.rows if row.selected] == ["brand"]

    menu.rows[4].dispatch("on_release")
    assert screen.field == "note"


def test_search_keeps_to_the_budget_shown(app):
    now = datetime.now()
    app.create_budget("Trip", show=False)
    app.save_transactions([make_entry(5.0, now, COFFEE), {**make_entry(6.0, now, COFFEE), "budget": "Trip"}])
    assert search(app, "coffee") == [0]

    app.show_all_budgets()
    assert sorted(search(app, "coffee")) == [0, 1]


## MONTH AND WEEK ##

def test_month_and_week_search_the_current_one(app):
    now = datetime.now()
    settings = app.budget_settings
    month, week = scope_bounds("month", now, settings), scope_bounds("week", now, settings)
    app.save_transactions([
        make_entry(1.0, now, COFFEE),
        make_entry(2.0, week[0] - timedelta(seconds=1), COFFEE),       # Earlier week #
        make_entry(3.0, month[0] - timedelta(seconds=1), COFFEE),      # Earlier month #
    ])

    assert sorted(search(app, "coffee", scope="all")) == [0, 1, 2]
    assert search(app, "coffee", scope="week") == [0]
    assert app.search_screen.period_label.text.startswith("This Week · ")
    month_found = search(app, "coffee", scope="month")
    assert 0 in month_found and 2 not in month_found
    assert app.search_screen.period_label.text.startswith("This Month · ")


def test_arrows_step_back_to_earlier_months_but_not_past_now_or_the_first_transaction(app):
    now = datetime.now()
    month = scope_bounds("month", now, app.budget_settings)
    app.save_transactions([make_entry(3.0, month[0] - timedelta(days=1), COFFEE)])
    screen = app.search_screen
    search(app, "coffee", scope="month")

    assert screen.next_btn.disabled and not screen.prev_btn.disabled
    screen.step(1)
    assert screen.bounds == month           # Can't go past the current month #

    screen.step(-1)
    assert screen.bounds[1] == month[0]
    assert [row["index"] for row in screen.rv.data] == [0]
    assert screen.prev_btn.disabled and not screen.next_btn.disabled    # Nothing before the first transaction #
    screen.step(-1)
    assert screen.bounds[1] == month[0]


def test_all_time_has_no_arrows(app):
    screen = app.search_screen
    search(app, "x", scope="all")
    assert screen.prev_btn.opacity == 0 and screen.next_btn.opacity == 0
    assert screen.period_label.text == "Every transaction"


## EDITING WHAT'S FOUND ##

def test_rows_open_the_transaction_to_edit_and_the_results_follow_changes(app):
    now = datetime.now()
    app.save_transactions([make_entry(5.0, now, COFFEE), make_entry(6.0, now, COFFEE)])
    app.open_search()
    assert sorted(search(app, "coffee")) == [0, 1]

    app.delete_entry(0)
    assert [row["index"] for row in app.search_screen.rv.data] == [0]
    assert app.search_screen.rv.data[0]["amount_text"] == "$6.00"
