from datetime import datetime

import pytest

from core.budget_periods import history_periods, summarize_week
from ui.budget.budget_popup import BudgetPopup
from ui.theme import BORDER_WIDTH
from ui.history.history_screen import HistoryScreen, summary_text, with_name_colors
from ui.history.spending_chart import SERIES_COLORS
from ui.history.week_row import (
    CURRENT_BORDER_WIDTH,
    OVER_BORDER_WIDTH,
    UNCATEGORIZED_COLOR,
    UPCOMING_TEXT_COLOR,
    WeekRow,
    row_colors,
)
from helpers import make_entry
from ui.history.week_row import WEEK_ROW_HEIGHT
from ui.transactions.entry_row import ROW_HEIGHT

FOOD = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
NOW = datetime(2026, 10, 22, 9, 0)
WEEK_START, WEEK_END = datetime(2026, 10, 15), datetime(2026, 10, 22)


class FakeApp:
    def __init__(self, saved_amounts=None, start_day=15, weekly_max_history=None, mode="monthly", start_weekday=0,
                 long_week_max_history=None, carry_overs=None, max_per="week", monthly_max_history=None,
                 start_on="day", four_week_start=None):
        self.saved_amounts = saved_amounts or []
        self.current_budget = "Budget"
        self.showing_all = False
        self.saved_colors = []
        self.saved_names = {"retailer": [], "brand": [], "payment_method": []}
        self.budget_settings = {
            "mode": mode,
            "start_day": start_day,
            "start_weekday": start_weekday,
            "start_on": start_on,
            "four_week_start": four_week_start,
            "max_per": max_per,
            "weekly_max_history": weekly_max_history or [],
            "long_week_max_history": long_week_max_history or [],
            "monthly_max_history": monthly_max_history or [],
            "carry_overs": carry_overs or []
        }
        self.budgets = [{"name": "Budget", "color": None, "settings": self.budget_settings}]
        self.errors = []
        self.monthly_max_updates = []
        self.budget_updates = []
        self.show_main_calls = 0
        self.opened_weeks = []
        self.carry_over_choices = []

    def history_periods(self, now):
        return history_periods(self.saved_amounts, self.budget_settings, now)

    def show_error(self, message):
        self.errors.append(message)

    def update_budget(self, changes, weekly_max, long_week_max=None, monthly_max="kept", budget=None):
        self.budget_updates.append((changes, weekly_max, long_week_max))
        self.monthly_max_updates.append(monthly_max)

    def set_carry_over(self, span, carried):
        self.carry_over_choices.append((span["start"], span["end"], span["carry_over"]["over"], carried))

    def show_main(self):
        self.show_main_calls += 1

    def open_week(self, start, end, week_index):
        self.opened_weeks.append((start, end, week_index))


def make_week(transactions, weekly_max=100.0, now=datetime(2026, 11, 1)):
    return summarize_week(transactions, WEEK_START, WEEK_END, weekly_max, now)


## WEEK ROW ##

def test_week_row_is_filled_with_top_category_color(kivy_window):
    row = WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD), make_entry(10.0, WEEK_START)]), 1)

    assert row.fill_color == FOOD["color"]
    assert row.dates_label.text == "Week 1 · Oct 15 – 21"
    assert row.spent_label.text == "$50.00"
    assert (row.share_text, row.count_label.text) == ("Food 80%", "2 purchases")
    assert row.status_label.text == "$50.00 left"
    assert row.bar_fraction == pytest.approx(0.5)


def test_week_row_uses_neutral_gray_when_uncategorized_spending_leads(kivy_window):
    row = WeekRow(make_week([make_entry(5.0, WEEK_START)]), 1)

    assert row.fill_color == UNCATEGORIZED_COLOR
    assert (row.share_text, row.count_label.text) == ("Uncategorized 100%", "1 purchase")


def test_week_row_over_budget_shows_overage_and_heavy_border(kivy_window):
    row = WeekRow(make_week([make_entry(130.0, WEEK_START, FOOD)]), 2)

    assert row.status_label.text == "$30.00 over"
    assert row.border_line.width == OVER_BORDER_WIDTH
    assert row.bar_fraction == 1


def test_week_row_current_week_has_white_border(kivy_window):
    row = WeekRow(make_week([], now=datetime(2026, 10, 18)), 1)

    assert row.border_line.width == CURRENT_BORDER_WIDTH
    assert (row.share_text, row.count_label.text) == ("No spending", "")
    assert row.spent_label.text == "$0.00"
    assert row.category_label.text == ""        # Nothing to stretch behind it #


def test_week_row_upcoming_week_is_dimmed_without_bar(kivy_window):
    row = WeekRow(make_week([], now=datetime(2026, 10, 1)), 3)

    assert row.fill_color == (0, 0, 0, 0)
    assert row.share_text == "Upcoming"
    assert row.spent_label.text == "" and row.category_label.text == ""
    assert row.show_bar is False
    assert row.border_line.width == BORDER_WIDTH


def test_week_row_bar_includes_carried_in_budget(kivy_window):
    week = summarize_week([make_entry(50.0, WEEK_START)], WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1), carried_in=100.0)
    row = WeekRow(week, 1)

    assert row.bar_fraction == pytest.approx(0.25)
    assert row.status_label.text == "$150.00 left"


def _finished_week(carried, over=False):
    # A finished week with $30 left (or $30 over) that can move onto next week #
    week = make_week([make_entry(130.0 if over else 70.0, WEEK_START)])
    week["carry_over"] = {"amount": -30.0 if over else 30.0, "over": over, "carried": carried, "answered": True}
    return week


@pytest.mark.parametrize("over, carried, text", [
    (False, False, "Add to next week"),
    (False, True, "Added to next week"),
    (True, False, "Subtract from next week"),
    (True, True, "Subtracted from next week"),
])
def test_week_row_offers_to_move_its_amount_onto_next_week(kivy_window, over, carried, text):
    choices = []
    week = _finished_week(carried, over)
    row = WeekRow(week, 1, on_carry_over=lambda *args: choices.append(args))

    assert row.carry_btn.text == text
    assert row.status_label.text == ("$30.00 over" if over else "$30.00 left")     # The amount it would move #

    row.carry_btn.dispatch("on_release")

    assert choices == [(week, not carried)]


def test_carry_over_button_names_the_amount_for_months(kivy_window):
    from ui.history.carry_over_button import carry_over_text

    assert carry_over_text({"amount": 95.0, "over": False, "carried": False}, "month") == "Add $95.00 to next month"
    assert carry_over_text({"amount": -120.0, "over": True, "carried": True}, "month") == "Subtracted $120.00 from next month"


