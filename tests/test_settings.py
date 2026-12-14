import json
import time
from datetime import datetime

import pytest
from kivy.app import App
from kivy.clock import Clock

from helpers import build_app, make_entry
from core.storage import DEFAULT_APP_SETTINGS, decode_app_settings
from ui import theme


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def menu_button(app):
    from ui.buttons.menu_button import MenuButton

    return next(w for w in app.screen_manager.walk() if isinstance(w, MenuButton))


## SAVED SETTINGS ##

def test_settings_start_at_their_defaults():
    assert decode_app_settings(None) == DEFAULT_APP_SETTINGS
    assert DEFAULT_APP_SETTINGS == {
        "list_by": "week", "category_text": True, "category_opacity": 0.1, "color_scheme": "Forest", "match_budget": False,
        "all_budgets_start_on": "day", "all_budgets_start_weekday": 0, "all_budgets_four_week_start": None
    }


def test_settings_that_cant_be_used_keep_their_defaults_and_count_as_damaged():
    damaged = []
    raw = {"list_by": "day", "category_text": "yes", "category_opacity": "lots", "color_scheme": 3, "match_budget": True}
    assert decode_app_settings(raw, damaged) == {**DEFAULT_APP_SETTINGS, "match_budget": True}
    assert len(damaged) == 4


def test_settings_opacity_is_kept_in_range_and_unknown_keys_are_dropped():
    assert decode_app_settings({"category_opacity": 5, "extra": 1}) == {**DEFAULT_APP_SETTINGS, "category_opacity": 1}
    assert decode_app_settings({"category_opacity": 0})["category_opacity"] == 0.03


def test_settings_are_saved_and_loaded_again(app, tmp_path):
    app.change_app_settings(list_by="month", category_opacity=0.4)

    with open(tmp_path / "settings.json") as f:
        assert json.load(f)["list_by"] == "month"
    assert build_app(tmp_path).app_settings == {**DEFAULT_APP_SETTINGS, "list_by": "month", "category_opacity": 0.4}


## HAMBURGER MENU ##

def test_the_menu_button_opens_a_card_menu_with_settings(app):
    from ui.common.card_menu import CardMenu

    button = menu_button(app)
    button.open_menu()

    assert isinstance(button.menu, CardMenu)
    assert [row.label.text for row in button.menu.rows][-1] == "Settings"
    button.menu.dismiss(animation=False)


def test_picking_settings_opens_the_settings_screen_and_back_returns(app):
    button = menu_button(app)
    button.open_menu()
    button.menu.settings_row.dispatch("on_release")
    for _ in range(50):         # The screen changes once the menu has faded out #
        if app.screen_manager.current == "settings":
            break
        time.sleep(0.01)
        Clock.tick()

    assert app.screen_manager.current == "settings"
    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "main"


def test_the_settings_screen_scrolls(app):
    from kivy.uix.scrollview import ScrollView

    assert isinstance(app.settings_screen.scroll, ScrollView)
    assert app.settings_screen.scroll.do_scroll_y and not app.settings_screen.scroll.do_scroll_x


## WEEK BY WEEK OR THE WHOLE MONTH ##

def test_whole_month_lists_the_period_on_one_page(app):
    app.save_transactions([make_entry(5.0, datetime(2026, 12, 2)), make_entry(7.0, datetime(2026, 12, 20))])
    app.change_app_settings(list_by="month")
    app.update_display()

    slides = app.week_carousel.slides
    assert len(slides) == 1 and slides[0].whole_period
    assert (slides[0].start, slides[0].end) == app.week_carousel.period


def test_whole_month_info_panel_shows_the_current_week_at_first(app):
    now = datetime.now()
    app.update_budget({}, 100.0)
    app.save_transactions([make_entry(5.0, now), make_entry(7.0, now)])
    app.change_app_settings(list_by="month")
    app.update_display()

    start = app.week_carousel.current_week_start(now)
    assert app.spent_label.text == f"Week of {start:%b} {start.day}\nSpent: $12.00"
    assert app.left_label.text.startswith("Left:\n$88.00")
    assert app.trans_label.text == "Transactions: 2"


## ALL BUDGETS ALWAYS LISTS THE WHOLE MONTH ##

