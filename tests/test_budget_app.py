import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

from kivy.app import App
from kivy.clock import Clock
from kivy.uix.button import Button
from helpers import build_app, list_hints, listed, make_entry, row_button


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def current_page(app):
    return app.week_carousel.current_slide


def transaction_rows(page):
    # Leaves out the whole month's week dividers (All Budgets starts on the whole month) #
    return [row for row in page.rv.data if "index" in row]


## PERSISTENCE ON STARTUP ##

def test_build_loads_persisted_transactions(tmp_path, kivy_window):
    (tmp_path / "transactions.json").write_text(json.dumps([
        {"amount": 9.99, "timestamp": "2026-07-01T12:00:00", "category": None, "note": None}
    ]))

    instance = build_app(tmp_path)

    assert len(instance.saved_amounts) == 1
    assert isinstance(instance.saved_amounts[0]["timestamp"], datetime)
    assert instance.saved_amounts[0]["amount"] == 9.99


def test_build_handles_corrupt_transactions_json(tmp_path, kivy_window):
    (tmp_path / "transactions.json").write_text("{not valid json")

    instance = build_app(tmp_path)  # should not raise

    assert instance.saved_amounts == []


def test_keyboard_keeps_the_text_box_being_typed_in_visible(app):
    from kivy.core.window import Window

    assert Window.softinput_mode == "below_target"


def test_build_handles_missing_files(tmp_path, kivy_window):
    instance = build_app(tmp_path)  # should not raise

    assert instance.saved_amounts == []
    assert instance.saved_categories == []
    assert instance.saved_names == {"retailer": [], "brand": [], "payment_method": []}
    assert instance.saved_colors == []


def test_build_loads_saved_custom_colors(tmp_path, kivy_window):
    (tmp_path / "colors.json").write_text(json.dumps([[0.8, 0.4, 0.4, 1]]))

    instance = build_app(tmp_path)

    assert instance.saved_colors == [[0.8, 0.4, 0.4, 1]]
    assert instance.colors_file == str(tmp_path / "colors.json")


def test_build_loads_saved_retailers_and_brands(tmp_path, kivy_window):
    (tmp_path / "retailers.json").write_text(json.dumps([{"name": "Target", "color": [0.9, 0.3, 0.3, 1]}, {"name": "Walmart", "color": None}]))
    (tmp_path / "brands.json").write_text("{not valid json")

    instance = build_app(tmp_path)

    assert instance.saved_names == {
        "retailer": [{"name": "Target", "color": [0.9, 0.3, 0.3, 1]}, {"name": "Walmart", "color": None}],
        "brand": [],
        "payment_method": [],
    }
    assert instance.names_files == {
        "retailer": str(tmp_path / "retailers.json"),
        "brand": str(tmp_path / "brands.json"),
        "payment_method": str(tmp_path / "payment_methods.json"),
    }


def test_build_loads_saved_payment_methods(tmp_path, kivy_window):
    (tmp_path / "payment_methods.json").write_text(json.dumps([{"name": "Cash", "color": None}, {"name": "Visa", "color": [0.3, 0.6, 0.9, 1]}]))

    instance = build_app(tmp_path)

    assert instance.saved_names["payment_method"] == [{"name": "Cash", "color": None}, {"name": "Visa", "color": [0.3, 0.6, 0.9, 1]}]


def test_build_loads_older_lists_of_plain_names_as_names_with_no_color(tmp_path, kivy_window):
    (tmp_path / "brands.json").write_text(json.dumps(["Lay's", "Nike"]))

    instance = build_app(tmp_path)

    assert instance.saved_names["brand"] == [{"name": "Lay's", "color": None}, {"name": "Nike", "color": None}]


def test_build_loads_older_transactions_without_retailer_or_brand(tmp_path, kivy_window):
    (tmp_path / "transactions.json").write_text(json.dumps([
        {"amount": 9.99, "timestamp": "2026-07-01T12:00:00", "category": None, "note": None},
        {"amount": 4.29, "timestamp": "2026-07-02T12:00:00", "category": None, "note": None, "retailer": "Walmart", "brand": "Lay's"}
    ]))

    instance = build_app(tmp_path)

    assert [entry.get("retailer") for entry in instance.saved_amounts] == [None, "Walmart"]
    assert [entry.get("brand") for entry in instance.saved_amounts] == [None, "Lay's"]


## DELETE ENTRY ##

def test_delete_entry_removes_and_persists(app):
    app.saved_amounts = [
        make_entry(10.0, datetime.now()),
        make_entry(20.0, datetime.now()),
    ]

    app.delete_entry(0)

    assert len(app.saved_amounts) == 1
    assert app.saved_amounts[0]["amount"] == 20.0

    with open(app.transactions_file) as f:
        saved = json.load(f)
    assert len(saved) == 1


@pytest.mark.parametrize("bad_index", [-1, 5])
def test_delete_entry_ignores_out_of_range_index(app, bad_index):
    app.saved_amounts = [make_entry(5.0, datetime.now())]

    app.delete_entry(bad_index)

    assert len(app.saved_amounts) == 1


## UPDATE DISPLAY ##

def test_empty_week_shows_message_without_a_row(app):
    app.saved_amounts = []
    app.update_display()

    assert current_page(app).rv.data == []
    assert current_page(app).empty_label.text == "No transactions yet."
    assert app.spent_label.text == "Spent: $0.00"
    assert app.trans_label.text == "Transactions: 0"
    assert app.left_label.text == "No weekly max set"


def test_update_display_sorts_newest_first_and_formats_rows(app):
    week_start = current_page(app).start
    food = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
    app.saved_amounts = [
        make_entry(5.0, week_start + timedelta(hours=1), category=food),
        make_entry(12.5, week_start + timedelta(hours=2), category=None, note="late lunch"),
        make_entry(99.0, week_start - timedelta(hours=1)),  # previous week, not shown #
    ]

    app.update_display()
    rows = current_page(app).rv.data

    assert len(rows) == 2
    assert rows[0]["index"] == 1  # the "now" entry sorts first
    assert rows[0]["category_text"] == "Uncategorized"
    assert rows[0]["amount_text"] == "$12.50"
    assert rows[0]["note_text"] == "late lunch"
    assert rows[1]["index"] == 0
    assert rows[1]["category_text"] == "Food"
    assert rows[1]["category_color"] == food["color"]
    assert current_page(app).empty_label.text == ""

    assert app.spent_label.text == "Spent: $17.50"
    assert app.trans_label.text == "Transactions: 2"


## SELECT CATEGORY ##

def test_select_category_updates_button_and_state(app):
    btn = Button()
    popup = MagicMock()
    category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}

    app.select_category(category, btn, popup)

    assert app.selected_category == category
    assert btn.text == "Food"
    assert list(btn.fill_color) == category["color"]
    popup.dismiss.assert_called_once()


@pytest.mark.parametrize("editing", [False, True])
def test_renaming_the_picked_category_saves_the_transaction_with_its_new_name(app, editing):
    from ui.identifiers.category_select_popup import CategorySelectPopup
    from ui.transactions.add_transaction_popup import AddTransactionPopup
    from ui.transactions.edit_transaction_popup import EditTransactionPopup

    gas, fuel = {"name": "Gas", "color": [0.9, 0.3, 0.3, 1]}, {"name": "Fuel", "color": [0, 0, 1, 1]}
    app.save_categories([gas])
    btn = Button()
    if editing:
        app.save_transactions([make_entry(5.0, datetime(2026, 7, 1), gas)])
        popup = EditTransactionPopup(app, 0)
    else:
        popup = AddTransactionPopup(app)
        popup.amount_input_box.text = "5"
        app.selected_category = gas

    CategorySelectPopup(app, btn)._on_edit_save(fuel, gas)
    popup.save()

    assert btn.text == "Fuel" and list(btn.fill_color) == [0, 0, 1, 1]
    assert [entry["category"] for entry in app.saved_amounts] == [fuel]


def test_a_category_can_be_edited_before_any_transaction_popup_was_opened(app):
    from ui.identifiers.category_select_popup import CategorySelectPopup

    gas, fuel = {"name": "Gas", "color": [0.9, 0.3, 0.3, 1]}, {"name": "Fuel", "color": [0, 0, 1, 1]}
    app.save_categories([gas])

    CategorySelectPopup(app)._on_edit_save(fuel, gas)

    assert app.saved_categories == [fuel]


def test_negative_amounts_put_the_minus_before_the_dollar_sign():
    from ui.main_page import info_panel_text
    from ui.transactions.entry_row import row_data

    assert row_data(0, make_entry(-5.0, datetime(2026, 7, 1)))["amount_text"] == "-$5.00"
    assert info_panel_text({"spent": -5.0, "left": None, "carried_in": 0, "count": 1})[0] == "Spent: -$5.00"


def test_select_category_without_button_still_dismisses(app):
    popup = MagicMock()
    category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}

    app.select_category(category, None, popup)

    assert app.selected_category == category
    popup.dismiss.assert_called_once()


## SORTING ##

def _sorted_amounts(app):
    return [row["amount_text"] for row in current_page(app).rv.data]


def _sorting_entries(app):
    middle = current_page(app).start + timedelta(days=2)
    return [
        make_entry(20.0, middle),
        make_entry(5.0, middle + timedelta(days=1)),
        make_entry(50.0, middle - timedelta(days=1)),
    ]


def test_default_sort_is_newest_first(app):
    app.saved_amounts = _sorting_entries(app)
    app.update_display()

    assert _sorted_amounts(app) == ["$5.00", "$20.00", "$50.00"]


def test_toggle_date_sort_shows_oldest_first(app):
    app.saved_amounts = _sorting_entries(app)
    app.toggle_sort_order()

    assert _sorted_amounts(app) == ["$50.00", "$20.00", "$5.00"]