def test_carry_over_button_is_filled_only_once_its_on(kivy_window):
    from ui.history.carry_over_button import CarryOverButton

    off = CarryOverButton({"amount": 30.0, "over": False, "carried": False}, "week", outline_color=(1, 1, 1, 1))
    on = CarryOverButton({"amount": 30.0, "over": False, "carried": True}, "week", outline_color=(1, 1, 1, 1))

    assert off.color == [1, 1, 1, 1]
    assert on.color == [0, 0, 0, 1]
    assert on.carried and not off.carried


def test_week_row_shortens_the_bar_beside_the_button(kivy_window):
    from ui.history.week_row import PILL_WIDTH

    plain = WeekRow(make_week([make_entry(70.0, WEEK_START)]), 1, size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT))
    with_button = WeekRow(_finished_week(False), 1, on_carry_over=lambda *args: None,
                          size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT))
    plain.update_rect()
    with_button.update_rect()

    assert with_button.bar_track.size[0] < plain.bar_track.size[0]
    assert with_button.bar_track.pos[0] + with_button.bar_track.size[0] < with_button.width * (0.96 - PILL_WIDTH)


def test_week_row_stretches_its_top_category_behind_like_a_transaction_row(kivy_window):
    from ui.transactions.entry_row import CATEGORY_FONT, CATEGORY_TEXT_OPACITY

    row = WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD), make_entry(10.0, WEEK_START)]), 1)
    assert row.category_label.text == "FOOD"
    assert row.category_label.font_name == CATEGORY_FONT
    assert row.category_label.opacity == CATEGORY_TEXT_OPACITY

    faint = WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD)]), 1, category_opacity=0)
    assert faint.category_label.opacity == 0        # Settings turned it off #


def test_week_row_lays_out_like_a_transaction_row(kivy_window):
    from kivy.clock import Clock
    from ui.transactions.entry_row import AMOUNT_FONT_SIZE, DATE_FONT_SIZE

    row = WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD)]), 1, size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT))
    for _ in range(3):      # Lets the labels size themselves to their text #
        Clock.tick()
    row.update_rect()

    assert row.spent_label.font_size == AMOUNT_FONT_SIZE and row.spent_label.bold
    assert row.dates_label.font_size == DATE_FONT_SIZE
    assert row.spent_label.x < row.dates_label.x < row.share_label.x                    # Left, middle, right #
    assert row.spent_label.top == pytest.approx(row.top - BORDER_WIDTH)                  # Against the top edge #
    assert row.status_label.top == pytest.approx(row.spent_label.y)                      # Left/over under the spent #
    assert row.count_label.top == pytest.approx(row.share_label.y)                       # Purchases under the share #
    assert row.share_label.right <= row.right and row.dates_label.right < row.share_label.x


def test_history_rebuilds_its_pages_when_the_category_name_setting_changes(tmp_path, kivy_window):
    from helpers import build_app

    app = build_app(tmp_path)
    app.save_transactions([make_entry(5.0, datetime.now(), FOOD)])
    app.open_history()
    page = app.history_screen.carousel.slides[-1]

    app.change_app_settings(category_opacity=0.5)
    app.open_history()
    rebuilt = app.history_screen.carousel.slides[-1]
    rebuilt.build()

    assert rebuilt is not page
    assert rebuilt.week_rows[0].category_label.opacity == 0.5


def test_week_row_is_a_bit_taller_than_a_transaction_row(kivy_window):
    from ui.history.week_row import WEEK_ROW_HEIGHT

    assert WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD)]), 1).height == WEEK_ROW_HEIGHT > ROW_HEIGHT


def test_week_row_bar_is_drawn_over_the_category_name(kivy_window):
    row = WeekRow(make_week([make_entry(40.0, WEEK_START, FOOD)]), 1)

    # The name is a widget, drawn after the row's own background; the bar comes after it #
    assert row.bar_track in row.canvas.after.children and row.bar_fill in row.canvas.after.children


@pytest.mark.parametrize("with_button", [False, True])
def test_week_row_bar_and_pill_fit_under_the_text(kivy_window, with_button):
    from kivy.clock import Clock

    week = _finished_week(False) if with_button else make_week([make_entry(70.0, WEEK_START, FOOD)])
    row = WeekRow(week, 1, on_carry_over=(lambda *args: None) if with_button else None,
                  size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT))
    for _ in range(3):
        Clock.tick()
    row.update_rect()

    bar_top = row.bar_track.pos[1] + row.bar_track.size[1]
    assert row.y < row.bar_track.pos[1] and bar_top <= row.status_label.y
    if with_button:
        assert row.y < row.carry_btn.y and row.carry_btn.top <= row.count_label.y


def _laid_out_row(category_name):
    from kivy.clock import Clock

    category = {"name": category_name, "color": [0.9, 0.8, 0.2, 1]}
    row = WeekRow(make_week([make_entry(40.0, WEEK_START, category)]), 1, size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT))
    for _ in range(5):
        Clock.tick()
        row.update_rect()
    return row


def test_week_row_share_is_fitted_exactly_like_a_transactions_note(kivy_window):
    from ui.transactions.entry_row import note_fit

    row = _laid_out_row("Work Supplies")
    width, height = row.share_fit[1:]

    assert row.share_label.text == "Work Supplies 100%"
    assert (row.share_label.font_size, lines_shown_of(row)) == note_fit("Work Supplies 100%", width, height)


def test_a_long_category_share_goes_onto_a_second_line_with_the_count_under_it(kivy_window):
    from ui.transactions.entry_row import lines_shown

    row = _laid_out_row("Home Improvement Supplies")

    assert lines_shown(row.share_label) == 2
    assert row.share_label.text == "Home Improvement Supplies 100%"     # Not cut off with "..." #
    assert row.count_label.top == pytest.approx(row.top - BORDER_WIDTH - 2 * row.share_line_used)
    assert row.count_label.y >= row.bar_track.pos[1] + row.bar_track.size[1]       # Still clear of the bar #


def test_a_short_category_share_stays_on_one_line_at_the_notes_biggest_size(kivy_window):
    from ui.transactions.entry_row import NOTE_FONT_SIZE, lines_shown

    row = _laid_out_row("Gas")

    assert lines_shown(row.share_label) == 1
    assert row.share_label.font_size == NOTE_FONT_SIZE


def lines_shown_of(row):
    from ui.transactions.entry_row import lines_shown

    return lines_shown(row.share_label)


def test_week_row_with_no_budget_left_shows_a_full_bar(kivy_window):
    week = summarize_week([], WEEK_START, WEEK_END, 100.0, datetime(2026, 11, 1), carried_in=-130.0)
    row = WeekRow(week, 1)

    assert row.bar_fraction == 1
    assert row.status_label.text == "$30.00 over"