def test_all_budgets_lists_the_whole_month_while_budgets_stay_week_by_week(app):
    assert not app.week_carousel.whole_period

    app.show_all_budgets()
    assert app.week_carousel.whole_period and len(app.week_carousel.slides) == 1

    app.switch_budget(app.current_budget)
    assert not app.week_carousel.whole_period and len(app.week_carousel.slides) > 1


def test_all_budgets_stays_on_the_whole_month_whatever_show_transactions_is_set_to(app):
    app.change_app_settings(list_by="month")
    app.show_all_budgets()
    assert app.week_carousel.whole_period

    app.change_app_settings(list_by="week")
    assert app.week_carousel.whole_period and len(app.week_carousel.slides) == 1
    app.switch_budget(app.current_budget)
    assert not app.week_carousel.whole_period


def test_settings_has_no_all_budgets_choice(app):
    assert not hasattr(app.settings_screen, "all_budgets_list_by")
    assert "all_budgets_list_by" not in app.app_settings


## ALL BUDGETS' MONTHS ##

def _four_weeks(weekday=6):
    return {"all_budgets_start_on": "weekday", "all_budgets_start_weekday": weekday}


def test_all_budgets_four_week_months_are_read_back_and_unusable_ones_go_back_to_calendar_months():
    saved = {**_four_weeks(), "all_budgets_four_week_start": "2026-11-29 00:00:00"}
    damaged = []

    assert decode_app_settings(saved) == {**DEFAULT_APP_SETTINGS, **saved, "all_budgets_four_week_start": datetime(2026, 11, 29)}
    assert decode_app_settings({**saved, "all_budgets_four_week_start": "soon"}, damaged) == {
        **DEFAULT_APP_SETTINGS, "all_budgets_start_weekday": 6
    }
    assert decode_app_settings({"all_budgets_start_on": "fortnight", "all_budgets_start_weekday": True}, damaged) == DEFAULT_APP_SETTINGS
    assert len(damaged) == 4


def test_turning_on_all_budgets_four_week_months_starts_with_the_week_holding_the_1st():
    from core.storage import with_app_changes

    # Dec 1 is a Tuesday #
    changed = with_app_changes(DEFAULT_APP_SETTINGS, _four_weeks(), datetime(2026, 12, 13))
    assert changed["all_budgets_four_week_start"] == datetime(2026, 11, 29)

    # Other settings leave them where they are #
    later = with_app_changes(changed, {"color_scheme": "Ocean"}, datetime(2027, 3, 1))
    assert later["all_budgets_four_week_start"] == datetime(2026, 11, 29)


def test_all_budgets_follows_its_four_week_months_and_the_budgets_keep_their_own(app):
    from core.budget_periods import week_start

    app.show_all_budgets()
    app.change_app_settings(**_four_weeks())

    now = datetime.now()
    first = week_start(datetime(now.year, now.month, 1), 6)
    start, end = app.week_carousel.period
    assert app.budget_settings["start_on"] == "weekday" and app.budget_settings["weekly_max_history"] == []
    assert (end - start).days == 28 and start.weekday() == 6
    assert (start - first).days % 28 == 0
    assert app.budgets[0]["settings"]["start_on"] == "day"

    app.switch_budget(app.budgets[0]["name"])
    assert app.week_carousel.period[0].day == 1


def test_all_budgets_four_week_months_are_saved_and_loaded_again(app, tmp_path):
    app.change_app_settings(**_four_weeks())
    saved = app.app_settings["all_budgets_four_week_start"]

    reloaded = build_app(tmp_path)
    reloaded.show_all_budgets()

    assert reloaded.app_settings["all_budgets_four_week_start"] == saved
    assert reloaded.week_carousel.period[0].weekday() == 6


def test_other_settings_dont_make_all_budgets_history_again(app):
    app.show_all_budgets()
    settings = app.budget_settings

    app.change_app_settings(color_scheme="Ocean")

    assert app.budget_settings is settings


def test_the_settings_screen_shows_the_weekday_only_for_four_week_months(app):
    app.open_settings()
    screen = app.settings_screen
    assert screen.all_start_on.value == "day"
    assert screen.all_weekday.parent is None
    assert screen.all_budgets_hint.text == "Each month runs from the 1st to its last day."

    screen.all_start_on.buttons["weekday"].dispatch("on_release")
    screen.all_weekday.buttons[6].dispatch("on_release")

    assert app.app_settings["all_budgets_start_on"] == "weekday"
    assert app.app_settings["all_budgets_start_weekday"] == 6
    children = screen.content.children
    assert children.index(screen.all_weekday) == children.index(screen.all_start_on) - 1     # Just under it #
    assert "This month:" in screen.all_budgets_hint.text

    screen.all_start_on.buttons["day"].dispatch("on_release")

    assert screen.all_weekday.parent is None