def test_sort_by_amount_biggest_first_then_smallest(app):
    app.saved_amounts = _sorting_entries(app)
    app.set_sort_method("amount")
    assert _sorted_amounts(app) == ["$50.00", "$20.00", "$5.00"]

    app.toggle_sort_order()
    assert _sorted_amounts(app) == ["$5.00", "$20.00", "$50.00"]


def test_switching_sort_method_resets_to_descending(app):
    app.toggle_sort_order()
    app.set_sort_method("amount")

    assert app.sort_by == "amount"
    assert app.sort_descending is True


@pytest.fixture
def sort_icon(app, kivy_window):
    from ui.transactions.sort_controls import SortControls

    controls = SortControls(app, size_hint=(None, None), size=(36, 50), pos=(0, 500))
    kivy_window.add_widget(controls)
    yield controls
    for widget in list(kivy_window.children):
        kivy_window.remove_widget(widget)


def test_the_sort_controls_are_just_the_arrows_icon(app):
    from ui.transactions.sort_controls import SortControls, SortIconButton

    controls = SortControls(app)
    assert isinstance(controls, SortIconButton)
    assert controls.children == [] and controls.text == ""      # No text or triangle beside it #


def test_the_sort_icon_is_a_rounded_button_like_the_title(app, kivy_window):
    from ui.theme import SEAFOAM, SEAFOAM_BORDER
    from ui.buttons.rounded_button import PRESSED_SHADE
    from ui.transactions.sort_controls import SortControls

    controls = next(w for w in app.screen_manager.walk() if isinstance(w, SortControls))
    assert tuple(controls.fill_color) == pytest.approx(SEAFOAM)
    assert tuple(controls.border_color) == pytest.approx(SEAFOAM_BORDER)
    assert controls.width == controls.height == app.title_label.height

    controls.state = "down"
    assert controls.fill_instruction.rgba[0] == pytest.approx(SEAFOAM[0] * PRESSED_SHADE)
    controls.state = "normal"


def test_tapping_the_sort_icon_opens_the_same_card_as_the_budget_menu(app, sort_icon):
    from ui.common.card_menu import selected_color, CardMenu

    sort_icon.dispatch("on_release")
    menu = sort_icon.menu

    assert isinstance(menu, CardMenu) and menu.parent is not None
    assert [row.label.text for row in menu.method_rows] == ["Date", "Amount"]
    assert [row.label.text for row in menu.order_rows] == ["Newest first", "Oldest first"]
    for rows in (menu.method_rows, menu.order_rows):
        assert rows[0].selected and rows[0].label.bold and rows[0].check.opacity == 1
        assert tuple(rows[0].fill_color.rgba) == pytest.approx(selected_color())
        assert not rows[1].selected and rows[1].check.opacity == 0
    assert menu.top <= sort_icon.to_window(sort_icon.x, sort_icon.y)[1]       # Under the icon #


def test_picking_amount_from_the_sort_menu_sorts_by_it_largest_first_and_stays_open(app, sort_icon):
    app.toggle_sort_order()
    sort_icon.open_menu()
    menu = sort_icon.menu
    closed = []
    menu.bind(on_dismiss=lambda inst: closed.append(True))
    rows = menu.method_rows + menu.order_rows
    menu.method_rows[1].dispatch("on_release")

    assert not closed

    assert app.sort_by == "amount" and app.sort_descending is True
    assert menu.parent is not None and menu.method_rows + menu.order_rows == rows       # Same rows, updated #
    assert [row.selected for row in menu.method_rows] == [False, True]
    assert [row.check.opacity for row in menu.method_rows] == [0, 1]
    assert [row.label.text for row in menu.order_rows] == ["Largest first", "Smallest first"]
    assert [row.selected for row in menu.order_rows] == [True, False]


def test_picking_the_order_from_the_sort_menu_flips_it_and_stays_open(app, sort_icon):
    from ui.common.card_menu import selected_color

    sort_icon.open_menu()
    menu = sort_icon.menu
    menu.order_rows[1].dispatch("on_release")

    assert app.sort_descending is False and menu.parent is not None
    assert [row.selected for row in menu.order_rows] == [False, True]
    assert menu.order_rows[1].label.bold and not menu.order_rows[0].label.bold
    assert tuple(menu.order_rows[1].fill_color.rgba) == pytest.approx(selected_color())
    assert tuple(menu.order_rows[0].fill_color.rgba) == pytest.approx((0, 0, 0, 0))

    menu.order_rows[1].dispatch("on_release")           # Already in use: stays as it is #
    assert app.sort_descending is False

    menu.order_rows[0].dispatch("on_release")
    assert app.sort_descending is True and menu.parent is not None


def test_picking_the_sort_already_in_use_keeps_its_order(app, sort_icon):
    app.toggle_sort_order()
    sort_icon.open_menu()
    sort_icon.menu.method_rows[0].dispatch("on_release")

    assert app.sort_by == "date" and app.sort_descending is False


def test_the_sort_menu_closes_on_a_tap_outside_it(app, sort_icon, kivy_window):
    from kivy.tests.common import UnitTestTouch

    sort_icon.open_menu()
    menu = sort_icon.menu
    closed = []
    menu.bind(on_dismiss=lambda inst: closed.append(True))     # It fades out before it's gone #
    assert not menu.collide_point(kivy_window.width - 5, 5)
    touch = UnitTestTouch(kivy_window.width - 5, 5)
    touch.touch_down()
    touch.touch_up()

    assert closed
    assert app.sort_by == "date" and app.sort_descending is True       # Nothing changed #


def test_the_sort_menu_closes_on_the_back_key(app, sort_icon, kivy_window):
    sort_icon.open_menu()
    closed = []
    sort_icon.menu.bind(on_dismiss=lambda inst: closed.append(True))
    kivy_window.dispatch("on_keyboard", 27, 0, None, [])

    assert closed


def test_the_sort_menu_is_as_tall_as_what_is_in_it(app, sort_icon):
    sort_icon.open_menu()
    menu = sort_icon.menu
    menu.card.do_layout()

    assert menu.card.minimum_height == pytest.approx(menu.height, abs=1)


## TOP BAR ##

def _root_widget(app):
    return app.screen_manager


def test_title_is_centered_on_any_width(app):
    title = next(w for w in _root_widget(app).walk() if getattr(w, "text", None) == "Transactions")
    top_bar = title.parent

    for width in (300, 360, 480, 720):
        top_bar.width = width
        top_bar.do_layout()
        assert title.center_x == top_bar.x + width / 2


def test_top_bar_has_menu_button(app):
    from ui.buttons.menu_button import MenuButton

    assert any(isinstance(w, MenuButton) for w in _root_widget(app).walk())


def test_the_menu_button_is_a_rounded_button_like_the_title(app):
    from ui.theme import SEAFOAM, SEAFOAM_BORDER
    from ui.buttons.menu_button import MenuButton
    from ui.buttons.rounded_button import PRESSED_SHADE

    button = next(w for w in _root_widget(app).walk() if isinstance(w, MenuButton))
    assert tuple(button.fill_color) == pytest.approx(SEAFOAM)
    assert tuple(button.border_color) == pytest.approx(SEAFOAM_BORDER)
    assert button.width == button.height == app.title_label.height
    assert button.text == ""

    button.state = "down"
    assert button.fill_instruction.rgba[0] == pytest.approx(SEAFOAM[0] * PRESSED_SHADE)
    button.state = "normal"


## BUDGET SETTINGS ##

def test_budget_defaults_to_calendar_months_without_max(app):
    assert app.budget_settings == {
        "mode": "monthly",
        "start_day": 1,
        "start_weekday": 0,
        "start_on": "day",
        "four_week_start": None,
        "max_per": "week",
        "weekly_max_history": [],
        "long_week_max_history": [],
        "monthly_max_history": [],
        "carry_overs": [],
    }


def test_update_budget_persists_and_reloads(app, tmp_path):
    app.update_budget({"start_day": 15}, 150.0, now=datetime(2026, 10, 22))

    reloaded = build_app(tmp_path)

    assert reloaded.budget_settings == {
        "mode": "monthly",
        "start_day": 15,
        "start_weekday": 0,
        "start_on": "day",
        "four_week_start": None,
        "max_per": "week",
        "weekly_max_history": [{"from": datetime(2026, 10, 15), "amount": 150.0}],
        "long_week_max_history": [],
        "monthly_max_history": [],
        "carry_overs": [],
    }


def test_update_budget_persists_weekly_mode(app, tmp_path):
    app.update_budget({"mode": "weekly", "start_weekday": 6}, 150.0, now=datetime(2026, 10, 29))

    reloaded = build_app(tmp_path)

    assert reloaded.budget_settings["mode"] == "weekly"
    assert reloaded.budget_settings["start_weekday"] == 6
    assert reloaded.budget_settings["weekly_max_history"] == [{"from": datetime(2026, 10, 4), "amount": 150.0}]


def test_update_budget_persists_four_week_months(app, tmp_path):
    # Dec 1 is a Tuesday, so the first 4-week month starts the Sunday before #
    app.update_budget({"start_on": "weekday", "start_weekday": 6}, 150.0, now=datetime(2026, 12, 13))

    reloaded = build_app(tmp_path)

    assert reloaded.budget_settings["start_on"] == "weekday"
    assert reloaded.budget_settings["four_week_start"] == datetime(2026, 11, 29)
    assert reloaded.budget_settings["weekly_max_history"] == [{"from": datetime(2026, 11, 29), "amount": 150.0}]


def test_switching_modes_keeps_the_current_max_for_the_new_period(app):
    from core.budget_periods import weekly_max_for

    app.update_budget({"start_day": 15}, 100.0, now=datetime(2026, 9, 20))
    app.update_budget({"start_day": 15}, 150.0, now=datetime(2026, 10, 22))
    app.update_budget({"mode": "weekly"}, 150.0, now=datetime(2026, 10, 29))

    # October's weeks start Oct 5, before the Oct 15 change, so the max is set again from Oct 5 #
    history = app.budget_settings["weekly_max_history"]
    assert weekly_max_for(datetime(2026, 10, 5), history) == 150.0
    assert weekly_max_for(datetime(2026, 9, 7), history) == 100.0