def test_tapping_the_carry_button_does_not_open_the_week(kivy_window):
    from kivy.tests.common import UnitTestTouch

    opened, choices = [], []
    row = WeekRow(_finished_week(False), 1, on_carry_over=lambda *args: choices.append(args),
                  size_hint=(None, None), size=(336, WEEK_ROW_HEIGHT), pos=(0, 0))
    row.bind(on_release=lambda inst: opened.append(inst))
    kivy_window.add_widget(row)
    try:
        row.do_layout()
        touch = UnitTestTouch(row.carry_btn.center_x, row.carry_btn.center_y)
        touch.touch_down()
        touch.touch_up()
    finally:
        kivy_window.remove_widget(row)

    assert len(choices) == 1
    assert opened == []


def test_week_row_without_carry_callback_has_no_button(kivy_window):
    row = WeekRow(_finished_week(False), 1)

    assert row.carry_btn is None
    assert row.status_label.text == "$30.00 left"


def test_week_row_without_weekly_max_hides_bar_and_status(kivy_window):
    row = WeekRow(make_week([make_entry(5.0, WEEK_START, FOOD)], weekly_max=None), 1)

    assert row.show_bar is False
    assert row.status_label.text == ""


## PERIOD PAGE ##

def _history_screen(app):
    screen = HistoryScreen(app, name="history")
    screen.refresh(now=NOW)
    return screen


def test_refresh_builds_one_page_per_period_and_opens_on_current(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(12.0, datetime(2026, 8, 20)), make_entry(30.0, datetime(2026, 10, 16), FOOD)],
        weekly_max_history=[{"from": datetime(2026, 9, 15), "amount": 150.0}]
    )
    screen = _history_screen(app)
    pages = screen.carousel.slides

    assert len(pages) == 3
    assert screen.carousel.index == 2
    for page in pages:
        page.build()
    assert all(len(page.week_rows) == 4 for page in pages)
    assert pages[-1].title_label.text == "Oct 15 – Nov 14, 2026"
    assert pages[-1].total_label.text == "$30.00 of $600.00 · $150.00/week"
    assert pages[-1].summary_label.text == "This week: $21.43/day · 7 days left"
    assert pages[0].older_label.text == ""
    assert pages[0].newer_label.text == "Sep 15 – Oct 14 ›"
    assert pages[-1].older_label.text == "‹ Sep 15 – Oct 14"


def test_each_page_breaks_down_its_own_periods_spending_by_category(kivy_window):
    app = FakeApp(saved_amounts=[
        make_entry(12.0, datetime(2026, 9, 20), FOOD),
        make_entry(30.0, datetime(2026, 10, 16), FOOD),
        make_entry(10.0, datetime(2026, 10, 17)),
    ])
    screen = _history_screen(app)
    older, current = screen.carousel.slides

    assert [(r.name_label.text, r.share_label.text) for r in current.category_chart.legend_rows] == [
        ("Food", "75%"), ("Uncategorized", "25%")
    ]
    assert current.category_chart.ring.total_label.text == "$40.00"
    assert [r.amount_label.text for r in older.category_chart.legend_rows] == ["$12.00"]


def test_each_page_breaks_down_its_own_periods_spending_by_retailer_and_brand(kivy_window):
    app = FakeApp(saved_amounts=[
        {**make_entry(12.0, datetime(2026, 9, 20)), "retailer": "Costco", "brand": None},
        {**make_entry(30.0, datetime(2026, 10, 16)), "retailer": "Walmart", "brand": "Lay's"},
        {**make_entry(10.0, datetime(2026, 10, 17)), "retailer": "Target", "brand": None},
    ])
    screen = _history_screen(app)
    older, current = screen.carousel.slides

    assert [(r.name_label.text, r.share_label.text) for r in current.retailer_chart.legend_rows] == [
        ("Walmart", "75%"), ("Target", "25%")
    ]
    assert current.retailer_chart.note_label is None
    assert [r.name_label.text for r in current.brand_chart.legend_rows] == ["Lay's"]
    assert current.brand_chart.note_label.text == "Not counting $10.00 with no brand/creator"
    assert [r.name_label.text for r in older.retailer_chart.legend_rows] == ["Costco"]
    assert older.brand_chart.ring is None


def test_retailer_and_brand_slices_take_their_saved_colors(kivy_window):
    app = FakeApp(saved_amounts=[
        {**make_entry(30.0, datetime(2026, 10, 16)), "retailer": "Walmart", "brand": "Lay's"},
        {**make_entry(10.0, datetime(2026, 10, 17)), "retailer": "Target", "brand": None},
    ])
    app.saved_names = {"retailer": [{"name": "Target", "color": [0.9, 0.3, 0.3, 1]}], "brand": [{"name": "Lay's", "color": None}]}
    current = _history_screen(app).carousel.current_slide

    assert [s["color"] for s in current.retailer_chart.slices] == [SERIES_COLORS[0], [0.9, 0.3, 0.3, 1]]
    assert [s["color"] for s in current.brand_chart.slices] == [SERIES_COLORS[0]]


def test_charts_run_category_then_retailer_then_brand_then_payment_method_under_the_weeks(kivy_window):
    page = _history_screen(FakeApp()).carousel.current_slide
    order = list(reversed(page.content.children))

    charts = [page.category_chart, page.retailer_chart, page.brand_chart, page.payment_chart]
    assert [order.index(chart) for chart in charts] == [len(order) - 4, len(order) - 3, len(order) - 2, len(order) - 1]
    assert order.index(page.week_rows[-1]) < order.index(page.category_chart)


def test_weeks_and_chart_scroll_while_neighbor_hints_stay_put(kivy_window):
    page = _history_screen(FakeApp()).carousel.current_slide

    assert page.content.parent is page.scroll
    assert page.category_chart.parent is page.content
    assert all(row.parent is page.content for row in page.week_rows)
    assert page.older_label.parent.parent is page


def test_weekly_mode_pages_are_months_of_four_or_five_weeks(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(12.0, datetime(2026, 10, 7)), make_entry(30.0, datetime(2026, 11, 17), FOOD)],
        weekly_max_history=[{"from": datetime(2026, 10, 5), "amount": 150.0}],
        mode="weekly"
    )
    screen = HistoryScreen(app, name="history")
    screen.refresh(now=datetime(2026, 11, 20))
    october, november = screen.carousel.slides

    assert len(october.week_rows) == 4
    assert len(november.week_rows) == 5
    assert october.title_label.text == "October 2026"
    assert november.title_label.text == "November 2026"
    assert november.total_label.text == "$30.00 of $750.00 · $150.00/week"
    assert november.older_label.text == "‹ October"
    assert october.newer_label.text == "November ›"
    assert november.week_rows[0].dates_label.text == "Week 1 · Nov 2 – 8"
    assert november.week_rows[-1].dates_label.text == "Week 5 · Nov 30 – Dec 6"


