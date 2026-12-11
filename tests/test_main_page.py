from datetime import datetime

import pytest

from kivy.app import App
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

from helpers import build_app, make_entry
from ui import theme
from ui.main_page import PANEL_ALPHA, SQUARE_SIZE


@pytest.fixture
def app(tmp_path, kivy_window):
    # On the window (a phone's size), so the page is laid out like it is in the app #
    instance = build_app(tmp_path)
    App._running_app = instance
    root = instance.screen_manager.parent
    kivy_window.add_widget(root)
    yield instance
    kivy_window.remove_widget(root)


def laid_out(app):
    from kivy.clock import Clock

    for _ in range(10):
        Clock.tick()
    return app.screen_manager.get_screen("main")


def test_the_transactions_run_to_the_bottom_of_the_page(app):
    page = laid_out(app)
    carousel = app.week_carousel

    assert carousel.y == pytest.approx(page.y)
    assert carousel.top == pytest.approx(app.title_label.parent.y)      # Right under the top bar #


def test_there_are_no_grey_lines_on_the_page(app):
    from ui.theme import LIGHT_GRAY

    page = laid_out(app)
    assert not [w for w in page.walk() if any(
        getattr(i, "rgba", None) == list(LIGHT_GRAY) for i in w.canvas.before.children)]


def test_the_buttons_and_stats_float_over_the_list(app):
    page = laid_out(app)
    main = app.week_carousel.parent

    # Added after the list, so they're drawn over it and get taps first #
    assert main.children.index(page.floating) < main.children.index(app.week_carousel)
    for widget in (page.history_btn, page.add_btn, page.stats_panel):
        assert app.week_carousel.collide_widget(widget)


def test_spending_history_and_add_are_rounded_squares_in_the_corners(app):
    page = laid_out(app)

    assert page.history_btn.size == page.add_btn.size == [SQUARE_SIZE, SQUARE_SIZE]
    assert page.history_btn.x < page.stats_panel.x < page.stats_panel.right < page.add_btn.x
    assert page.history_btn.y == pytest.approx(page.add_btn.y) == pytest.approx(page.stats_panel.y)


def test_the_stats_have_a_see_through_backdrop_in_the_schemes_card_color(app):
    page = laid_out(app)
    backdrop = page.stats_panel.canvas.before.children[0]

    assert tuple(backdrop.rgba) == pytest.approx(theme.faded(theme.color("card"), PANEL_ALPHA))
    assert 0 < backdrop.a < 1


def test_the_stats_are_at_least_as_tall_as_the_buttons_and_grow_upward(app):
    page = laid_out(app)
    bottom = page.stats_panel.y
    assert page.stats_panel.height >= SQUARE_SIZE

    app.update_budget({}, 100.0)        # Adds the left/over lines #
    app.save_transactions([make_entry(500.0, datetime.now())])
    app.update_display()
    laid_out(app)

    assert page.stats_panel.height > SQUARE_SIZE
    assert page.stats_panel.y == pytest.approx(bottom)


def test_the_list_ends_with_room_for_what_floats_over_it(app):
    page = laid_out(app)
    list_page = app.week_carousel.current_slide

    assert app.week_carousel.bottom_space == pytest.approx(page.floating.height)
    assert list_page.layout.padding[3] == pytest.approx(page.floating.height)


@pytest.fixture
def rows_under_the_buttons(app, monkeypatch):
    # Enough transactions that rows run under the buttons and stats; returns the rows opened for editing #
    edited = []
    monkeypatch.setattr(app, "open_edit_window", edited.append)
    app.save_transactions([make_entry(float(i + 1), datetime.now()) for i in range(20)])
    app.update_display()
    laid_out(app)
    return edited


def tap(x, y):
    # The week pages and lists wait a moment to tell a tap from a swipe, so the clock runs until they've decided #
    from kivy.clock import Clock

    touch = UnitTestTouch(x, y)
    touch.touch_down()
    touch.touch_up()
    for _ in range(10):
        Clock.tick()


def test_taps_on_the_stats_dont_reach_the_transaction_under_them(app, rows_under_the_buttons):
    page = laid_out(app)

    tap(*page.stats_panel.center)
    assert rows_under_the_buttons == []

    tap(page.stats_panel.center_x, app.week_carousel.top - dp(80))      # A row with nothing over it #
    assert len(rows_under_the_buttons) == 1


def test_taps_between_the_buttons_and_stats_go_through_to_the_list(app, rows_under_the_buttons):
    page = laid_out(app)

    tap((page.history_btn.right + page.stats_panel.x) / 2, page.history_btn.center_y)
    assert len(rows_under_the_buttons) == 1


def test_spending_history_and_add_have_a_darker_outline_in_the_schemes_accent(app):
    from ui.main_page import SQUARE_BORDER_SHADE, SQUARE_BORDER_WIDTH

    page = laid_out(app)
    theme.set_scheme(theme.named_scheme("Ocean"))       # Follows the scheme as it changes #
    accent = theme.color("accent")

    for button in (page.history_btn, page.add_btn):
        assert tuple(button.fill_color) == pytest.approx(accent)
        assert tuple(button.border_color) == pytest.approx((*(c * SQUARE_BORDER_SHADE for c in accent[:3]), 1))
        assert button.border_width == SQUARE_BORDER_WIDTH