def test_update_budget_keeps_previous_periods_max(app):
    from core.budget_periods import weekly_max_for

    app.update_budget({"start_day": 15}, 150.0, now=datetime(2026, 9, 20))
    app.update_budget({"start_day": 15}, 200.0, now=datetime(2026, 10, 22))

    history = app.budget_settings["weekly_max_history"]
    assert weekly_max_for(datetime(2026, 9, 15), history) == 150.0
    assert weekly_max_for(datetime(2026, 10, 15), history) == 200.0


def test_build_handles_corrupt_budget_json(tmp_path, kivy_window):
    (tmp_path / "budget.json").write_text("{not valid json")

    instance = build_app(tmp_path)  # should not raise

    assert instance.budget_settings == {
        "mode": "monthly",
        "start_day": 1,
        "start_weekday": 0,
        "start_on": "day",
        "four_week_start": None,
        "max_per": "week",
        "weekly_max_history": [],
        "long_week_max_history": [],
        "monthly_max_history": [],
        "carry_overs": [],
    }


def test_budget_saved_before_weekly_mode_loads_as_monthly(tmp_path, kivy_window):
    (tmp_path / "budget.json").write_text(json.dumps({
        "start_day": 15, "weekly_max_history": [{"from": "2026-10-15 00:00:00", "amount": 150.0}]
    }))

    instance = build_app(tmp_path)

    assert instance.budget_settings["mode"] == "monthly"
    assert instance.budget_settings["start_day"] == 15
    assert instance.budget_settings["weekly_max_history"] == [{"from": datetime(2026, 10, 15), "amount": 150.0}]


## SCREEN NAVIGATION ##

def test_main_page_buttons_read_spending_history_and_add_with_no_budget_button(app):
    texts = [getattr(w, "text", None) for w in _root_widget(app).walk()]

    assert "Statistics" in texts and "Add" in texts
    assert "Budget" not in texts and "View\nHistory" not in texts


def test_main_page_buttons_stay_clear_of_the_screens_rounded_corners(app):
    from kivy.metrics import dp

    labels = {"Statistics", "Add"}
    buttons = [w for w in _root_widget(app).walk() if getattr(w, "text", None) in labels]
    assert len(buttons) == 2

    page = buttons[0].parent.parent
    page.size = (dp(411), dp(700))   # As wide as a Pixel 9's screen #
    page.do_layout()
    for cluster in {button.parent for button in buttons}:
        cluster.do_layout()

    for button in buttons:
        assert page.x + dp(10) <= button.x and button.right <= page.right - dp(10)
        assert button.y >= page.y + dp(10)


def test_spending_history_button_opens_history_screen(app, kivy_window):
    from ui.history.spending_popup import SpendingPopup

    btn_history = next(w for w in _root_widget(app).walk() if getattr(w, "text", None) == "Statistics")

    btn_history.dispatch("on_release")      # Opens a popup to choose from first #
    popup = next(w for w in kivy_window.children if isinstance(w, SpendingPopup))
    popup.history_btn.dispatch("on_release")

    assert app.screen_manager.current == "history"
    assert len(app.history_screen.carousel.slides) >= 1


def test_back_key_leaves_history_but_not_main(app):
    app.open_history()

    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "main"
    assert app.on_back_key(None, 27) is False


def test_tapping_history_week_opens_its_transactions(app):
    week_start = current_page(app).start
    app.saved_amounts = [make_entry(7.0, week_start + timedelta(hours=1))]
    app.open_history()

    page = app.history_screen.carousel.current_slide
    tapped = app.week_carousel.index
    page.week_rows[tapped].dispatch("on_release")

    assert app.screen_manager.current == "week"
    shown = app.week_screen.carousel.current_slide
    assert shown.start == week_start
    assert [row["amount_text"] for row in shown.rv.data] == ["$7.00"]


def test_back_from_week_returns_to_its_history_period(app):
    app.saved_amounts = [make_entry(3.0, datetime(2026, 1, 20))]
    app.open_history()
    oldest = app.history_screen.carousel.slides[0].period
    app.open_week(oldest["start"], oldest["end"], 2)

    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "history"
    assert app.history_screen.carousel.current_slide.period["start"] == oldest["start"]

    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "main"


## WEEK PAGES ##

def test_every_swipeable_screen_shares_the_same_swipe_settings(app):
    from kivy.metrics import dp
    from ui.common.page_carousel import SWIPE_MIN_MOVE, SWIPE_TIMEOUT

    carousels = [app.week_carousel, app.week_screen.carousel, app.history_screen.carousel]

    for carousel in carousels:
        assert carousel.min_move == SWIPE_MIN_MOVE
        assert carousel.scroll_timeout == SWIPE_TIMEOUT
        assert carousel.scroll_distance == dp(20)
        assert carousel.ignore_perpendicular_swipes is True
        assert carousel.direction == "right"


def test_a_shorter_swipe_now_turns_the_week(app, monkeypatch):
    import ui.common.page_carousel as carousel_module

    # Records where each swipe would settle instead of animating there #
    targets = []

    class RecordingAnimation:
        def __init__(self, **kwargs):
            targets.append(kwargs["_offset"])

        def bind(self, **kwargs):
            pass

        def cancel_all(self, *args):
            pass

        def start(self, widget):
            pass

    monkeypatch.setattr(carousel_module, "Animation", RecordingAnimation)
    carousel = app.week_carousel
    carousel.width = 360
    carousel.index = 1

    carousel._start_animation(offset=-0.15 * 360)   # 15% of the width; Kivy's default needed 20% #
    carousel._start_animation(offset=-0.10 * 360)   # Still too short, so it snaps back #

    assert targets == [-360, 0]


def test_main_page_shows_the_current_periods_four_weeks_on_this_week(app):
    now = datetime.now()
    pages = app.week_carousel.slides

    assert len(pages) == 4
    assert pages[0].start == app.week_carousel.period[0]
    assert pages[-1].end == app.week_carousel.period[1]
    assert current_page(app).start <= now < current_page(app).end
    assert current_page(app).title_label.text.startswith("This Week · ")


def test_each_week_page_lists_only_its_own_transactions(app):
    first, second = app.week_carousel.slides[:2]
    app.saved_amounts = [
        make_entry(1.0, first.start),
        make_entry(2.0, second.start),
        make_entry(3.0, second.end - timedelta(minutes=1)),
    ]
    app.update_display()

    assert [row["amount_text"] for row in first.rv.data] == ["$1.00"]
    assert [row["amount_text"] for row in second.rv.data] == ["$3.00", "$2.00"]


def test_upcoming_week_message(app):
    last = app.week_carousel.slides[-1]
    last.refresh(app, last.start - timedelta(days=1))

    assert last.rv.data == []
    assert last.empty_label.text == "Week hasn't started."
    assert last.title_label.text.startswith("Week 4 · ")


def test_info_panel_follows_the_week_being_viewed(app):
    first = app.week_carousel.slides[0]
    app.saved_amounts = [make_entry(40.0, first.start), make_entry(2.0, first.start)]
    app.update_budget({}, 30.0)

    app.week_carousel.index = 0

    assert app.spent_label.text == "Spent: $42.00"
    assert app.trans_label.text == "Transactions: 2"
    assert app.left_label.text == "Over by:\n$12.00\nLeft this month:\n$78.00"

    app.week_carousel.index = 3

    assert app.spent_label.text == "Spent: $0.00"
    assert app.left_label.text == "Left:\n$30.00\nLeft this month:\n$78.00"


@pytest.fixture
def opened_add_popups(monkeypatch):
    import main

    opened = []
    stub = type("Stub", (), {"open": lambda self: None})
    monkeypatch.setattr(main, "AddTransactionPopup", lambda app, day=None: opened.append(day) or stub())
    return opened


def test_add_on_current_week_leaves_date_blank(app, opened_add_popups):
    current = app.week_carousel.index

    app.open_transaction_window(None)

    assert opened_add_popups == [None]
    assert app.week_carousel.index == current


def test_add_on_past_week_prefills_its_first_day_and_stays_there(app, opened_add_popups):
    app.week_carousel.show_period(datetime(2026, 1, 1), datetime(2026, 2, 1))
    app.week_carousel.index = 2

    app.open_transaction_window(None)

    assert opened_add_popups == [datetime(2026, 1, 15).date()]
    assert app.week_carousel.index == 2


def test_saving_a_transaction_shows_the_week_it_landed_in(app):
    from ui.transactions.add_transaction_popup import AddTransactionPopup

    first = app.week_carousel.slides[0]
    app.week_carousel.index = 3

    popup = AddTransactionPopup(app, day=first.start.date())
    popup.amount_input_box.text = "8"
    popup.save()

    assert app.week_carousel.index == 0
    assert [row["amount_text"] for row in first.rv.data] == ["$8.00"]


def test_changing_start_day_rebuilds_week_pages(app):
    app.update_budget({"start_day": 15}, None)

    assert app.week_carousel.period[0].day == 15
    assert len(app.week_carousel.slides) == 4


def test_switching_to_weekly_rebuilds_week_pages_as_seven_day_weeks(app):
    now = datetime.now()
    app.update_budget({"mode": "weekly", "start_weekday": 2}, None)
    pages = app.week_carousel.slides

    assert len(pages) in (4, 5)
    assert all((page.end - page.start).days == 7 for page in pages)
    assert all(page.start.weekday() == 2 for page in pages)
    assert pages[0].start.day <= 7          # Starts on the month's first Wednesday #
    assert current_page(app).start <= now < current_page(app).end


def test_week_arrows_hide_only_at_the_ends_of_a_five_week_period(app):
    app.week_carousel.show_period(datetime(2026, 11, 2), datetime(2026, 12, 7))
    pages = app.week_carousel.slides

    assert len(pages) == 5
    assert [page.prev_btn.disabled for page in pages] == [True, False, False, False, False]
    assert [page.next_btn.disabled for page in pages] == [False, False, False, False, True]


