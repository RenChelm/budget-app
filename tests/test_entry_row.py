from datetime import datetime

import pytest

from kivy.app import App
from kivy.tests.common import UnitTestTouch

from ui.transactions.entry_row import UNCATEGORIZED_ROW_COLOR, EntryRow, row_data


@pytest.fixture
def entry_row(kivy_window):
    row = EntryRow()
    row.size_hint_x = None  # Rows normally stretch to the list's width #
    row.pos = (0, 0)
    row.size = (300, 70)
    kivy_window.add_widget(row)
    yield row
    kivy_window.remove_widget(row)


class StubApp:
    def __init__(self):
        self.edited = []

    def open_edit_window(self, index):
        self.edited.append(index)


## TEXT / COLOR PROPERTY BINDINGS ##

def test_text_properties_bind_to_labels(entry_row):
    entry_row.timestamp_text = "Jul 13, 10:00 AM"
    entry_row.category_text = "Food"
    entry_row.note_text = "Lunch"
    entry_row.amount_text = "$12.34"

    assert entry_row.timestamp_label.text == "Jul 13, 10:00 AM"
    assert entry_row.category_label.text == "Food"
    assert entry_row.note_label.text == "Lunch"
    assert entry_row.amount_label.text == "$12.34"


def test_category_color_changes_label_contrast(entry_row):
    entry_row.category_color = [1, 1, 1, 1]  # white background
    assert list(entry_row.category_label.color) == [0, 0, 0, 1]

    entry_row.category_color = [0, 0, 0, 1]  # black background
    assert list(entry_row.category_label.color) == [1, 1, 1, 1]


def test_background_tracks_full_row(entry_row):
    entry_row.pos = (10, 20)
    entry_row.size = (500, 70)

    assert entry_row.bg_rect.pos == (10, 20)
    assert entry_row.bg_rect.size == (500, 70)


## TAP TO EDIT ##

def test_tap_opens_edit_window_for_its_entry(entry_row):
    App._running_app = stub = StubApp()
    entry_row.index = 7

    touch = UnitTestTouch(150, 35)
    touch.touch_down()
    touch.touch_up()

    assert stub.edited == [7]



## A LONG LIST ##

def test_long_list_keeps_one_height_while_scrolling(kivy_window):
    # Unmeasured rows used to count as Kivy's default 100px, so the list shrank (and re-laid out every row) #
    # each time a new row scrolled into view #
    from datetime import datetime
    from kivy.clock import Clock
    from ui.transactions.entry_row import ROW_HEIGHT
    from ui.transactions.week_carousel import WeekTransactionsPage

    class StubCarousel:
        def load_previous(self):
            pass

        def load_next(self):
            pass

    page = WeekTransactionsPage(StubCarousel(), 1, 4, datetime(2026, 10, 1), datetime(2026, 10, 8), size=(360, 600))
    kivy_window.add_widget(page)
    try:
        page.rv.data = [
            {"timestamp_text": "Oct 01", "category_text": "Food", "amount_text": "$1.00", "note_text": "", "index": i,
             "category_color": [0.3, 0.45, 0.32, 1]}
            for i in range(150)
        ]
        heights = set()
        for step in range(20):
            page.rv.scroll_y = 1 - step / 19
            for _ in range(3):
                Clock.tick()
            heights.add(page.rv.layout_manager.height)

        assert heights == {150 * ROW_HEIGHT}
    finally:
        kivy_window.remove_widget(page)


## ROW DATA FOR ONE TRANSACTION ##

def test_row_data_formats_a_categorized_transaction():
    entry = {"amount": 4.5, "timestamp": datetime(2026, 10, 3, 18, 5), "category": {"name": "Food", "color": [1, 0.6, 0.2, 1]}, "note": "lunch"}

    assert row_data(7, entry) == {
        "timestamp_text": "Oct 03, 06:05 PM",
        "category_text": "Food",
        "amount_text": "$4.50",
        "note_text": "lunch",
        "index": 7,
        "category_color": [1, 0.6, 0.2, 1],
        "in_budget": True,
    }


def test_row_data_for_an_uncategorized_transaction_without_a_note():
    row = row_data(0, {"amount": 2.0, "timestamp": datetime(2026, 10, 3, 9, 0), "category": None, "note": None})

    assert (row["category_text"], row["category_color"], row["note_text"]) == ("Uncategorized", UNCATEGORIZED_ROW_COLOR, "")


## LEFT OUT OF THE BUDGET ##

def test_row_data_marks_a_transaction_left_out_of_the_budget():
    entry = {"amount": 70.0, "timestamp": datetime(2026, 10, 3, 9, 0), "category": None, "note": None, "in_budget": False}

    row = row_data(0, entry)

    assert row["amount_text"] == "Not in budget · $70.00"
    assert row["in_budget"] is False


def test_row_left_out_of_the_budget_is_dimmed_until_put_back(entry_row):
    from ui.transactions.entry_row import NOT_IN_BUDGET_OPACITY

    entry_row.in_budget = False
    assert entry_row.opacity == NOT_IN_BUDGET_OPACITY

    entry_row.in_budget = True
    assert entry_row.opacity == 1
