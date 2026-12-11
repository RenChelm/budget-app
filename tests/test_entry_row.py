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


def test_short_note_sits_top_right_at_its_own_size_on_one_line(entry_row):
    from ui.theme import BORDER_WIDTH
    from ui.transactions.entry_row import NOTE_FONT_SIZE, TEXT_INSET
    from ui.transactions.entry_row import lines_shown

    laid_out(entry_row, note="Lunch")
    note = entry_row.note_label

    assert note.font_size == NOTE_FONT_SIZE
    assert note.bold
    assert lines_shown(note) == 1
    assert note.right == pytest.approx(entry_row.right - TEXT_INSET)
    assert note.top == pytest.approx(entry_row.top - BORDER_WIDTH)
    assert note.halign == "right"
    assert note.x > entry_row.timestamp_label.right


def test_note_too_long_to_fit_is_drawn_as_small_as_the_retailer_and_cut_after_two_lines(entry_row):
    from ui.theme import BORDER_WIDTH
    from ui.transactions.entry_row import NAME_FONT_SIZE, lines_shown

    entry_row.retailer_text = "from Target"
    laid_out(entry_row, note="Lunch with the whole team after the quarterly planning meeting downtown, then coffee and dessert")
    note = entry_row.note_label

    assert note.font_size == NAME_FONT_SIZE == entry_row.retailer_label.font_size
    assert lines_shown(note) == 2      # Anything past the second line is left off #
    assert note.height == pytest.approx(2 * entry_row.name_line_height)
    assert note.top == pytest.approx(entry_row.top - BORDER_WIDTH)
    assert note.x > entry_row.timestamp_label.right


def test_note_goes_back_to_its_own_size_when_it_fits_again(entry_row):
    from ui.transactions.entry_row import NOTE_FONT_SIZE

    laid_out(entry_row, note="Lunch with the whole team after the quarterly planning meeting downtown, then coffee and dessert")
    laid_out(entry_row, note="Lunch")      # The list reuses rows, so one row shows many notes #

    assert entry_row.note_label.font_size == NOTE_FONT_SIZE


## SIZING THE NOTE TO FIT ##

def test_note_shrinks_step_by_step_as_it_gets_longer(kivy_window):
    from ui.transactions.entry_row import NAME_FONT_SIZE, NOTE_FONT_SIZE, note_fit

    notes = ["Lunch", "Lunch out", "Lunch with Sam", "Lunch with coworkers", "Lunch with coworkers downtown", "Lunch with the whole team after the quarterly planning meeting"]
    sizes = [note_fit(note, 111, 36)[0] for note in notes]

    assert sizes == sorted(sizes, reverse=True)      # A longer note is never bigger #
    assert sizes[0] == NOTE_FONT_SIZE and sizes[-1] == NAME_FONT_SIZE
    assert any(NAME_FONT_SIZE < size < NOTE_FONT_SIZE for size in sizes)      # Some land in between #


def test_note_sizes_go_down_in_whole_steps(kivy_window):
    from ui.transactions.entry_row import NAME_FONT_SIZE, NOTE_FONT_SIZE, NOTE_FONT_STEP, NOTE_SIZES

    assert NOTE_SIZES[0] == NOTE_FONT_SIZE and NOTE_SIZES[-1] == NAME_FONT_SIZE
    assert all(a - b <= NOTE_FONT_STEP + 1e-9 for a, b in zip(NOTE_SIZES, NOTE_SIZES[1:]))


def test_fitted_note_fits_its_room(kivy_window):
    from ui.transactions.entry_row import NOTE_LINES, line_height, measurer, note_fit, wrapped

    for note in ["Lunch with coworkers", "Birthday dinner downtown", "Snacks for the week"]:
        size, lines = note_fit(note, 111, 36)
        drawn = wrapped(note, 111, size)
        assert len(drawn) == lines <= NOTE_LINES
        assert all(measurer(size).get_extents(line)[0] <= 111 for line in drawn)
        assert lines * line_height(size) <= 36


def test_one_word_too_wide_for_the_line_shrinks_instead_of_breaking(kivy_window):
    from ui.transactions.entry_row import NOTE_FONT_SIZE, measurer, note_fit

    word = "Subscriptions"
    width = measurer(NOTE_FONT_SIZE).get_extents(word)[0] - 10

    size, lines = note_fit(word, width, 36)

    assert lines == 1 and size < NOTE_FONT_SIZE
    assert measurer(size).get_extents(word)[0] <= width


def test_note_gets_bigger_without_a_retailer_and_brand_under_it(entry_row):
    note = "Lunch with coworkers"
    entry_row.retailer_text, entry_row.brand_text = "from Target", "by Nike"
    with_names = laid_out(entry_row, note=note).note_label.font_size

    entry_row.retailer_text, entry_row.brand_text = "", ""
    without = laid_out(entry_row, note=note).note_label.font_size

    assert without > with_names