def test_update_budget_persists_long_week_max(app, tmp_path):
    app.update_budget({"start_day": 1}, 150.0, 200.0, now=datetime(2026, 10, 22))

    reloaded = build_app(tmp_path)

    assert reloaded.budget_settings["long_week_max_history"] == [{"from": datetime(2026, 10, 1), "amount": 200.0}]


## CARRY-OVER ##

@pytest.fixture
def opened_carry_over_popups(monkeypatch):
    import main

    opened = []

    class StubPopup:
        def __init__(self, app, span, current, mode):
            opened.append((span, current, mode))
            self.on_dismiss = None

        def bind(self, on_dismiss):
            self.on_dismiss = on_dismiss

        def open(self):
            pass

        def dismiss(self):
            self.on_dismiss(self)

    monkeypatch.setattr(main, "CarryOverPopup", StubPopup)
    return opened


def _spend_last_week(app, amount):
    # Weekly mode with a $100 max, and `amount` spent in the week before the current one #
    app.update_budget({"mode": "weekly"}, 100.0)
    last_start = current_page(app).start - timedelta(weeks=1)
    app.saved_amounts = [make_entry(amount, last_start + timedelta(days=1))]
    app.update_display()
    return last_start


def _week(app, start):
    from core.budget_periods import week_summary

    return week_summary(app.history_periods(datetime.now(), since=start), start)


def test_check_carry_over_asks_about_last_week_once(app, opened_carry_over_popups):
    last_start = _spend_last_week(app, 60.0)

    app.check_carry_over()
    app.check_carry_over()  # Already showing #

    assert len(opened_carry_over_popups) == 1
    span, current, mode = opened_carry_over_popups[0]
    assert span["start"] == last_start
    assert span["carry_over"]["amount"] == 40.0
    assert current["start"] == current_page(app).start
    assert mode == "weekly"

    app.set_carry_over(span, False)
    app.carry_over_popup.dismiss()
    app.check_carry_over()

    assert len(opened_carry_over_popups) == 1


def test_check_carry_over_offers_to_subtract_last_weeks_overspend(app, opened_carry_over_popups):
    _spend_last_week(app, 130.0)

    app.check_carry_over()

    span, current, mode = opened_carry_over_popups[0]
    assert span["carry_over"] == {"amount": -30.0, "over": True, "carried": False, "answered": False}


def test_check_carry_over_does_nothing_when_last_week_was_on_budget(app, opened_carry_over_popups):
    _spend_last_week(app, 100.0)

    app.check_carry_over()

    assert opened_carry_over_popups == []
    assert app.carry_over_popup is None


def test_adding_carry_over_raises_this_weeks_budget_and_persists(app, tmp_path):
    last_start = _spend_last_week(app, 60.0)
    app.set_carry_over(_week(app, last_start), True)

    assert app.left_label.text == "Left:\n$140.00\n($40.00 added)"

    reloaded = build_app(tmp_path)

    assert reloaded.budget_settings["carry_overs"] == [
        {"mode": "weekly", "start": last_start, "end": last_start + timedelta(weeks=1), "over": False, "carried": True}
    ]


def test_subtracting_an_overspend_lowers_this_weeks_budget(app):
    last_start = _spend_last_week(app, 130.0)
    app.set_carry_over(_week(app, last_start), True)

    assert app.left_label.text == "Left:\n$70.00\n($30.00 subtracted)"


def test_info_panel_leaves_out_transactions_not_in_the_budget(app):
    app.update_budget({"mode": "weekly"}, 100.0)
    now = datetime.now()
    app.saved_amounts = [make_entry(30.0, now), {**make_entry(500.0, now), "in_budget": False}]
    app.update_display()

    assert app.spent_label.text == "Spent: $30.00"
    assert app.left_label.text == "Left:\n$70.00"
    assert app.trans_label.text == "Transactions: 1"
    assert len(current_page(app).rv.data) == 2       # Still listed #


def test_refunding_last_weeks_purchase_lowers_what_was_subtracted_from_this_week(app):
    from ui.transactions.refund_popup import RefundPopup

    last_start = _spend_last_week(app, 180.0)
    app.set_carry_over(_week(app, last_start), True)
    assert app.left_label.text == "Left:\n$20.00\n($80.00 subtracted)"

    popup = RefundPopup(app, 0)
    popup.amount_input_box.text = "70"
    popup.add_refund()

    # The refund counts in last week, which now went $10 over instead of $80 #
    assert app.saved_amounts[1]["timestamp"] == app.saved_amounts[0]["timestamp"]
    assert app.left_label.text == "Left:\n$90.00\n($10.00 subtracted)"
    assert app.spent_label.text == "Spent: $0.00"


def test_switching_modes_hides_carry_overs_until_switching_back(app):
    last_start = _spend_last_week(app, 60.0)
    app.set_carry_over(_week(app, last_start), True)

    app.update_budget({"mode": "monthly"}, 100.0)

    assert "added" not in app.left_label.text

    app.update_budget({"mode": "weekly"}, 100.0)

    assert app.left_label.text == "Left:\n$140.00\n($40.00 added)"
    assert len(app.budget_settings["carry_overs"]) == 1


def test_set_carry_over_redraws_history_on_the_same_page(app):
    last_start = _spend_last_week(app, 60.0)
    app.open_history()
    shown = app.history_screen.carousel.current_slide.period["start"]

    app.set_carry_over(_week(app, last_start), True)

    assert app.screen_manager.current == "history"
    assert app.history_screen.carousel.current_slide.period["start"] == shown
    rows = [row for page in app.history_screen.carousel.slides for row in page.week_rows]
    last_week = next(row for row in rows if row.week["start"] == last_start)
    assert last_week.carry_btn.text == "Added to next week"


def test_week_screen_is_titled_by_month_in_weekly_mode(app):
    app.update_budget({"mode": "weekly"}, None)
    app.open_week(datetime(2026, 11, 2), datetime(2026, 12, 7), 4)

    assert app.week_screen.title_label.text == "November 2026"
    assert len(app.week_screen.carousel.slides) == 5
    assert app.week_screen.carousel.index == 4


## INFO PANEL TEXT (PURE) ##

def _summary(spent=0.0, left=None, carried_in=0, count=0):
    return {"spent": spent, "left": left, "carried_in": carried_in, "count": count}


@pytest.mark.parametrize("week, expected", [
    (_summary(), ("Spent: $0.00", "No weekly max set", "Transactions: 0")),
    (_summary(12.5, 87.5, count=2), ("Spent: $12.50", "Left:\n$87.50", "Transactions: 2")),
    (_summary(112.0, -12.0, count=3), ("Spent: $112.00", "Over by:\n$12.00", "Transactions: 3")),
    (_summary(10.0, 130.0, carried_in=40.0, count=1), ("Spent: $10.00", "Left:\n$130.00\n($40.00 added)", "Transactions: 1")),
    (_summary(10.0, 60.0, carried_in=-30.0, count=1), ("Spent: $10.00", "Left:\n$60.00\n($30.00 subtracted)", "Transactions: 1")),
])
def test_info_panel_text(week, expected):
    from ui.main_page import info_panel_text

    assert info_panel_text(week) == expected


def test_spent_and_transactions_rise_and_lower_with_the_text_between_them(shown):
    from ui.main_page import INFO_GAP

    app = shown
    spent, left, trans = app.spent_label, app.left_label, app.trans_label
    panel = left.parent.parent

    def laid_out(text):
        # The labels wrap at their width, which they only get once the panel is laid out, so this waits for that #
        app.left_label.text = text
        for _ in range(10):
            Clock.tick()
        return spent.y - trans.top             # Room between Spent and Transactions #

    one_line = laid_out("No weekly max set")
    five_lines = laid_out("Over by:\n$12.00\nOver this month by:\n$78.00\n($5.00 added)")
    nothing = laid_out("")

    assert nothing == pytest.approx(0, abs=1)                       # All Budgets: right together #
    assert one_line < five_lines
    assert five_lines - one_line == pytest.approx(4 * (one_line - 2 * INFO_GAP), abs=4)    # Four more lines #

    for text in ("No weekly max set", "Left:\n$30.00\nLeft this month:\n$78.00"):
        laid_out(text)
        assert spent.y == pytest.approx(left.top, abs=1) and trans.top == pytest.approx(left.y, abs=1)
        assert left.height == pytest.approx(left.texture_size[1] + 2 * INFO_GAP, abs=1)
        assert spent.height == pytest.approx(spent.texture_size[1], abs=1)
        assert (spent.top + trans.y) / 2 == pytest.approx(panel.center_y, abs=1)     # Centered as one block #
        assert spent.top <= panel.top and trans.y >= panel.y


## MULTIPLE BUDGETS ##

@pytest.fixture
def opened_name_popups(monkeypatch):
    import main

    opened = []

    class StubPopup:
        def __init__(self, app, on_save, title, name="", message=None, auto_dismiss=True):
            self.on_save, self.title, self.name, self.auto_dismiss = on_save, title, name, auto_dismiss
            self.on_dismiss = None
            opened.append(self)

        def bind(self, on_dismiss):
            self.on_dismiss = on_dismiss

        def open(self):
            pass

        def dismiss(self):
            self.on_dismiss(self)

    monkeypatch.setattr(main, "BudgetNamePopup", StubPopup)
    return opened


def _build(tmp_path):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def test_opening_with_a_budget_set_before_there_could_be_more_asks_to_name_it(tmp_path, kivy_window, opened_name_popups, opened_carry_over_popups):
    (tmp_path / "budget.json").write_text(json.dumps({"weekly_max_history": [{"from": "2020-01-01 00:00:00", "amount": 100.0}]}))
    instance = _build(tmp_path)

    instance.on_start()

    assert len(opened_name_popups) == 1
    prompt = opened_name_popups[0]
    assert prompt.title == "Name Your Budget"
    assert prompt.name == "Budget"
    assert prompt.auto_dismiss is False


