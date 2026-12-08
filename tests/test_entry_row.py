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
    entry_row.retailer_text = "from Target"
    entry_row.brand_text = "by Nike"
    entry_row.amount_text = "$12.34"

    assert entry_row.timestamp_label.text == "Jul 13, 10:00 AM"
    assert entry_row.category_label.text == "FOOD"     # Shown in capitals #
    assert entry_row.note_label.text == "Lunch"
    assert entry_row.retailer_label.text == "from Target"
    assert entry_row.brand_label.text == "by Nike"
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


def test_category_label_fills_the_row_wherever_it_is(entry_row):
    # Rows sit lower and lower in the list; a label left at (0, 0) would pile up at the list's bottom #
    entry_row.pos = (10, 200)
    entry_row.do_layout()

    assert entry_row.category_label.pos == entry_row.pos
    assert entry_row.category_label.size == entry_row.size


def test_category_text_is_see_through(entry_row):
    from ui.transactions.entry_row import CATEGORY_TEXT_OPACITY

    assert entry_row.category_label.opacity == CATEGORY_TEXT_OPACITY


def test_category_text_uses_the_category_font(entry_row):
    from ui.transactions.entry_row import CATEGORY_FONT

    assert entry_row.category_label.font_name == CATEGORY_FONT


def test_category_text_stops_short_of_the_rows_edges(entry_row):
    from ui.transactions.entry_row import CATEGORY_TEXT_INSET

    entry_row.pos = (10, 200)
    entry_row.do_layout()
    entry_row.category_text = "Food"
    rect = entry_row.category_label.rect

    assert tuple(rect.pos) == pytest.approx((10 + CATEGORY_TEXT_INSET, 200 + CATEGORY_TEXT_INSET))
    assert tuple(rect.size) == pytest.approx((300 - 2 * CATEGORY_TEXT_INSET, 70 - 2 * CATEGORY_TEXT_INSET), abs=0.5)


## TEXT LAYOUT ##

def laid_out(row, amount="$12.34", note="", timestamp="Jul 13, 10:00 AM"):
    from kivy.clock import Clock

    row.amount_text, row.note_text, row.timestamp_text = amount, note, timestamp
    for _ in range(3):
        Clock.tick()     # Labels draw their text on the next frame #
    return row


def test_amount_sits_top_left_a_bit_under_half_the_rows_height(entry_row):
    from ui.transactions.entry_row import TEXT_INSET

    label = laid_out(entry_row).amount_label

    assert label.x == pytest.approx(entry_row.x + TEXT_INSET)
    assert label.top == pytest.approx(entry_row.top, abs=2)
    assert 0.40 * entry_row.height < label.height < 0.5 * entry_row.height
    assert label.bold


def test_note_sits_under_the_amount_in_lines_a_bit_under_a_quarter_of_the_row(entry_row):
    laid_out(entry_row, note="Lunch")
    amount, note = entry_row.amount_label, entry_row.note_label

    assert note.x == amount.x
    assert note.top == pytest.approx(amount.y)
    assert 0.20 * entry_row.height < note.height / 2 < 0.25 * entry_row.height      # Room for two lines #


def test_long_note_wraps_halfway_across_the_row_onto_a_second_line_at_most(entry_row):
    from ui.transactions.entry_row import NOTE_WIDTH, TEXT_INSET

    from kivy.core.text import Label as CoreLabel

    laid_out(entry_row, note="Lunch with the whole team after the quarterly planning meeting downtown, then coffee and dessert")
    note = entry_row.note_label
    one_line = CoreLabel(font_size=note.font_size).get_extents("")[1]

    assert note.x == pytest.approx(entry_row.x + TEXT_INSET)
    assert note.right == pytest.approx(entry_row.x + entry_row.width * NOTE_WIDTH)
    assert len(note._label._cached_lines) == 2
    assert note.height == pytest.approx(2 * one_line)
    assert note.y >= entry_row.y      # Both lines fit inside the row #


def test_date_is_centered_against_the_rows_top_edge(entry_row):
    from ui.transactions.entry_row import BORDER_WIDTH

    label = laid_out(entry_row).timestamp_label

    assert label.center_x == pytest.approx(entry_row.center_x)
    assert label.top == pytest.approx(entry_row.top - BORDER_WIDTH)
    assert label.height < 0.25 * entry_row.height


def test_text_follows_the_row_as_it_scrolls(entry_row):
    laid_out(entry_row, note="Lunch")
    before = [(label.x - entry_row.x, label.y - entry_row.y) for label in (entry_row.amount_label, entry_row.note_label, entry_row.timestamp_label)]

    entry_row.pos = (10, 200)

    after = [(label.x - entry_row.x, label.y - entry_row.y) for label in (entry_row.amount_label, entry_row.note_label, entry_row.timestamp_label)]
    assert after == pytest.approx(before)