def test_in_between_note_and_names_fit_in_the_row(entry_row):
    from ui.theme import BORDER_WIDTH
    from ui.transactions.entry_row import NAME_FONT_SIZE, NOTE_FONT_SIZE

    entry_row.retailer_text, entry_row.brand_text = "from Target", "by Nike"
    laid_out(entry_row, note="Lunch with Sam")

    assert NAME_FONT_SIZE <= entry_row.note_label.font_size <= NOTE_FONT_SIZE
    assert entry_row.brand_label.y >= entry_row.y + BORDER_WIDTH
    assert entry_row.note_label.x > entry_row.timestamp_label.right


def test_date_is_centered_against_the_rows_top_edge(entry_row):
    from ui.theme import BORDER_WIDTH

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
    from ui.theme import BORDER_WIDTH

    entry_row.in_budget = False
    label = laid_out(entry_row).not_in_budget_label

    assert label.center_x == pytest.approx(entry_row.center_x)
    assert label.y == pytest.approx(entry_row.y + BORDER_WIDTH)
    assert label.font_size == entry_row.timestamp_label.font_size
    entry_row.in_budget = True


def test_payment_method_sits_under_the_amount_a_bit_smaller(entry_row):
    from ui.transactions.entry_row import LEFT_WIDTH

    entry_row.payment_method_text = "Visa"
    laid_out(entry_row)
    payment, amount = entry_row.payment_method_label, entry_row.amount_label

    assert payment.text == "Visa"
    assert 0.75 * amount.font_size < payment.font_size < amount.font_size
    assert not payment.bold
    assert payment.x == pytest.approx(amount.x)
    assert payment.top == pytest.approx(amount.y)
    assert payment.y >= entry_row.y
    assert payment.right == pytest.approx(entry_row.x + entry_row.width * LEFT_WIDTH)
    assert payment.shorten and payment.halign == "left"


def test_retailer_and_brand_sit_on_the_right_smaller_than_a_one_line_note(entry_row):
    from ui.transactions.entry_row import LEFT_WIDTH, TEXT_INSET

    entry_row.retailer_text, entry_row.brand_text = "from Target", "by Nike"
    laid_out(entry_row, note="Lunch")
    note, retailer, brand = entry_row.note_label, entry_row.retailer_label, entry_row.brand_label

    assert retailer.right == brand.right == pytest.approx(entry_row.right - TEXT_INSET)
    assert retailer.x >= entry_row.x + entry_row.width * LEFT_WIDTH      # Clear of the payment method #
    assert retailer.font_size == brand.font_size < note.font_size
    assert retailer.halign == brand.halign == "right"


@pytest.mark.parametrize("note", ["Lunch", "Lunch with the whole team after the quarterly planning meeting downtown, then coffee and dessert"])
def test_retailer_and_brand_hug_the_notes_last_line_and_fit_in_the_row(entry_row, note):
    from ui.theme import BORDER_WIDTH
    from ui.transactions.entry_row import lines_shown

    entry_row.retailer_text, entry_row.brand_text = "from Target", "by Nike"
    laid_out(entry_row, note=note)
    note_label, retailer, brand = entry_row.note_label, entry_row.retailer_label, entry_row.brand_label

    assert retailer.top == pytest.approx(note_label.top - lines_shown(note_label) * entry_row.note_line_used)
    assert brand.top == pytest.approx(retailer.y)
    assert brand.y >= entry_row.y + BORDER_WIDTH


def test_without_a_note_the_retailer_moves_up_and_stops_short_of_the_date(entry_row):
    from ui.theme import BORDER_WIDTH

    entry_row.retailer_text, entry_row.brand_text = "from The Extremely Long Named Department Store Outlet", "by Nike"
    laid_out(entry_row, note="")
    retailer = entry_row.retailer_label

    assert retailer.top == pytest.approx(entry_row.top - BORDER_WIDTH)
    assert retailer.x > entry_row.timestamp_label.right
    assert entry_row.brand_label.top == pytest.approx(retailer.y)


def test_note_changing_from_one_line_to_two_moves_the_retailer(entry_row):
    entry_row.retailer_text = "from Target"
    laid_out(entry_row, note="Lunch")
    laid_out(entry_row, note="Lunch with the whole team after the quarterly planning meeting downtown, then coffee and dessert")

    assert entry_row.retailer_label.top == pytest.approx(entry_row.note_label.top - 2 * entry_row.name_line_height)


def test_without_a_retailer_the_brand_hugs_the_note(entry_row):
    entry_row.retailer_text, entry_row.brand_text = "", "by Nike"
    laid_out(entry_row, note="Lunch")

    assert entry_row.brand_label.top == pytest.approx(entry_row.note_label.top - entry_row.note_line_height)


def test_long_retailer_name_is_cut_short_on_one_line(entry_row):
    entry_row.retailer_text = "from The Extremely Long Named Department Store Outlet"
    laid_out(entry_row)

    assert entry_row.retailer_label.shorten
    assert entry_row.retailer_label.height == pytest.approx(entry_row.name_line_height)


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

    from kivy.event import EventDispatcher
    from kivy.properties import NumericProperty

    class StubCarousel(EventDispatcher):
        bottom_space = NumericProperty(0)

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
        "category_opacity": 0.1,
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