def test_naming_the_budget_saves_its_name_and_stops_asking(tmp_path, kivy_window, opened_name_popups, opened_carry_over_popups):
    (tmp_path / "budget.json").write_text(json.dumps({"weekly_max_history": [{"from": "2020-01-01 00:00:00", "amount": 100.0}]}))
    (tmp_path / "transactions.json").write_text(json.dumps([{"amount": 5.0, "timestamp": "2026-10-01 12:00:00"}]))
    instance = _build(tmp_path)
    instance.on_start()

    assert opened_name_popups[0].on_save("Groceries") is None
    opened_name_popups[0].dismiss()

    assert instance.current_budget == "Groceries"
    assert instance.budget_settings["weekly_max_history"] == [{"from": datetime(2020, 1, 1), "amount": 100.0}]

    reloaded = _build(tmp_path)
    reloaded.on_start()
    assert len(opened_name_popups) == 1
    assert [budget["name"] for budget in reloaded.budgets] == ["Groceries"]
    assert reloaded.budget_transactions() == reloaded.saved_amounts


def test_carry_over_waits_until_the_budget_is_named(tmp_path, kivy_window, opened_name_popups, opened_carry_over_popups):
    (tmp_path / "budget.json").write_text(json.dumps({"mode": "weekly"}))
    instance = _build(tmp_path)
    _spend_last_week(instance, 60.0)

    instance.on_start()
    instance.check_carry_over()     # As on resume #
    assert opened_carry_over_popups == []

    opened_name_popups[0].on_save("Budget")
    opened_name_popups[0].dismiss()
    assert len(opened_carry_over_popups) == 1


def test_a_new_install_does_not_ask_to_name_its_budget(tmp_path, kivy_window, opened_name_popups, opened_carry_over_popups):
    instance = _build(tmp_path)
    instance.on_start()

    assert opened_name_popups == []
    assert instance.budget_needs_name is False


def test_title_reads_transactions_with_one_budget_and_the_budget_name_with_more(app):
    assert app.title_label.text == "Transactions"

    app.create_budget("Trip")
    assert app.title_label.text == "Trip"

    app.switch_budget("Budget")
    assert app.title_label.text == "Budget"


def test_a_new_budget_starts_empty_with_default_settings_and_is_shown(app, tmp_path):
    app.update_budget({}, 100.0)
    app.saved_amounts = [make_entry(5.0, datetime.now())]
    app.update_display()

    assert app.create_budget("Trip") is None

    assert app.current_budget == "Trip"
    assert app.budget_settings["weekly_max_history"] == []
    assert current_page(app).rv.data == []
    assert app.left_label.text == "No weekly max set"

    app.switch_budget("Budget")
    assert len(current_page(app).rv.data) == 1
    assert app.budget_settings["weekly_max_history"][0]["amount"] == 100.0

    reloaded = _build(tmp_path)
    assert [budget["name"] for budget in reloaded.budgets] == ["Budget", "Trip"]
    assert reloaded.current_budget == "Budget"


def test_a_new_budget_needs_a_name_not_already_used(app):
    assert app.create_budget("") == "Please enter a budget name."
    assert app.create_budget("budget") == "There's already a\nbudget named Budget."
    assert len(app.budgets) == 1


def test_each_budget_keeps_its_own_weekly_max_and_spending(app):
    now = datetime.now()
    app.update_budget({}, 100.0)
    app.saved_amounts = [make_entry(30.0, now)]
    app.create_budget("Trip")
    app.update_budget({}, 50.0)
    app.saved_amounts = app.saved_amounts + [{**make_entry(20.0, now), "budget": "Trip"}]
    app.update_display()

    assert app.spent_label.text == "Spent: $20.00"
    assert app.left_label.text == "Left:\n$30.00\nLeft this month:\n$180.00"

    app.switch_budget("Budget")
    assert app.spent_label.text == "Spent: $30.00"
    assert app.left_label.text == "Left:\n$70.00\nLeft this month:\n$370.00"


def test_renaming_a_budget_renames_it_in_its_transactions(app, tmp_path):
    now = datetime.now()
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]

    assert app.rename_budget("Trip", "Vacation") is None
    assert app.rename_budget("Vacation", "budget") == "There's already a\nbudget named Budget."

    assert app.current_budget == "Vacation"
    assert app.title_label.text == "Vacation"
    assert [entry.get("budget") for entry in app.saved_amounts] == [None, "Vacation"]
    assert [entry["amount"] for entry in app.budget_transactions()] == [7.0]

    reloaded = _build(tmp_path)
    assert [budget["name"] for budget in reloaded.budgets] == ["Budget", "Vacation"]


def test_carry_overs_are_asked_about_per_budget(app, opened_carry_over_popups):
    _spend_last_week(app, 60.0)
    app.create_budget("Trip")

    assert opened_carry_over_popups == []     # Trip has nothing to carry over #

    app.switch_budget("Budget")
    assert len(opened_carry_over_popups) == 1


## THE BUDGET FIELD OF A TRANSACTION ##

def test_add_popup_saves_new_transactions_in_the_budget_shown(app):
    from ui.transactions.add_transaction_popup import AddTransactionPopup

    popup = AddTransactionPopup(app)
    assert popup.budget_btn is None     # Only one budget, nothing to pick #
    popup.amount_input_box.text = "4"
    popup.save()

    assert app.saved_amounts[0]["budget"] == "Budget"


def test_add_popup_can_put_a_transaction_in_another_budget(app):
    from ui.transactions.add_transaction_popup import AddTransactionPopup

    app.create_budget("Trip")
    popup = AddTransactionPopup(app)
    assert popup.budget_btn.text == "Budget: Trip"

    popup.budget_btn.set_budget("Budget")
    popup.amount_input_box.text = "4"
    popup.save()

    assert app.saved_amounts[0]["budget"] == "Budget"
    assert current_page(app).rv.data == []      # Still showing Trip #


def test_edit_popup_moves_a_transaction_to_another_budget(app):
    from ui.transactions.edit_transaction_popup import EditTransactionPopup

    app.saved_amounts = [make_entry(5.0, datetime.now())]
    app.create_budget("Trip")
    app.switch_budget("Budget")

    popup = EditTransactionPopup(app, 0)
    assert popup.budget_btn.text == "Budget: Budget"     # Older transactions belong to the first budget #

    popup.budget_btn.set_budget("Trip")
    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert app.saved_amounts[0]["budget"] == "Trip"
    assert current_page(app).rv.data == []
    app.switch_budget("Trip")
    assert len(current_page(app).rv.data) == 1


## MONTHLY MAX ##

def test_update_budget_saves_a_monthly_max_and_leaves_it_when_not_given(app, tmp_path):
    app.update_budget({"start_day": 15, "max_per": "month"}, 150.0, monthly_max=600.0, now=datetime(2026, 10, 22))
    app.update_budget({"max_per": "week"}, 175.0, now=datetime(2026, 10, 22))

    reloaded = _build(tmp_path)
    assert reloaded.budget_settings["max_per"] == "week"
    assert reloaded.budget_settings["monthly_max_history"] == [{"from": datetime(2026, 10, 15), "amount": 600.0}]
    assert reloaded.budget_settings["weekly_max_history"] == [{"from": datetime(2026, 10, 15), "amount": 175.0}]


def test_info_panel_shows_whats_left_of_the_month_with_a_monthly_max(app):
    app.update_budget({"max_per": "month"}, None, monthly_max=500.0)
    app.saved_amounts = [make_entry(120.0, current_page(app).start)]
    app.update_display()

    assert app.spent_label.text == "Spent: $120.00"
    assert app.left_label.text == "Left this month:\n$380.00"


@pytest.mark.parametrize("week, expected", [
    ({**_summary(), "month_budget": None, "month_left": None}, "No monthly max set"),
    ({**_summary(10.0, 380.0), "month_budget": 500.0, "month_left": 380.0}, "Left this month:\n$380.00"),
    ({**_summary(10.0, -20.0), "month_budget": 500.0, "month_left": -20.0}, "Month over by:\n$20.00"),
    # The month's figure, not the week's, so it's the same in every week of the month #
    ({**_summary(0.0, 200.0), "month_budget": 500.0, "month_left": -20.0}, "Month over by:\n$20.00"),
])
def test_info_panel_text_with_a_monthly_max(week, expected):
    from ui.main_page import info_panel_text

    assert info_panel_text(week)[1] == expected


## THE MONTH'S LEFT OR OVER IN EVERY WEEK (MONTHLY MODE) ##

@pytest.mark.parametrize("week, expected", [
    ({**_summary(10.0, 20.0), "month_left": -15.0}, "Left:\n$20.00\nMonth over by:\n$15.00"),
    ({**_summary(50.0, -20.0), "month_left": 60.0}, "Over by:\n$20.00\nLeft this month:\n$60.00"),
    ({**_summary(10.0, 20.0, carried_in=5.0), "month_left": 45.0}, "Left:\n$20.00\nLeft this month:\n$45.00\n($5.00 added)"),
    ({**_summary(), "month_left": None}, "No weekly max set"),
])
def test_info_panel_text_adds_the_months_left_or_over_under_the_weeks(week, expected):
    from ui.main_page import info_panel_text

    assert info_panel_text(week)[1] == expected


def test_month_over_by_is_the_same_in_every_week_of_the_month(app):
    app.update_budget({}, 30.0)
    first = app.week_carousel.slides[0]
    app.saved_amounts = [make_entry(150.0, first.start)]
    app.update_display()

    texts = []
    for index in range(len(app.week_carousel.slides)):
        app.week_carousel.index = index
        texts.append("\n".join(app.left_label.text.split("\n")[2:]))     # Under the week's own two lines #

    assert texts == ["Month over by:\n$30.00"] * len(texts)