## WEEK DIVIDERS IN THE WHOLE MONTH ##

DEC_WEEKS = [(datetime(2026, 12, d), datetime(2026, 12, d + 7)) for d in (1, 8, 15)] + [(datetime(2026, 12, 22), datetime(2027, 1, 1))]


def pair(index, day):
    return (index, make_entry(1.0, datetime(2026, 12, day, 12)))


def test_month_sections_list_every_week_newest_first_whatever_the_sort():
    from ui.transactions.week_carousel import month_sections

    # Sorted largest first; each week keeps that order, and the weeks still run newest to oldest #
    pairs = [(1, make_entry(9.0, datetime(2026, 12, 9))), (2, make_entry(4.0, datetime(2026, 12, 2))),
             (0, make_entry(3.0, datetime(2026, 12, 10)))]
    sections = month_sections(pairs, DEC_WEEKS, datetime(2027, 1, 5))

    # A week with nothing in it is still there, with its divider #
    assert [(start.day, [index for index, _ in week]) for start, _, week in sections] == [(22, []), (15, []), (8, [1, 0]), (1, [2])]


def test_month_sections_leave_out_weeks_that_havent_started():
    from ui.transactions.week_carousel import month_sections

    sections = month_sections([], DEC_WEEKS, datetime(2026, 12, 10, 20))
    assert [start.day for start, _, _ in sections] == [8, 1]


def test_scroll_y_for_puts_the_week_at_the_top():
    from ui.transactions.week_carousel import scroll_y_for

    spans = [("a", 0, 100), ("b", 100, 400), ("c", 400, 500)]
    assert scroll_y_for(spans, "a", 200) == 1
    assert scroll_y_for(spans, "b", 200) == pytest.approx(1 - 100 / 300)
    assert scroll_y_for(spans, "c", 200) == 0          # As far down as it goes #
    assert scroll_y_for(spans, "c", 600) == 1          # Everything fits #


def test_divider_text_names_the_start_of_the_week():
    from ui.transactions.week_carousel import divider_text

    now = datetime(2026, 12, 10)
    assert divider_text(*DEC_WEEKS[1], now, 3) == "This Week · Dec 8 – 14"
    assert divider_text(*DEC_WEEKS[0], now, 2) == "Dec 1 – 7"
    assert divider_text(*DEC_WEEKS[0], now, 0) == "Dec 1 – 7 · No transactions"
    assert divider_text(datetime(2026, 12, 29), datetime(2027, 1, 5), now, 1) == "Dec 29 – Jan 4"


def test_majority_week_is_the_one_taking_up_most_of_the_screen():
    from ui.transactions.week_carousel import majority_week

    spans = [("a", 0, 100), ("b", 100, 400), ("c", 400, 450)]
    assert majority_week(spans, 0, 150) == "a"
    assert majority_week(spans, 60, 150) == "b"
    assert majority_week(spans, 300, 150) == "b"     # 100 of b showing, 50 of c #
    assert majority_week(spans, 360, 90) == "c"      # 40 of b showing, 50 of c #


def test_the_month_list_has_a_divider_above_each_week(app):
    now = datetime.now()
    app.save_transactions([make_entry(5.0, now)])
    app.change_app_settings(list_by="month")

    from core.budget_periods import period_weeks

    data = app.week_carousel.current_slide.rv.data
    dividers = [row for row in data if row.get("viewclass") == "WeekDivider"]
    started = [start for start, _ in period_weeks(*app.week_carousel.period) if start <= now]
    assert len(dividers) == len(started)
    assert data[0]["text"].startswith("This Week")
    assert "viewclass" not in data[1] and data[1]["amount_text"] == "$5.00"


def test_the_month_list_opens_scrolled_to_this_week(app):
    from kivy.clock import Clock

    now = datetime.now()
    app.save_transactions([make_entry(1.0, now)] + [make_entry(2.0, app.week_carousel.period[0]) for _ in range(20)])
    app.change_app_settings(list_by="month")
    page = app.week_carousel.current_slide
    page.rv.height = 300
    app.show_current_week()
    Clock.tick()

    assert page.visible_week == app.week_carousel.current_week_start(now)