def test_weekly_mode_history_rows_carry_over_through_the_app(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(60.0, datetime(2026, 10, 13))],
        weekly_max_history=[{"from": datetime(2026, 10, 5), "amount": 100.0}],
        mode="weekly"
    )
    page = _history_screen(app).carousel.slides[-1]
    week_2 = page.week_rows[1]

    assert week_2.carry_btn.text == "Add to next week"
    assert week_2.status_label.text == "$40.00 left"
    assert page.week_rows[0].carry_btn is None      # Nothing was logged yet #
    assert page.week_rows[2].carry_btn is None      # Current week; it hasn't finished #
    assert page.carry_btn is None                   # Weekly mode moves weeks, not months #

    assert page.total_label.text == "$60.00 of $400.00 · $100.00/week"

    week_2.carry_btn.dispatch("on_release")

    assert app.carry_over_choices == [(datetime(2026, 10, 12), datetime(2026, 10, 19), False, True)]


def test_monthly_history_offers_to_add_a_months_leftover_to_next_month(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(500.0, datetime(2026, 9, 16))],
        weekly_max_history=[{"from": datetime(2026, 9, 15), "amount": 150.0}]
    )
    september, october = _history_screen(app).carousel.slides

    assert september.carry_btn.text == "Add $100.00 to next month"
    assert october.carry_btn is None
    assert october.last_month_label is None     # Not added yet #
    assert all(row.carry_btn is None for row in september.week_rows)

    september.carry_btn.dispatch("on_release")

    assert app.carry_over_choices == [(datetime(2026, 9, 15), datetime(2026, 10, 15), False, True)]


def test_added_leftover_raises_next_months_total(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(500.0, datetime(2026, 9, 16))],
        weekly_max_history=[{"from": datetime(2026, 9, 15), "amount": 150.0}],
        carry_overs=[{"mode": "monthly", "start": datetime(2026, 9, 15), "end": datetime(2026, 10, 15), "over": False, "carried": True}]
    )
    september, october = _history_screen(app).carousel.slides

    assert september.carry_btn.text == "Added $100.00 to next month"
    assert october.total_label.text == "$0.00 of $700.00 · $150.00/week"
    assert october.last_month_label.text == "Last month's $100.00 leftover added"
    assert september.last_month_label is None


def test_monthly_history_offers_to_subtract_an_overspent_month(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(700.0, datetime(2026, 9, 16))],
        weekly_max_history=[{"from": datetime(2026, 9, 15), "amount": 150.0}],
        carry_overs=[{"mode": "monthly", "start": datetime(2026, 9, 15), "end": datetime(2026, 10, 15), "over": True, "carried": True}]
    )
    september, october = _history_screen(app).carousel.slides

    assert september.carry_btn.text == "Subtracted $100.00 from next month"
    assert october.total_label.text == "$0.00 of $500.00 · $150.00/week"
    assert october.last_month_label.text == "Last month's $100.00 overspend subtracted"

    september.carry_btn.dispatch("on_release")

    assert app.carry_over_choices == [(datetime(2026, 9, 15), datetime(2026, 10, 15), True, False)]


def test_long_week_max_counts_toward_the_period_total(kivy_window):
    app = FakeApp(
        weekly_max_history=[{"from": datetime(2026, 10, 15), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2026, 10, 15), "amount": 200.0}]
    )
    page = _history_screen(app).carousel.slides[-1]

    assert page.total_label.text == "$0.00 of $650.00 · $150.00/week"
    assert page.week_rows[-1].status_label.text == ""   # Upcoming #


def test_weekly_mode_month_total_ignores_money_moved_between_its_weeks(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(130.0, datetime(2026, 10, 6)), make_entry(60.0, datetime(2026, 10, 13))],
        weekly_max_history=[{"from": datetime(2026, 10, 5), "amount": 100.0}],
        mode="weekly",
        carry_overs=[{"mode": "weekly", "start": datetime(2026, 10, 5), "end": datetime(2026, 10, 12), "over": True, "carried": True}]
    )
    page = _history_screen(app).carousel.slides[-1]

    assert page.week_rows[0].carry_btn.text == "Subtracted from next week"
    assert page.week_rows[1].status_label.text == "$10.00 left"     # Week 2 has $30 less room #
    assert page.total_label.text == "$190.00 of $400.00 · $100.00/week"


def test_weekly_mode_month_total_ignores_money_from_last_months_final_week(kivy_window):
    # The week of Sep 28 starts in September; subtracting its overspend lowers the week of Oct 5 #
    app = FakeApp(
        saved_amounts=[make_entry(130.0, datetime(2026, 9, 29)), make_entry(20.0, datetime(2026, 10, 6))],
        weekly_max_history=[{"from": datetime(2026, 9, 7), "amount": 100.0}],
        mode="weekly",
        carry_overs=[{"mode": "weekly", "start": datetime(2026, 9, 28), "end": datetime(2026, 10, 5), "over": True, "carried": True}]
    )
    september, october = _history_screen(app).carousel.slides

    assert september.week_rows[-1].carry_btn.text == "Subtracted from next week"
    assert october.week_rows[0].status_label.text == "$50.00 left"
    assert october.total_label.text == "$20.00 of $400.00 · $100.00/week"
    assert october.last_month_label is None     # Weekly mode's month total doesn't change #
    assert september.total_label.text == "$130.00 of $400.00 · $100.00/week"


## BUILDING AND CACHING PAGES ##

def _three_periods():
    # Aug 15 – Sep 14, Sep 15 – Oct 14 and the current Oct 15 – Nov 14 #
    return FakeApp(saved_amounts=[make_entry(12.0, datetime(2026, 8, 20)), make_entry(30.0, datetime(2026, 10, 16), FOOD)])


def test_opening_builds_only_the_page_shown_and_its_neighbors(kivy_window):
    pages = _history_screen(_three_periods()).carousel.slides

    assert [page.built for page in pages] == [False, True, True]


def test_opening_on_an_older_period_builds_around_it(kivy_window):
    screen = HistoryScreen(_three_periods(), name="history")
    screen.refresh(now=NOW, open_start=datetime(2026, 8, 15))

    assert [page.built for page in screen.carousel.slides] == [True, True, False]


def test_swiping_builds_the_next_page_over(kivy_window):
    from kivy.clock import Clock

    screen = _history_screen(_three_periods())
    screen.carousel.index = 1
    Clock.tick()

    assert all(page.built for page in screen.carousel.slides)