def test_month_over_by_is_the_same_in_every_week_with_a_monthly_max(app):
    app.update_budget({"max_per": "month"}, None, monthly_max=100.0)
    first = app.week_carousel.slides[0]
    app.saved_amounts = [make_entry(130.0, first.start)]
    app.update_display()

    texts = []
    for index in range(len(app.week_carousel.slides)):
        app.week_carousel.index = index
        texts.append(app.left_label.text)

    assert texts == ["Month over by:\n$30.00"] * len(texts)


def test_weekly_mode_shows_only_the_weeks_own_left(app):
    app.update_budget({"mode": "weekly"}, 30.0)
    app.saved_amounts = [make_entry(40.0, current_page(app).start)]
    app.update_display()

    assert app.left_label.text == "Over by:\n$10.00"


## BUDGET MENU (TAP THE TITLE TO SWITCH BUDGETS) ##

@pytest.fixture
def shown(app, kivy_window):
    # The menu opens under the title, which needs to be on screen #
    root = app.screen_manager.parent
    kivy_window.add_widget(root)
    yield app
    for widget in list(kivy_window.children):
        kivy_window.remove_widget(widget)

def _menu_options(app):
    # The budgets' rows, under All Budgets #
    return app.title_label.menu.rows


def test_tapping_the_title_lists_every_budget_with_its_color_and_the_one_shown_checked(shown):
    from ui.budget.budget_menu import ColorDot
    from ui.common.card_menu import selected_color

    app = shown
    app.create_budget("Trip", [0.3, 0.6, 0.9, 1])
    app.create_budget("Gifts")
    app.switch_budget("Trip")

    app.title_label.dispatch("on_release")

    rows = _menu_options(app)
    assert [row.label.text for row in rows] == ["Budget", "Gifts", "Trip"]     # A-Z #
    assert isinstance(rows[2].icon, ColorDot) and rows[2].icon.color == [0.3, 0.6, 0.9, 1]
    assert rows[1].icon.color is None                                           # No color: an empty ring #
    assert rows[2].selected and rows[2].label.bold and rows[2].check.opacity == 1
    assert tuple(rows[2].fill_color.rgba) == pytest.approx(selected_color())
    assert not rows[0].selected and rows[0].check.opacity == 0
    assert app.title_label.menu.parent is not None
    app.title_label.menu.dismiss(animation=False)


def test_picking_a_budget_from_the_menu_switches_to_it(shown):
    app = shown
    app.update_budget({}, 100.0)
    app.saved_amounts = [make_entry(5.0, datetime.now())]
    app.create_budget("Trip")

    app.title_label.open_menu()
    _menu_options(app)[0].dispatch("on_release")

    assert app.current_budget == "Budget"
    assert app.title_label.text == "Budget"
    assert len(current_page(app).rv.data) == 1


def test_the_budget_menu_scrolls_once_there_are_many_budgets_without_sliding_past_its_ends(shown):
    from kivy.effects.scroll import ScrollEffect
    from ui.budget.budget_menu import ROW_HEIGHT, VISIBLE_ROWS

    app = shown
    for number in range(1, 10):
        app.create_budget(f"Budget {number}")

    app.title_label.open_menu()
    menu = app.title_label.menu

    assert len(_menu_options(app)) == 10
    assert menu.scroll.height < len(_menu_options(app)) * ROW_HEIGHT
    assert menu.scroll.height == pytest.approx(VISIBLE_ROWS * ROW_HEIGHT, abs=ROW_HEIGHT / 2)
    assert menu.scroll.effect_cls is ScrollEffect       # Stops at the ends instead of bouncing past them #
    assert menu.all_row.parent is menu.card             # Pinned above the list, not scrolled with it #
    menu.dismiss(animation=False)


def test_the_budget_menu_opens_with_the_budget_shown_in_view(shown):
    app = shown
    for number in range(1, 10):
        app.create_budget(f"Budget {number}", show=False)

    app.title_label.open_menu()
    assert app.title_label.menu.scroll.scroll_y == 1        # The first budget is shown, so it's at the top #
    app.title_label.menu.dismiss(animation=False)
    app.title_label.menu._real_remove_widget()

    app.switch_budget("Budget 9")
    app.title_label.open_menu()
    assert app.title_label.menu.scroll.scroll_y < 1
    app.title_label.menu.dismiss(animation=False)


def test_the_budget_menu_sits_under_the_title(shown):
    app = shown
    for _ in range(5):
        Clock.tick()
    app.title_label.open_menu()
    menu = app.title_label.menu
    title = app.title_label

    assert menu.top <= title.to_window(title.x, title.y)[1]
    assert menu.center_x == pytest.approx(title.to_window(title.center_x, title.y)[0], abs=1)
    menu.dismiss(animation=False)


def test_the_budget_menu_is_rebuilt_with_renamed_and_new_budgets(shown):
    app = shown
    app.title_label.open_menu()
    assert [row.label.text for row in _menu_options(app)] == ["Budget"]
    app.title_label.menu.dismiss(animation=False)

    app.rename_budget("Budget", "Home")
    app.create_budget("Trip")
    app.title_label.open_menu()

    assert [row.label.text for row in _menu_options(app)] == ["Home", "Trip"]
    app.title_label.menu.dismiss(animation=False)


def test_tapping_the_title_while_its_menu_is_still_closing_does_nothing(shown):
    app = shown
    app.title_label.open_menu()
    menu = app.title_label.menu
    menu.dismiss()      # Fades out, then leaves the screen #
    all_row = menu.all_row

    app.title_label.open_menu()

    assert menu.all_row is all_row      # Filled again whenever it opens #


def test_the_title_is_a_rounded_button_the_top_bars_color_with_a_darker_border(app):
    from ui.theme import SEAFOAM, SEAFOAM_BORDER
    from ui.buttons.rounded_button import RoundedButton

    title = app.title_label
    assert isinstance(title, RoundedButton)
    assert tuple(title.fill_instruction.rgba) == pytest.approx(SEAFOAM)
    assert tuple(title.border_instruction.rgba) == pytest.approx(SEAFOAM_BORDER)
    assert all(border < fill for border, fill in zip(SEAFOAM_BORDER[:3], SEAFOAM[:3]))


def test_the_title_darkens_while_pressed(app):
    from ui.theme import SEAFOAM, SEAFOAM_BORDER
    from ui.buttons.rounded_button import PRESSED_SHADE

    title = app.title_label
    title.state = "down"
    assert tuple(title.fill_instruction.rgba[:3]) == pytest.approx(tuple(c * PRESSED_SHADE for c in SEAFOAM[:3]))
    assert tuple(title.border_instruction.rgba[:3]) == pytest.approx(tuple(c * PRESSED_SHADE for c in SEAFOAM_BORDER[:3]))

    title.state = "normal"
    assert tuple(title.fill_instruction.rgba) == pytest.approx(SEAFOAM)


def test_the_title_hugs_its_name_and_cuts_long_names_short(app):
    from ui.budget.budget_menu import TITLE_MAX_WIDTH

    title = app.title_label
    title.text = "Gifts"
    short = title.width
    title.text = "Weekend Trip"
    assert title.width > short

    title.text = "A Budget With A Name Far Too Long To Fit Up Here"
    assert title.width == TITLE_MAX_WIDTH
    assert title.shorten is True and title.text_size[0] == title.width       # Its padding leaves room for the chevron #
    assert title.padding[2] > title.padding[0]


def test_the_title_chevron_sits_right_of_the_name_on_its_middle_line(app):
    title = app.title_label
    title.text = "Weekend Trip"
    title.pos = (100, 200)
    title.size = (title.width, 40)

    xs, ys = title.chevron.points[0::2], title.chevron.points[1::2]
    assert min(xs) > title.right - title.padding[2]     # Past the name #
    assert max(xs) < title.right
    assert sum(ys) / 3 == pytest.approx(220, abs=3)


def test_the_title_is_centered_in_the_top_bar(shown):
    app = shown
    for _ in range(5):
        Clock.tick()
    title = app.title_label
    bar = title.parent

    assert title.center_x == pytest.approx(bar.center_x, abs=1)
    assert title.center_y == pytest.approx(bar.center_y, abs=1)
    assert title.height < bar.height


## BUDGET LIST (THE BUDGET BUTTON; THE SAME LIST AS RETAILERS, BRANDS AND PAYMENT METHODS) ##

@pytest.fixture
def opened(monkeypatch):
    # Popups opened, by class, without putting them on screen #
    from ui.budget.budget_list_popup import BudgetListPopup
    from ui.budget.budget_popup import BudgetPopup
    from ui.common.confirm_popup import ConfirmPopup
    from ui.identifiers.category_edit_popup import CategoryEditPopup

    shown = []
    for cls in (BudgetListPopup, BudgetPopup, CategoryEditPopup, ConfirmPopup):
        monkeypatch.setattr(cls, "open", lambda self: shown.append(self))
    return shown