def test_scrolling_to_another_week_changes_the_info_panel(app):
    from datetime import timedelta

    app.update_budget({}, 100.0)
    now = datetime.now()
    week_start = app.week_carousel.current_week_start(now)
    if week_start == app.week_carousel.period[0]:
        pytest.skip("Needs an earlier week this month")
    earlier = week_start - timedelta(days=2)
    app.save_transactions([make_entry(1.0, now)] + [make_entry(2.0, earlier) for _ in range(20)])
    app.change_app_settings(list_by="month")

    page = app.week_carousel.current_slide
    page.rv.height = 300
    page.rv.scroll_y = 0        # The bottom: the earlier week's long list #
    assert page.visible_week != week_start
    assert app.trans_label.text == "Transactions: 20"


def test_going_back_to_week_by_week_brings_the_weeks_back(app):
    app.change_app_settings(list_by="month")
    app.change_app_settings(list_by="week")

    assert len(app.week_carousel.slides) >= 4
    assert not any(page.whole_period for page in app.week_carousel.slides)


def test_a_week_opened_from_history_is_still_a_week(app):
    from core.budget_periods import period_bounds, period_weeks

    app.change_app_settings(list_by="month")
    start, end = period_bounds(datetime.now(), app.budget_settings)
    app.open_week(start, end, 0)

    assert len(app.week_screen.carousel.slides) == len(period_weeks(start, end))


## CATEGORY TEXT ##

def test_rows_use_the_category_opacity_from_settings(app):
    app.save_transactions([make_entry(5.0, datetime.now())])
    app.change_app_settings(category_opacity=0.5)
    app.update_display()

    assert app.week_carousel.current_slide.rv.data[0]["category_opacity"] == 0.5


def test_turning_category_text_off_hides_it(app):
    app.save_transactions([make_entry(5.0, datetime.now())])
    app.change_app_settings(category_text=False)

    assert app.week_carousel.current_slide.rv.data[0]["category_opacity"] == 0


def test_the_entry_row_draws_its_category_at_its_opacity(kivy_window):
    from ui.transactions.entry_row import EntryRow

    row = EntryRow()
    row.category_opacity = 0.42
    assert row.category_label.opacity == 0.42


def test_the_slider_is_off_while_category_text_is(app):
    app.change_app_settings(category_text=False)
    app.open_settings()

    assert app.settings_screen.opacity_slider.disabled
    assert app.settings_screen.preview.category_opacity == 0


## COLOR SCHEMES ##

def test_forest_is_the_apps_original_colors():
    assert theme.named_scheme("Forest") == theme.FOREST_SCHEME
    assert theme.named_scheme("Not a scheme") == theme.FOREST_SCHEME


def test_every_scheme_keeps_the_forest_lightness():
    import colorsys

    for name in theme.SCHEME_NAMES:
        for role, color in theme.named_scheme(name).items():
            forest = theme.FOREST_SCHEME[role]
            assert colorsys.rgb_to_hls(*color[:3])[1] == pytest.approx(colorsys.rgb_to_hls(*forest[:3])[1])


def test_a_gray_budget_color_makes_a_gray_scheme():
    import colorsys

    scheme = theme.scheme_from_color((0.5, 0.5, 0.5, 1))
    assert all(colorsys.rgb_to_hls(*color[:3])[2] == pytest.approx(0) for color in scheme.values())


def test_picking_a_scheme_recolors_the_screens_and_buttons(app):
    ocean = theme.named_scheme("Ocean")
    app.change_app_settings(color_scheme="Ocean")

    assert tuple(menu_button(app).fill_color) == pytest.approx(ocean["bar"])
    assert tuple(app.title_label.fill_color) == pytest.approx(ocean["bar"])
    assert tuple(menu_button(app).menu.card_color.rgba) == pytest.approx(ocean["card"])


def test_new_popups_use_the_scheme(app):
    from ui.buttons.flat_button import wide_button
    from ui.buttons.rounded_button import RoundedButton

    app.change_app_settings(color_scheme="Plum")
    plum = theme.named_scheme("Plum")
    assert tuple(RoundedButton().fill_color) == pytest.approx(plum["accent"])
    assert tuple(wide_button("Save", lambda: None).fill_color) == pytest.approx(plum["accent"])