def test_not_in_budget_mark_sits_bottom_center_at_the_dates_size(entry_row):
    from ui.transactions.entry_row import BORDER_WIDTH

    entry_row.in_budget = False
    label = laid_out(entry_row).not_in_budget_label

    assert label.center_x == pytest.approx(entry_row.center_x)
    assert label.y == pytest.approx(entry_row.y + BORDER_WIDTH)
    assert label.font_size == entry_row.timestamp_label.font_size
    entry_row.in_budget = True


def test_payment_method_sits_top_right_just_above_the_retailer(entry_row):
    from ui.transactions.entry_row import TEXT_INSET

    entry_row.payment_method_text, entry_row.retailer_text = "Visa", "from Target"
    laid_out(entry_row)
    payment, retailer = entry_row.payment_method_label, entry_row.retailer_label

    assert payment.text == "Visa"
    assert payment.right == pytest.approx(entry_row.right - TEXT_INSET)
    assert payment.y == pytest.approx(retailer.top)
    assert payment.top <= entry_row.top
    assert payment.shorten and payment.halign == "right"


def test_retailer_and_brand_sit_on_the_right_on_the_notes_two_lines(entry_row):
    from ui.transactions.entry_row import NOTE_WIDTH, TEXT_INSET

    entry_row.retailer_text, entry_row.brand_text = "from Target", "by Nike"
    laid_out(entry_row, note="Lunch with the whole team after the quarterly planning meeting downtown")
    note, retailer, brand = entry_row.note_label, entry_row.retailer_label, entry_row.brand_label

    assert retailer.right == brand.right == pytest.approx(entry_row.right - TEXT_INSET)
    assert retailer.x >= entry_row.x + entry_row.width * NOTE_WIDTH      # Clear of the note #
    assert retailer.top == pytest.approx(note.top)
    assert brand.y == pytest.approx(note.y)
    assert retailer.halign == brand.halign == "right"


def test_long_retailer_name_is_cut_short_on_one_line(entry_row):
    entry_row.retailer_text = "from The Extremely Long Named Department Store Outlet"
    laid_out(entry_row)

    assert entry_row.retailer_label.shorten
    assert entry_row.retailer_label.height == pytest.approx(entry_row.note_line_height)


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
        "retailer_text": "",
        "brand_text": "",
        "payment_method_text": "",
        "index": 7,
        "category_color": [1, 0.6, 0.2, 1],
        "in_budget": True,
    }


def test_row_data_names_the_retailer_and_brand():
    entry = {"amount": 4.5, "timestamp": datetime(2026, 10, 3, 18, 5), "category": None, "note": None, "retailer": "Target", "brand": "Nike"}

    row = row_data(0, entry)

    assert (row["retailer_text"], row["brand_text"]) == ("from Target", "by Nike")
    assert row["payment_method_text"] == ""


def test_row_data_shows_the_payment_method_by_name():
    entry = {"amount": 4.5, "timestamp": datetime(2026, 10, 3, 18, 5), "category": None, "note": None, "payment_method": "Visa"}

    assert row_data(0, entry)["payment_method_text"] == "Visa"


def test_row_data_for_an_uncategorized_transaction_without_a_note():
    row = row_data(0, {"amount": 2.0, "timestamp": datetime(2026, 10, 3, 9, 0), "category": None, "note": None})

    assert (row["category_text"], row["category_color"], row["note_text"]) == ("Uncategorized", UNCATEGORIZED_ROW_COLOR, "")
    assert (row["retailer_text"], row["brand_text"]) == ("", "")      # Older transactions have neither #


## LEFT OUT OF THE BUDGET ##

def test_row_data_marks_a_transaction_left_out_of_the_budget():
    entry = {"amount": 70.0, "timestamp": datetime(2026, 10, 3, 9, 0), "category": None, "note": None, "in_budget": False}

    row = row_data(0, entry)

    assert row["amount_text"] == "$70.00"      # Marked in its own corner, so the amount stays short #
    assert row["in_budget"] is False


def test_row_left_out_of_the_budget_is_dimmed_and_marked_until_put_back(entry_row):
    from ui.transactions.entry_row import NOT_IN_BUDGET_OPACITY, NOT_IN_BUDGET_TEXT

    entry_row.in_budget = False
    assert entry_row.opacity == NOT_IN_BUDGET_OPACITY
    assert entry_row.not_in_budget_label.text == NOT_IN_BUDGET_TEXT

    entry_row.in_budget = True
    assert entry_row.opacity == 1
    assert entry_row.not_in_budget_label.text == ""