def test_building_twice_doesnt_add_a_second_copy(kivy_window):
    page = _history_screen(_three_periods()).carousel.current_slide
    rows = page.week_rows

    page.build()

    assert page.week_rows is rows
    assert len(page.children) == 2      # The scrolling content and the neighbor hints #


def test_reopening_with_nothing_changed_reuses_every_page(kivy_window):
    screen = _history_screen(_three_periods())
    pages = list(screen.carousel.slides)
    rows = pages[-1].week_rows

    screen.refresh(now=NOW)

    assert all(new is old for new, old in zip(screen.carousel.slides, pages))
    assert screen.carousel.current_slide.week_rows is rows


def test_a_new_transaction_rebuilds_only_its_own_period(kivy_window):
    app = _three_periods()
    screen = _history_screen(app)
    august, september, october = screen.carousel.slides

    app.saved_amounts.append(make_entry(5.0, datetime(2026, 10, 20)))
    screen.refresh(now=NOW)
    pages = screen.carousel.slides

    assert pages[0] is august and pages[1] is september
    assert pages[2] is not october
    assert pages[2].total_label.text == "$35.00 spent"


def test_a_new_period_rebuilds_the_page_that_now_has_a_newer_neighbor(kivy_window):
    app = _three_periods()
    screen = _history_screen(app)
    august, september, october = screen.carousel.slides

    screen.refresh(now=datetime(2026, 11, 16))
    pages = screen.carousel.slides

    assert len(pages) == 4
    assert pages[0] is august and pages[1] is september
    assert pages[2] is not october
    assert pages[2].newer_label.text == "Nov 15 – Dec 14 ›"


def test_a_new_day_rebuilds_the_current_period(kivy_window):
    app = _three_periods()
    app.budget_settings["weekly_max_history"] = [{"from": datetime(2026, 1, 1), "amount": 150.0}]
    screen = _history_screen(app)
    october = screen.carousel.current_slide

    screen.refresh(now=NOW.replace(day=23))

    assert screen.carousel.current_slide is not october
    assert screen.carousel.current_slide.summary_label.text.endswith("6 days left")


@pytest.mark.parametrize("change", [
    lambda app: app.budget_settings.update(weekly_max_history=[{"from": datetime(2026, 1, 1), "amount": 90.0}]),
    lambda app: app.budget_settings.update(mode="weekly"),
    lambda app: app.saved_amounts[1].update(category={"name": "Food", "color": [0.2, 0.2, 0.9, 1]}),
    lambda app: app.saved_amounts[1].update(retailer="Walmart"),
])
def test_budget_category_and_retailer_changes_rebuild_the_pages_they_show_on(kivy_window, change):
    app = _three_periods()
    screen = _history_screen(app)
    current = screen.carousel.current_slide

    change(app)
    screen.refresh(now=NOW)

    assert screen.carousel.current_slide is not current


def test_changing_a_retailers_color_rebuilds_the_pages_it_shows_on(kivy_window):
    app = _three_periods()
    app.saved_amounts[1]["retailer"] = "Walmart"
    app.saved_names = {"retailer": [{"name": "Walmart", "color": None}], "brand": []}
    screen = _history_screen(app)
    current = screen.carousel.current_slide

    app.saved_names["retailer"][0]["color"] = [0.3, 0.6, 0.9, 1]
    screen.refresh(now=NOW)

    assert screen.carousel.current_slide is not current


def test_refresh_replaces_pages_instead_of_adding(kivy_window):
    app = FakeApp(saved_amounts=[make_entry(12.0, datetime(2026, 8, 20))])
    screen = _history_screen(app)
    screen.refresh(now=NOW)

    assert len(screen.carousel.slides) == 3


def test_past_period_summary_counts_weeks_over_budget(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(200.0, datetime(2026, 9, 16)), make_entry(10.0, datetime(2026, 9, 23))],
        weekly_max_history=[{"from": datetime(2026, 9, 15), "amount": 150.0}]
    )
    past_page = _history_screen(app).carousel.slides[0]

    assert past_page.summary_label.text == "Over budget in 1 of 4 weeks"


def test_period_without_weekly_max_prompts_to_set_one(kivy_window):
    page = _history_screen(FakeApp()).carousel.slides[-1]

    assert page.total_label.text == "$0.00 spent"
    assert page.summary_label.text == "Tap Budget to set a weekly max"


def test_current_week_over_budget_summary(kivy_window):
    app = FakeApp(
        saved_amounts=[make_entry(160.0, datetime(2026, 10, 22, 8, 0))],
        weekly_max_history=[{"from": datetime(2026, 10, 15), "amount": 150.0}]
    )
    page = _history_screen(app).carousel.slides[-1]

    assert page.summary_label.text == "This week: $10.00 over"


def test_back_button_returns_to_main(kivy_window):
    app = FakeApp()
    screen = HistoryScreen(app, name="history")

    screen.back_btn.dispatch("on_release")

    assert app.show_main_calls == 1


## BUDGET POPUP ##

def test_budget_popup_prefills_current_settings(kivy_window):
    app = FakeApp(start_day=15, weekly_max_history=[{"from": datetime(2020, 1, 15), "amount": 150.0}])
    popup = BudgetPopup(app)

    assert popup.max_input_box.text == "150.00"
    assert popup.start_day_input_box.text == "15"
    assert popup.period_label.text.startswith("Current period:")
    assert popup.mode_choice.value == "monthly"
    assert popup.start_label.text == "Budget Starts On Day"
    assert popup.start_day_input_box in popup.mode_section.children
    assert popup.long_week_input_box in popup.mode_section.children
    assert popup.weekday_choice not in popup.mode_section.children


def test_budget_popup_prefills_weekly_mode(kivy_window):
    app = FakeApp(mode="weekly", start_weekday=6, weekly_max_history=[{"from": datetime(2020, 1, 5), "amount": 150.0}])
    popup = BudgetPopup(app)

    assert popup.max_input_box.text == "150.00"
    assert popup.mode_choice.value == "weekly"
    assert popup.weekday_choice.value == 6
    assert popup.start_label.text == "Weeks Start On"
    assert popup.mode_section.children == [popup.weekday_choice, popup.start_label, popup.max_input_box, popup.weekly_max_label]
    assert popup.period_label.text.startswith("This week:")