def test_matching_the_budget_uses_its_color_and_all_budgets_uses_the_picked_scheme(app):
    app.create_budget("Trip", color=(0.9, 0.3, 0.3, 1))
    app.change_app_settings(match_budget=True, color_scheme="Ocean")

    assert theme.scheme == theme.scheme_from_color((0.9, 0.3, 0.3, 1))
    app.show_all_budgets()
    assert theme.scheme == theme.named_scheme("Ocean")


def test_a_budget_without_a_color_uses_the_picked_scheme(app):
    app.change_app_settings(match_budget=True, color_scheme="Amber")

    assert theme.scheme == theme.named_scheme("Amber")


def test_switching_budgets_changes_the_colors(app):
    first = app.current_budget
    app.create_budget("Trip", color=(0.3, 0.4, 0.9, 1), show=False)
    app.change_app_settings(match_budget=True)

    app.switch_budget("Trip")
    assert theme.scheme == theme.scheme_from_color((0.3, 0.4, 0.9, 1))
    app.switch_budget(first)
    assert theme.scheme == theme.FOREST_SCHEME


def test_the_settings_screen_saves_what_is_tapped(app):
    app.open_settings()
    screen = app.settings_screen

    screen.list_by.value = "month"
    next(swatch for swatch in screen.swatches if swatch.name == "Rose").dispatch("on_release")
    screen.match_budget.active = True

    assert app.app_settings["list_by"] == "month"
    assert app.app_settings["color_scheme"] == "Rose"
    assert app.app_settings["match_budget"] is True
    assert [swatch.name for swatch in screen.swatches if swatch.picked] == ["Rose"]


## FOUND IN THE FINAL CHECK ##

def test_a_slider_move_isnt_lost_when_another_setting_is_tapped_right_after(app):
    app.open_settings()
    screen = app.settings_screen

    screen.opacity_slider.value = 0.6       # Its save waits a moment #
    next(swatch for swatch in screen.swatches if swatch.name == "Ocean").dispatch("on_release")

    assert app.app_settings["category_opacity"] == 0.6
    assert app.app_settings["color_scheme"] == "Ocean"
    assert screen.opacity_slider.value == pytest.approx(0.6)


def test_an_open_lists_accent_buttons_follow_a_budget_recolored_under_them(app):
    from ui.budget.budget_list_popup import BudgetListPopup

    app.create_budget("Trip", color=(0.3, 0.4, 0.9, 1))
    app.change_app_settings(match_budget=True)
    popup = BudgetListPopup(app)

    app.edit_budget("Trip", "Trip", (0.9, 0.3, 0.3, 1))

    assert tuple(popup.new_btn.fill_color) == pytest.approx(theme.scheme_from_color((0.9, 0.3, 0.3, 1))["accent"])


def test_a_short_current_week_shows_in_the_panel_with_the_list_at_the_top(app):
    from datetime import timedelta
    from kivy.clock import Clock

    now = datetime.now()
    start = app.week_carousel.current_week_start(now)
    if start == app.week_carousel.period[0]:
        pytest.skip("Needs an earlier week this month")
    app.save_transactions([make_entry(1.0, now)] + [make_entry(2.0, start - timedelta(days=1)) for _ in range(30)])
    app.change_app_settings(list_by="month")
    page = app.week_carousel.current_slide
    page.rv.height = 600
    page.rv.scroll_y = 1
    Clock.tick()

    assert page.visible_week == start                   # At the top, this week, however short #
    page.rv.scroll_y = 0
    assert page.visible_week == page.spans[-1][0]       # At the bottom, the month's first week #


def test_a_transaction_dated_in_a_week_that_hasnt_started_still_shows_in_the_whole_month():
    from ui.transactions.week_carousel import month_sections

    weeks = [(datetime(2026, 12, d), datetime(2026, 12, d + 7)) for d in (1, 8, 15)] + [(datetime(2026, 12, 22), datetime(2027, 1, 1))]
    future = (0, make_entry(5.0, datetime(2026, 12, 20)))
    sections = month_sections([future], weeks, datetime(2026, 12, 10))

    assert [start.day for start, _, _ in sections] == [15, 8, 1]       # Its week is kept; the empty one after it isn't #