def test_budgets_in_the_app_menu_opens_the_budget_list(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup
    from ui.buttons.menu_button import MenuButton

    app.create_budget("Trip")
    menu_btn = next(w for w in _root_widget(app).walk() if isinstance(w, MenuButton))
    menu_btn.open_menu()
    menu_btn.menu.budgets_row.dispatch("on_release")

    popup = opened[-1]
    assert isinstance(popup, BudgetListPopup)
    assert popup.title == "Manage Budgets"
    assert listed(popup) == ["Budget", "Trip"]
    assert popup.new_btn.text == "New Budget"
    assert popup.clear_btn is None


def test_budget_list_searches_like_the_other_lists(app):
    from ui.budget.budget_list_popup import BudgetListPopup

    for name in ("Trip", "Groceries", "Gifts"):
        app.create_budget(name, show=False)
    popup = BudgetListPopup(app)

    assert listed(popup) == ["Budget", "Gifts", "Groceries", "Trip"]
    popup.search_input.text = "g"
    assert listed(popup) == ["Budget", "Gifts", "Groceries"]
    popup.search_input.text = "zzz"
    assert list_hints(popup) == ["No matches"]


def test_new_budget_starts_with_the_search_and_stays_in_the_list(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    popup = BudgetListPopup(app)
    popup.search_input.text = "Trip"
    popup.new_btn.dispatch("on_release")

    edit = opened[-1]
    assert edit.title == "New Budget"
    assert edit.name_input.text == "Trip"
    edit.colors.select_color((0.3, 0.6, 0.9, 1))
    edit.save_budget()

    assert [budget["name"] for budget in app.budgets] == ["Budget", "Trip"]
    assert app.budgets[1]["color"] == [0.3, 0.6, 0.9, 1]
    assert app.budgets[1]["settings"]["weekly_max_history"] == []
    assert app.current_budget == "Budget"         # Adding doesn't switch #
    assert popup.search_input.text == ""
    assert listed(popup) == ["Budget", "Trip"]


def test_a_new_budget_needs_a_name_not_already_used_in_its_popup(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    errors = []
    app.show_error = errors.append
    edit = BudgetListPopup(app)._open_add_popup()
    edit.name_input.text = "budget"
    edit.save_budget()
    edit.name_input.text = "  "
    edit.save_budget()

    assert errors == ["There's already a\nbudget named Budget.", "Please enter a budget name."]
    assert [budget["name"] for budget in app.budgets] == ["Budget"]


def test_tapping_a_budget_opens_its_settings_without_switching(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup
    from ui.budget.budget_popup import BudgetPopup

    app.create_budget("Trip", show=False)
    popup = BudgetListPopup(app)
    popup._tap_name("Trip")

    settings = opened[-1]
    assert isinstance(settings, BudgetPopup)
    assert settings.title == "Edit Budget" and settings.name_input.text == "Trip"
    settings.max_input_box.text = "80"
    settings.save_budget()

    assert app.current_budget == "Budget"
    assert app.budgets[1]["settings"]["weekly_max_history"][-1]["amount"] == 80.0
    assert app.budgets[0]["settings"]["weekly_max_history"] == []


def test_editing_a_budget_renames_and_recolors_it_and_its_transactions(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    now = datetime.now()
    app.create_budget("Trip", show=False)
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    popup = BudgetListPopup(app)

    popup._open_edit_popup("Trip")
    edit = opened[-1]
    assert edit.title == "Edit Budget" and edit.name_input.text == "Trip"
    edit.name_input.text = "Vacation"
    edit.colors.select_color((0.9, 0.3, 0.3, 1))
    edit.save_budget()

    assert [budget["name"] for budget in app.budgets] == ["Budget", "Vacation"]
    assert app.budgets[1]["color"] == [0.9, 0.3, 0.3, 1]
    assert [entry.get("budget") for entry in app.saved_amounts] == ["Budget", "Vacation"]
    assert listed(popup) == ["Budget", "Vacation"]


def test_renaming_a_budget_onto_another_merges_them(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    now = datetime.now()
    app.update_budget({}, 100.0)
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    popup = BudgetListPopup(app)

    edit = popup._open_edit_popup("Trip")
    edit.name_input.text = "budget"
    edit.save_budget()

    assert [budget["name"] for budget in app.budgets] == ["Budget"]
    assert app.budgets[0]["settings"]["weekly_max_history"][-1]["amount"] == 100.0    # Keeps its own settings #
    assert app.current_budget == "Budget"
    assert [entry["budget"] for entry in app.saved_amounts] == ["Budget", "Budget"]


def test_removing_a_budget_keeps_its_transactions_hidden_under_its_name(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    now = datetime.now()
    app.create_budget("Trip", show=False)
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    popup = BudgetListPopup(app)

    popup._delete("Trip").confirm()

    assert [budget["name"] for budget in app.budgets] == ["Budget"]
    assert len(app.saved_amounts) == 2
    assert [entry["amount"] for entry in app.budget_transactions()] == [5.0]

    # Adding it back brings them back #
    edit = popup._open_add_popup()
    edit.name_input.text = "Trip"
    edit.save_budget()
    app.switch_budget("Trip")
    assert [entry["amount"] for entry in app.budget_transactions()] == [7.0]


def test_removing_the_first_budget_keeps_older_transactions_with_it(app):
    now = datetime.now()
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]

    assert app.remove_budget("Budget") is None

    assert app.current_budget == "Trip"
    assert [entry["amount"] for entry in app.budget_transactions()] == [7.0]     # The older one didn't move to Trip #
    assert app.saved_amounts[0]["budget"] == "Budget"


def test_removing_the_budget_being_shown_switches_to_another(app):
    app.create_budget("Trip")

    app.remove_budget("Trip")

    assert app.current_budget == "Budget"
    assert app.title_label.text == "Transactions"


def test_budget_colors_are_saved(app, tmp_path):
    app.create_budget("Trip", [0.3, 0.6, 0.9, 1], show=False)

    reloaded = _build(tmp_path)
    assert reloaded.budgets[1]["color"] == [0.3, 0.6, 0.9, 1]


## THE TRANSACTION'S BUDGET BUTTON (PICKS FROM THE SAME LIST) ##

def test_transaction_budget_button_picks_from_the_budget_list(app, opened):
    from ui.budget.budget_list_popup import BudgetChoiceButton

    app.create_budget("Trip", [0.9, 0.3, 0.3, 1])
    btn = BudgetChoiceButton(app, "Budget")

    picker = btn.open_picker()
    assert picker.title == "Select Budget"
    assert picker.clear_btn is None         # A transaction always has a budget #

    picker._tap_name("Trip")
    assert btn.budget == "Trip" and btn.text == "Budget: Trip"
    assert tuple(btn.fill_color) == (0.9, 0.3, 0.3, 1)


def test_transaction_budget_button_follows_a_rename_and_falls_back_after_a_removal(app, opened):
    from ui.budget.budget_list_popup import BudgetChoiceButton

    app.create_budget("Trip", show=False)
    btn = BudgetChoiceButton(app, "Trip")

    picker = btn.open_picker()
    edit = picker._open_edit_popup("Trip")
    edit.name_input.text = "Vacation"
    edit.save_budget()
    assert btn.budget == "Vacation"

    picker._delete("Vacation").confirm()
    picker.dispatch("on_dismiss")
    assert btn.budget == "Budget"


## DELETING A BUDGET ASKS FIRST ##

def test_deleting_a_budget_asks_before_removing_it(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup
    from ui.theme import RED

    app.create_budget("Trip", show=False)
    popup = BudgetListPopup(app)
    row_button(popup, "Trip", "X").dispatch("on_release")

    confirm = opened[-1]
    assert confirm.title == "Delete Budget"
    assert confirm.message_label.text == "Delete the Trip budget?\n\nIts transactions will still show in All Budgets."
    assert confirm.confirm_btn.text == "Delete"
    assert tuple(confirm.confirm_btn.fill_color) == RED
    assert [budget["name"] for budget in app.budgets] == ["Budget", "Trip"]     # Not yet #

    confirm.confirm_btn.dispatch("on_release")
    assert [budget["name"] for budget in app.budgets] == ["Budget"]
    assert listed(popup) == ["Budget"]


def test_cancelling_keeps_the_budget(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    app.create_budget("Trip", show=False)
    confirm = BudgetListPopup(app)._delete("Trip")
    confirm.cancel_btn.dispatch("on_release")

    assert [budget["name"] for budget in app.budgets] == ["Budget", "Trip"]


def test_the_last_budget_says_so_without_asking(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup
    from ui.common.confirm_popup import ConfirmPopup

    errors = []
    app.show_error = errors.append
    BudgetListPopup(app)._delete("Budget")

    assert errors == ["You need at least one budget."]
    assert len(app.budgets) == 1
    assert not any(isinstance(popup, ConfirmPopup) for popup in opened)


## ALL BUDGETS ##

def test_menu_starts_with_a_distinct_all_budgets_option(shown):
    from ui.budget.budget_menu import ColorCluster

    app = shown
    app.create_budget("Trip", [0.3, 0.6, 0.9, 1])
    app.create_budget("Gifts", [0.9, 0.4, 0.7, 1])
    app.title_label.open_menu()
    menu = app.title_label.menu
    card = list(reversed(menu.card.children))

    assert card[0] is menu.all_row
    assert menu.all_row.label.text == "All Budgets" and menu.all_row.label.bold
    assert isinstance(menu.all_row.icon, ColorCluster)
    assert menu.all_row.icon.colors == [None, [0.9, 0.4, 0.7, 1], [0.3, 0.6, 0.9, 1]]     # Every budget's color #
    assert menu.header.text == "BUDGETS"
    assert card.index(menu.header) < card.index(menu.scroll)
    menu.dismiss(animation=False)


def test_all_budgets_shows_every_budgets_transactions(shown):
    app = shown
    now = datetime.now()
    app.update_budget({}, 100.0)
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    app.update_display()

    app.title_label.open_menu()
    app.title_label.menu.all_row.dispatch("on_release")

    assert app.showing_all
    assert app.title_label.text == "All Budgets"
    assert current_page(app).whole_period       # All Budgets starts on the whole month #
    assert len(transaction_rows(current_page(app))) == 2
    assert app.spent_label.text.endswith("\nSpent: $12.00")       # Under the week's name #
    assert app.left_label.text == ""      # No max, so nothing left or over #
    assert app.trans_label.text == "Transactions: 2"


def test_all_budgets_still_shows_a_deleted_budgets_transactions(app):
    now = datetime.now()
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    app.remove_budget("Trip")

    app.show_all_budgets()

    assert [entry["amount"] for entry in app.budget_transactions()] == [5.0, 7.0]
    assert len(transaction_rows(current_page(app))) == 2


def test_all_budgets_is_highlighted_while_shown_and_picking_a_budget_leaves_it(shown):
    app = shown
    app.create_budget("Trip")
    app.show_all_budgets()

    app.title_label.open_menu()
    menu = app.title_label.menu
    assert menu.all_row.selected and menu.all_row.check.opacity == 1
    assert not any(row.selected for row in _menu_options(app))

    _menu_options(app)[1].dispatch("on_release")      # Trip, the budget shown before #
    assert not app.showing_all
    assert app.title_label.text == "Trip"


def test_all_budgets_uses_calendar_months_with_no_max_and_keeps_the_budgets_settings(app):
    app.update_budget({"mode": "weekly", "start_weekday": 6}, 100.0)

    app.show_all_budgets()

    assert app.budget_settings["mode"] == "monthly" and app.budget_settings["weekly_max_history"] == []
    assert app.budgets[0]["settings"]["mode"] == "weekly"
    assert app.week_carousel.period[0].day == 1


def test_all_budgets_is_remembered_between_visits(app, tmp_path):
    app.show_all_budgets()

    reloaded = _build(tmp_path)
    assert reloaded.showing_all
    assert reloaded.title_label.text == "All Budgets"


def test_adding_in_all_budgets_goes_to_the_last_budget_shown(app):
    from ui.transactions.add_transaction_popup import AddTransactionPopup

    app.create_budget("Trip")
    app.show_all_budgets()

    popup = AddTransactionPopup(app)
    assert popup.budget_btn.budget == "Trip"


def test_history_in_all_budgets_has_no_line_on_how_the_weeks_went(app):
    app.update_budget({}, 100.0)
    app.saved_amounts = [make_entry(5.0, datetime.now())]
    app.show_all_budgets()

    app.open_history()
    page = app.history_screen.carousel.slides[-1]
    page.build()

    assert page.all_budgets
    assert page.summary_label.parent is None       # No max, so no line on how the weeks went #
    assert page.total_label.text == "$5.00 spent"


## ONE POPUP FOR EVERYTHING ABOUT A BUDGET ##

def test_budget_popup_holds_the_name_color_and_settings_together(app):
    from ui.budget.budget_popup import BudgetPopup
    from ui.identifiers.category_edit_popup import ColorChooser

    app.create_budget("Trip", [0.9, 0.4, 0.7, 1], show=False)
    popup = BudgetPopup(app, budget="Trip")
    form = list(reversed(popup.form.children))

    assert form[0] is popup.name_input and popup.name_input.text == "Trip"
    assert isinstance(form[1], ColorChooser) and popup.colors.selected_color == (0.9, 0.4, 0.7, 1)
    assert popup.mode_choice in form and popup.mode_section in form and popup.period_label in form
    assert popup.save_btn.parent is popup.layout and popup.save_btn not in form     # Save stays put under the form #


def test_a_new_budget_starts_with_no_color_and_the_default_settings(app):
    from ui.budget.budget_popup import BudgetPopup

    app.update_budget({"mode": "weekly"}, 100.0)
    popup = BudgetPopup(app, new=True, initial_name="Trip")

    assert popup.title == "New Budget"
    assert popup.colors.selected_color is None
    assert popup.mode_choice.value == "monthly"
    assert popup.max_input_box.text == ""


def test_a_new_budget_is_saved_with_its_settings_in_one_go(app, opened):
    from ui.budget.budget_list_popup import BudgetListPopup

    list_popup = BudgetListPopup(app)
    edit = list_popup._open_add_popup()
    edit.name_input.text = "Trip"
    edit.mode_choice.value = "monthly"
    edit.max_per_choice.value = "month"
    edit.monthly_max_input_box.text = "400"
    edit.start_day_input_box.text = "15"
    edit.save_budget()

    trip = app.budgets[1]
    assert trip["name"] == "Trip"
    assert trip["settings"]["max_per"] == "month" and trip["settings"]["start_day"] == 15
    assert trip["settings"]["monthly_max_history"][-1]["amount"] == 400.0
    assert app.current_budget == "Budget"


def test_a_bad_setting_saves_nothing_not_even_the_name(app, opened):
    from ui.budget.budget_popup import BudgetPopup

    errors = []
    app.show_error = errors.append
    popup = BudgetPopup(app, new=True, initial_name="Trip")
    popup.max_input_box.text = "0"
    popup.save_budget()

    assert errors == ["Please enter a weekly\nmax above $0."]
    assert [budget["name"] for budget in app.budgets] == ["Budget"]


def test_editing_only_the_settings_keeps_the_name_and_color(app):
    from ui.budget.budget_popup import BudgetPopup

    app.create_budget("Trip", [0.9, 0.4, 0.7, 1], show=False)
    popup = BudgetPopup(app, budget="Trip")
    popup.max_input_box.text = "60"
    popup.save_budget()

    assert app.budgets[1]["name"] == "Trip" and app.budgets[1]["color"] == [0.9, 0.4, 0.7, 1]
    assert app.budgets[1]["settings"]["weekly_max_history"][-1]["amount"] == 60.0


def test_the_budget_popup_scrolls_instead_of_running_off_the_screen(app, kivy_window):
    from ui.budget.budget_popup import MAX_SCREEN_SHARE, BudgetPopup

    popup = BudgetPopup(app)
    assert popup.height <= kivy_window.height * MAX_SCREEN_SHARE + 1
    assert popup.scroll.do_scroll_y


## HISTORY'S TITLE: "[BUDGET]'S HISTORY" WITH THE SAME BUDGET MENU ##

def test_possessive():
    from ui.budget.budget_menu import possessive

    assert possessive("Everyday") == "Everyday's"
    assert possessive("Gifts") == "Gifts'"
    assert possessive("All Budgets") == "All Budgets'"


def test_history_title_names_the_budget_with_the_same_rounded_button(app):
    from ui.budget.budget_menu import BudgetTitle
    from ui.theme import SEAFOAM, SEAFOAM_BORDER

    app.create_budget("Weekend Trip")
    app.open_history()
    screen = app.history_screen

    assert isinstance(screen.budget_btn, BudgetTitle)
    assert screen.budget_btn.text == "Weekend Trip's"
    assert screen.history_label.text == "History"
    assert tuple(screen.budget_btn.fill_instruction.rgba) == pytest.approx(SEAFOAM)
    assert tuple(screen.budget_btn.border_instruction.rgba) == pytest.approx(SEAFOAM_BORDER)
    assert list(reversed(screen.title_row.children))[1] is screen.history_label     # Button, then "History" #


def test_history_title_says_all_budgets_and_follows_renames(app):
    app.show_all_budgets()
    assert app.history_screen.budget_btn.text == "All Budgets'"

    app.switch_budget("Budget")
    app.rename_budget("Budget", "Home")
    assert app.history_screen.budget_btn.text == "Home's"


def test_history_menu_lists_all_budgets_and_every_budget(shown):
    app = shown
    app.create_budget("Trip", [0.3, 0.6, 0.9, 1])
    app.open_history()

    btn = app.history_screen.budget_btn
    btn.dispatch("on_release")

    assert btn.menu.all_row.label.text == "All Budgets"
    assert [row.label.text for row in btn.menu.rows] == ["Budget", "Trip"]
    assert btn.menu.rows[1].selected
    btn.menu.dismiss(animation=False)


def test_picking_a_budget_in_history_shows_its_history_there_and_on_the_main_page(shown):
    app = shown
    now = datetime.now()
    app.update_budget({}, 100.0)
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    app.open_history()

    btn = app.history_screen.budget_btn
    btn.open_menu()
    btn.menu.rows[0].dispatch("on_release")        # Budget #

    assert app.screen_manager.current == "history"
    assert btn.text == "Budget's"
    page = app.history_screen.carousel.slides[-1]
    assert page.period["spent"] == 5.0 and page.period["weekly_max"] == 100.0
    assert app.title_label.text == "Budget"


def test_picking_all_budgets_in_history_shows_every_budgets_history(shown):
    app = shown
    now = datetime.now()
    app.create_budget("Trip")
    app.saved_amounts = [make_entry(5.0, now), {**make_entry(7.0, now), "budget": "Trip"}]
    app.open_history()

    btn = app.history_screen.budget_btn
    btn.open_menu()
    btn.menu.all_row.dispatch("on_release")

    assert btn.text == "All Budgets'"
    page = app.history_screen.carousel.slides[-1]
    assert page.period["spent"] == 12.0 and page.all_budgets
    assert app.title_label.text == "All Budgets"


def test_history_title_row_fits_between_the_back_button_and_the_edge(shown):
    app = shown
    app.show_all_budgets()
    app.open_history()
    for _ in range(5):
        Clock.tick()
    screen = app.history_screen

    assert screen.budget_btn.width <= screen.budget_btn.max_width
    assert screen.title_row.x > screen.back_btn.right
    assert screen.title_row.right < screen.width
    assert screen.title_row.center_x == pytest.approx(screen.width / 2, abs=1)


## NOTHING DONE TWICE ##

@pytest.mark.parametrize("new, color", [(True, None), (False, None), (False, [0.3, 0.6, 0.9, 1])])
def test_saving_the_budget_popup_writes_the_budgets_once(app, monkeypatch, new, color):
    from ui.budget.budget_popup import BudgetPopup

    popup = BudgetPopup(app, new=new, initial_name="Trip")
    popup.max_input_box.text = "75"
    popup.colors.selected_color = color
    writes = []
    monkeypatch.setattr("core.storage.write_json", lambda path, data: writes.append(path))

    popup.save_budget()

    assert writes == [app.budget_file]
    assert app.budgets[-1]["name"] == ("Trip" if new else "Budget")
    assert app.budgets[-1]["color"] == color
    assert app.budgets[-1]["settings"]["weekly_max_history"][0]["amount"] == 75.0


def test_a_week_opened_from_history_is_only_refreshed_while_its_showing(app, monkeypatch):
    start, end = app.week_carousel.period
    app.open_week(start, end, 0)
    refreshed = []
    monkeypatch.setattr(app.week_screen.carousel, "refresh", refreshed.append)

    app.update_display()
    assert len(refreshed) == 1

    app.show_history()
    app.update_display()
    assert len(refreshed) == 1