def test_budget_popup_switches_to_weekly_and_saves_the_weekday(kivy_window):
    app = FakeApp()
    popup = BudgetPopup(app)

    popup.mode_choice.buttons["weekly"].dispatch("on_release")
    assert popup.mode_section.children == [popup.weekday_choice, popup.start_label, popup.max_input_box, popup.weekly_max_label]

    popup.weekday_choice.buttons[6].dispatch("on_release")
    popup.save_budget()

    assert app.budget_updates == [({"mode": "weekly", "start_day": 15, "start_weekday": 6, "start_on": "day", "max_per": "week"}, None, None)]
    assert app.errors == []


def test_choice_row_highlights_only_the_selected_option(kivy_window):
    from ui.theme import MINT as SELECTED_COLOR, SEAFOAM as UNSELECTED_COLOR

    popup = BudgetPopup(FakeApp())
    popup.weekday_choice.buttons[3].dispatch("on_release")

    colors = [tuple(btn.fill_color) for btn in popup.weekday_choice.buttons.values()]
    assert colors == [UNSELECTED_COLOR] * 3 + [SELECTED_COLOR] + [UNSELECTED_COLOR] * 3
    assert popup.weekday_choice.value == 3


def test_budget_popup_weekly_mode_ignores_the_hidden_start_day(kivy_window):
    app = FakeApp(mode="weekly")
    popup = BudgetPopup(app)
    popup.start_day_input_box.text = "40"

    popup.save_budget()

    assert app.budget_updates == [({"mode": "weekly", "start_day": 15, "start_weekday": 0, "start_on": "day", "max_per": "week"}, None, None)]
    assert app.errors == []


@pytest.fixture
def popup_now(monkeypatch):
    class FixedDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 10, 22, 9, 0)

    monkeypatch.setattr("ui.budget.budget_popup.datetime", FixedDatetime)


def test_budget_popup_previews_the_long_week(kivy_window, popup_now):
    popup = BudgetPopup(FakeApp(start_day=1))

    assert popup.period_label.text == "Current period: Oct 1 – 31\nLong week: Oct 22 – 31 (10 days)"

    popup.start_day_input_box.text = "15"

    assert popup.period_label.text == "Current period: Oct 15 – Nov 14\nLong week: Nov 5 – 14 (10 days)"


def test_budget_popup_can_start_monthly_budgets_on_a_weekday(kivy_window, popup_now):
    popup = BudgetPopup(FakeApp())
    assert popup.start_on_choice.value == "day"
    assert popup.start_on_row in popup.mode_section.children

    popup.start_on_choice.buttons["weekday"].dispatch("on_release")

    assert popup.mode_section.children == [
        popup.weekday_choice, popup.start_label, popup.start_on_row, popup.max_input_box, popup.weekly_max_label, popup.max_per_row
    ]
    assert popup.start_label.text == "Weeks Start On"
    # Oct 15 (the current month's start) is a Thursday, so the month starts with the week holding it #
    assert popup.period_label.text == "Current period: Oct 12 – Nov 8\n4 weeks, 28 days"

    popup.weekday_choice.buttons[6].dispatch("on_release")

    assert popup.period_label.text == "Current period: Oct 11 – Nov 7\n4 weeks, 28 days"


def test_budget_popup_saves_a_weekday_start_ignoring_the_hidden_start_day_and_long_week_max(kivy_window):
    app = FakeApp(long_week_max_history=[{"from": datetime(2020, 1, 15), "amount": 200.0}])
    popup = BudgetPopup(app)
    popup.start_on_choice.buttons["weekday"].dispatch("on_release")
    popup.weekday_choice.buttons[6].dispatch("on_release")
    popup.start_day_input_box.text = "40"
    popup.long_week_input_box.text = "0"

    popup.save_budget()

    assert app.errors == []
    assert app.budget_updates == [
        ({"mode": "monthly", "start_day": 15, "start_weekday": 6, "start_on": "weekday", "max_per": "week"}, None, 200.0)
    ]


def test_budget_popup_prefills_four_week_months_where_they_are(kivy_window, popup_now):
    popup = BudgetPopup(FakeApp(start_on="weekday", start_weekday=6, four_week_start=datetime(2026, 10, 4)))

    assert popup.start_on_choice.value == "weekday"
    assert popup.weekday_choice in popup.mode_section.children
    assert popup.start_day_input_box not in popup.mode_section.children
    assert popup.long_week_input_box not in popup.mode_section.children
    assert popup.period_label.text == "Current period: Oct 4 – 31\n4 weeks, 28 days"


def test_budget_popup_long_week_field_only_shows_for_monthly(kivy_window):
    popup = BudgetPopup(FakeApp())
    monthly_height = popup.form.height

    popup.mode_choice.value = "weekly"

    assert popup.long_week_input_box not in popup.mode_section.children
    assert popup.form.height < monthly_height


def test_budget_popup_prefills_and_saves_long_week_max(kivy_window):
    app = FakeApp(
        weekly_max_history=[{"from": datetime(2020, 1, 15), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2020, 1, 15), "amount": 200.0}]
    )
    popup = BudgetPopup(app)

    assert popup.long_week_input_box.text == "200.00"

    popup.long_week_input_box.text = "225"
    popup.save_budget()

    assert app.budget_updates == [({"mode": "monthly", "start_day": 15, "start_weekday": 0, "start_on": "day", "max_per": "week"}, 150.0, 225.0)]


@pytest.mark.parametrize("long_week_max", ["0", "."])
def test_budget_popup_rejects_invalid_long_week_max(kivy_window, long_week_max):
    app = FakeApp()
    popup = BudgetPopup(app)
    popup.long_week_input_box.text = long_week_max

    popup.save_budget()

    assert app.budget_updates == []
    assert app.errors == ["Please enter a long week\nmax above $0."]


def test_budget_popup_weekly_mode_keeps_the_hidden_long_week_max(kivy_window):
    app = FakeApp(mode="weekly", long_week_max_history=[{"from": datetime(2020, 1, 5), "amount": 200.0}])
    popup = BudgetPopup(app)
    popup.long_week_input_box.text = "0"

    popup.save_budget()

    assert app.budget_updates == [({"mode": "weekly", "start_day": 15, "start_weekday": 0, "start_on": "day", "max_per": "week"}, None, 200.0)]


def test_budget_popup_saves_valid_settings(kivy_window):
    app = FakeApp()
    popup = BudgetPopup(app)
    popup.max_input_box.text = "175.5"
    popup.start_day_input_box.text = "20"

    popup.save_budget()

    assert app.budget_updates == [({"mode": "monthly", "start_day": 20, "start_weekday": 0, "start_on": "day", "max_per": "week"}, 175.5, None)]
    assert app.errors == []


def test_budget_popup_blank_max_means_no_limit(kivy_window):
    app = FakeApp()
    popup = BudgetPopup(app)
    popup.max_input_box.text = "   "

    popup.save_budget()

    assert app.budget_updates == [({"mode": "monthly", "start_day": 15, "start_weekday": 0, "start_on": "day", "max_per": "week"}, None, None)]


@pytest.mark.parametrize("start_day", ["0", "32", ""])
def test_budget_popup_rejects_invalid_start_day(kivy_window, start_day):
    app = FakeApp()
    popup = BudgetPopup(app)
    popup.start_day_input_box.text = start_day

    popup.save_budget()

    assert app.budget_updates == []
    assert len(app.errors) == 1
    assert popup.period_label.text == "Start day must be 1-31"


@pytest.mark.parametrize("weekly_max", ["0", "."])
def test_budget_popup_rejects_invalid_weekly_max(kivy_window, weekly_max):
    app = FakeApp()
    popup = BudgetPopup(app)
    popup.max_input_box.text = weekly_max

    popup.save_budget()

    assert app.budget_updates == []
    assert len(app.errors) == 1


def test_budget_popup_uses_number_keyboards(kivy_window):
    popup = BudgetPopup(FakeApp())

    assert popup.max_input_box.input_type == "number"
    assert popup.max_input_box.input_filter == "float"
    assert popup.start_day_input_box.input_type == "number"
    assert popup.start_day_input_box.input_filter == "int"
    assert popup.long_week_input_box.input_type == "number"
    assert popup.long_week_input_box.input_filter == "float"


## OPENING A WEEK ##

def test_tapping_week_row_opens_that_week(kivy_window):
    app = FakeApp(saved_amounts=[make_entry(12.0, datetime(2026, 9, 20))])
    screen = _history_screen(app)
    september = screen.carousel.slides[0]

    september.week_rows[2].dispatch("on_release")

    assert app.opened_weeks == [(datetime(2026, 9, 15), datetime(2026, 10, 15), 2)]


def test_refresh_can_open_on_a_specific_period(kivy_window):
    app = FakeApp(saved_amounts=[make_entry(12.0, datetime(2026, 8, 20))])
    screen = HistoryScreen(app, name="history")

    screen.refresh(now=NOW, open_start=datetime(2026, 9, 15))
    assert screen.carousel.index == 1

    screen.refresh(now=NOW, open_start=datetime(2026, 9, 1))  # No longer a period start #
    assert screen.carousel.index == 2


## CARRY-OVER POPUP ##

def _carry_span(amount=23.5):
    return {
        "start": WEEK_START,
        "end": WEEK_END,
        "spent": 150.0 - amount,
        "budget": 150.0,
        "carry_over": {"amount": amount, "over": amount < 0, "carried": False, "answered": False},
    }


def test_carry_over_popup_notes_last_week(kivy_window):
    from ui.budget.carry_over_popup import CarryOverPopup
    from ui.theme import GREEN

    popup = CarryOverPopup(FakeApp(), _carry_span(), {"start": WEEK_END}, mode="weekly")

    assert popup.title == "Under Budget"
    assert popup.message_label.text == (
        "You spent $126.50 of $150.00 last week.\n\nAdd the $23.50 you didn't spend to this week?"
    )
    assert popup.add_btn.text == "Add $23.50"
    assert tuple(popup.add_btn.fill_color) == GREEN
    assert popup.auto_dismiss is False


def test_carry_over_popup_offers_to_subtract_an_overspend(kivy_window):
    from ui.budget.carry_over_popup import CarryOverPopup

    popup = CarryOverPopup(FakeApp(), _carry_span(-30.0), {"start": WEEK_END}, mode="weekly")

    assert popup.title == "Over Budget"
    assert popup.message_label.text == (
        "You spent $180.00 of $150.00 last week.\n\nSubtract the $30.00 you went over from this week?"
    )
    assert popup.add_btn.text == "Subtract $30.00"


def test_carry_over_popup_shows_a_negative_budget_with_the_minus_first(kivy_window):
    from ui.budget.carry_over_popup import CarryOverPopup

    span = dict(_carry_span(-30.0), spent=0.0, budget=-30.0)
    popup = CarryOverPopup(FakeApp(), span, {"start": WEEK_END}, mode="weekly")

    assert popup.message_label.text.startswith("You spent $0.00 of -$30.00 last week.")


@pytest.mark.parametrize("amount, ending", [
    (80.0, "Add the $80.00 you didn't spend to this month? Each of its 4 weeks gets $20.00 more."),
    (-80.0, "Subtract the $80.00 you went over from this month? Each of its 4 weeks gets $20.00 less."),
])
def test_carry_over_popup_explains_the_monthly_split(kivy_window, amount, ending):
    from ui.budget.carry_over_popup import CarryOverPopup

    popup = CarryOverPopup(FakeApp(), _carry_span(amount), {"weeks": [{}] * 4}, mode="monthly")

    assert popup.message_label.text.endswith("last month.\n\n" + ending)


@pytest.mark.parametrize("button, carried", [("add_btn", True), ("no_btn", False)])
def test_carry_over_popup_records_the_answer(kivy_window, button, carried):
    from ui.budget.carry_over_popup import CarryOverPopup

    app = FakeApp()
    popup = CarryOverPopup(app, _carry_span(), {"start": WEEK_END}, mode="weekly")

    getattr(popup, button).dispatch("on_release")

    assert app.carry_over_choices == [(WEEK_START, WEEK_END, False, carried)]


## PERIOD TEXT, NAME COLORS AND ROW COLORS (PURE) ##

@pytest.mark.parametrize("weeks, weekly_max, text", [
    ([make_week([], weekly_max=None)], None, "Tap Budget to set a weekly max"),
    ([make_week([make_entry(40.0, WEEK_START)], now=datetime(2026, 10, 18))], 100.0, "This week: $15.00/day · 4 days left"),
    ([make_week([make_entry(130.0, WEEK_START)], now=datetime(2026, 10, 18))], 100.0, "This week: $30.00 over"),
    ([make_week([make_entry(40.0, WEEK_START)])], 100.0, "Under budget every week"),
    ([make_week([make_entry(40.0, WEEK_START)]), make_week([make_entry(130.0, WEEK_START)])], 100.0, "Over budget in 1 of 2 weeks"),
])
def test_summary_text(weeks, weekly_max, text):
    assert summary_text(weeks, weekly_max) == text


def test_with_name_colors_colors_each_total_without_changing_the_period():
    red = [0.9, 0.3, 0.3, 1]
    blue = [0.3, 0.6, 0.9, 1]
    period = {
        "start": WEEK_START,
        "retailers": [{"name": "Walmart", "amount": 5.0}],
        "brands": [{"name": "Lay's", "amount": 2.0}],
        "payment_methods": [{"name": "Visa", "amount": 7.0}],
    }

    colored = with_name_colors(period, {"retailer": [], "brand": [], "payment_method": [], **{"retailer": [{"name": "walmart", "color": red}], "payment_method": [{"name": "Visa", "color": blue}]}})

    assert colored["retailers"] == [{"name": "Walmart", "amount": 5.0, "color": red}]
    assert colored["brands"] == [{"name": "Lay's", "amount": 2.0, "color": None}]
    assert colored["payment_methods"] == [{"name": "Visa", "amount": 7.0, "color": blue}]
    assert colored["start"] == WEEK_START
    assert "color" not in period["retailers"][0]


def test_row_colors_over_budget_keeps_the_category_fill_with_a_heavy_border():
    fill, text_color, border_color, border_width = row_colors(make_week([make_entry(130.0, WEEK_START, FOOD)]))

    assert fill == FOOD["color"]
    assert (border_color, border_width) == ((0, 0, 0, 1), OVER_BORDER_WIDTH)


def test_row_colors_upcoming_week_is_see_through_and_dimmed():
    fill, text_color, border_color, border_width = row_colors(make_week([], now=datetime(2026, 10, 1)))

    assert (fill, text_color, border_width) == ((0, 0, 0, 0), UPCOMING_TEXT_COLOR, BORDER_WIDTH)


## MONTHLY MAX ##

def _monthly_max_app(amount=600.0, **kwargs):
    return FakeApp(
        max_per="month",
        weekly_max_history=[{"from": datetime(2020, 1, 15), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2020, 1, 15), "amount": 200.0}],
        monthly_max_history=[{"from": datetime(2020, 1, 15), "amount": amount}] if amount is not None else [],
        **kwargs
    )


def test_budget_popup_offers_a_weekly_or_monthly_max_in_monthly_mode_only(kivy_window):
    popup = BudgetPopup(FakeApp())

    assert popup.max_per_choice.value == "week"
    assert popup.max_per_row in popup.mode_section.children
    assert popup.max_input_box in popup.mode_section.children
    assert popup.monthly_max_input_box not in popup.mode_section.children

    popup.mode_choice.buttons["weekly"].dispatch("on_release")
    assert popup.max_per_row not in popup.mode_section.children


def test_budget_popup_with_a_monthly_max_shows_it_in_place_of_the_weekly_maxes(kivy_window):
    popup = BudgetPopup(_monthly_max_app())

    assert popup.max_per_choice.value == "month"
    assert popup.monthly_max_input_box.text == "600.00"
    assert popup.mode_section.children == [
        popup.start_day_input_box, popup.start_label, popup.start_on_row,
        popup.monthly_max_input_box, popup.monthly_max_label, popup.max_per_row
    ]
    assert "Long week" not in popup.period_label.text
    assert popup.mode_section.height == pytest.approx(
        sum(w.height for w in popup.mode_section.children) + popup.mode_section.spacing * 5
    )


def test_budget_popup_switching_to_a_monthly_max_saves_it_and_keeps_the_weekly_maxes(kivy_window):
    app = FakeApp(
        weekly_max_history=[{"from": datetime(2020, 1, 15), "amount": 150.0}],
        long_week_max_history=[{"from": datetime(2020, 1, 15), "amount": 200.0}]
    )
    popup = BudgetPopup(app)

    popup.max_per_choice.buttons["month"].dispatch("on_release")
    popup.max_input_box.text = "not a number"     # Hidden, so it's not checked #
    popup.monthly_max_input_box.text = "550"
    popup.save_budget()

    assert app.errors == []
    assert app.budget_updates == [({"mode": "monthly", "start_day": 15, "start_weekday": 0, "start_on": "day", "max_per": "month"}, 150.0, 200.0)]
    assert app.monthly_max_updates == [550.0]


def test_budget_popup_blank_monthly_max_means_no_limit(kivy_window):
    app = _monthly_max_app()
    popup = BudgetPopup(app)
    popup.monthly_max_input_box.text = ""
    popup.save_budget()

    assert app.monthly_max_updates == [None]


@pytest.mark.parametrize("text", ["0", "."])
def test_budget_popup_rejects_an_invalid_monthly_max(kivy_window, text):
    app = _monthly_max_app()
    popup = BudgetPopup(app)
    popup.monthly_max_input_box.text = text
    popup.save_budget()

    assert app.errors == ["Please enter a monthly\nmax above $0."]
    assert app.budget_updates == []


def test_budget_popup_switching_back_to_weekly_maxes_leaves_the_monthly_max(kivy_window):
    app = _monthly_max_app()
    popup = BudgetPopup(app)
    popup.max_per_choice.buttons["week"].dispatch("on_release")

    assert popup.max_input_box.text == "150.00"
    popup.save_budget()

    assert app.budget_updates[0][0]["max_per"] == "week"
    assert app.monthly_max_updates == ["kept"]


def test_period_header_with_a_monthly_max_shows_the_month_and_whats_left_per_day(kivy_window):
    app = _monthly_max_app(saved_amounts=[make_entry(100.0, datetime(2026, 10, 16), FOOD)])
    page = _history_screen(app).carousel.slides[-1]
    page.build()

    assert page.total_label.text == "$100.00 of $600.00 this month"
    # Oct 22 to Nov 15 is 24 days #
    assert page.summary_label.text == "This month: $20.83/day · 24 days left"
    assert [row.status_label.text for row in page.week_rows] == ["$500.00 left", "$500.00 left", "", ""]     # Upcoming weeks show none #


def test_period_header_with_a_monthly_max_but_none_set(kivy_window):
    page = _history_screen(_monthly_max_app(None)).carousel.slides[-1]
    page.build()

    assert page.total_label.text == "$0.00 spent"
    assert page.summary_label.text == "Tap Budget to set a monthly max"


@pytest.mark.parametrize("spent, status, text", [
    (700.0, "current", "This month: $100.00 over"),
    (700.0, "past", "Over budget by $100.00"),
    (100.0, "past", "Under budget this month"),
])
def test_month_summary_text(spent, status, text):
    from ui.history.history_screen import month_summary_text

    period = {"budget": 600.0, "left": 600.0 - spent, "status": status, "weeks": [], "end": WEEK_END}
    assert month_summary_text(period) == text


def test_carry_over_popup_does_not_split_a_month_with_a_monthly_max(kivy_window):
    from ui.budget.carry_over_popup import CarryOverPopup

    popup = CarryOverPopup(FakeApp(), _carry_span(80.0), {"weeks": [{}] * 4, "monthly_max": 600.0}, mode="monthly")

    assert popup.message_label.text.endswith("Add the $80.00 you didn't spend to this month?")
