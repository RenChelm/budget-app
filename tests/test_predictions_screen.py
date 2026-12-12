from datetime import datetime, timedelta

import pytest
from kivy.app import App

from helpers import build_app, make_entry

FOOD = {"name": "Food", "color": [1, 0.6, 0.2, 1]}


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def card_lines(card):
    return {row.label.text: row.value.text for row in card.rows}


## THE STATISTICS BUTTON'S POPUP ##

def test_the_statistics_button_opens_a_popup_with_both_choices(app, kivy_window):
    from ui.history.spending_popup import SpendingPopup

    app.screen_manager.get_screen("main").history_btn.dispatch("on_release")
    popup = next(w for w in kivy_window.children if isinstance(w, SpendingPopup))

    assert [popup.history_btn.text, popup.predictions_btn.text] == ["Spending History", "Predicted Spending"]
    assert app.screen_manager.current == "main"         # Nothing opens until one's picked #
    popup.dismiss(animation=False)


@pytest.mark.parametrize("button, screen", [("history_btn", "history"), ("predictions_btn", "predictions")])
def test_each_choice_closes_the_popup_and_opens_its_screen(app, button, screen):
    popup = app.open_spending_popup()
    getattr(popup, button).dispatch("on_release")

    assert app.screen_manager.current == screen
    assert app.on_back_key(None, 27) is True
    assert app.screen_manager.current == "main"


## THE PREDICTED SPENDING SCREEN ##

def test_a_card_for_every_budget_a_to_z(app):
    app.create_budget("Trip", show=False)
    app.create_budget("errands", show=False)
    app.open_predictions()

    assert [card.budget["name"] for card in app.predictions_screen.cards] == ["Budget", "errands", "Trip"]


def test_a_budget_with_nothing_spent_says_so(app):
    app.open_predictions()
    card = app.predictions_screen.cards[0]

    assert card.rows == []
    assert card.hint_label.text == "No spending yet to predict from."


def test_a_card_shows_this_month_against_the_max_and_past_months(app):
    now = datetime.now()
    start = app.week_carousel.period[0]
    app.update_budget({}, 100.0)
    app.save_transactions([
        make_entry(300.0, start - timedelta(days=5), FOOD),        # Last month #
        make_entry(20.0, now, FOOD),
    ])
    app.open_predictions()
    card = app.predictions_screen.cards[0]
    lines = card_lines(card)

    assert lines["Spent so far"].startswith("$20.00 · ")
    assert "Predicted this month" in lines and "Max" in lines
    assert "Predicted left" in lines or "Predicted over by" in lines
    assert lines["Predicted next month"] == "$300.00"
    assert card.hint_label.text == "From the last 1 month"

    # How past months went is on Spending History instead #
    assert not {"Monthly average", "Trend", "Biggest category"} & lines.keys()


## SPENDING HISTORY'S PAST MONTHS SECTION ##

def test_history_pages_show_how_the_months_before_them_went(app):
    start = app.week_carousel.period[0]
    app.save_transactions([
        make_entry(300.0, start - timedelta(days=40), FOOD),
        make_entry(100.0, start - timedelta(days=5), FOOD),
        make_entry(20.0, datetime.now(), FOOD),
    ])
    app.open_history()
    pages = app.history_screen.carousel.slides
    current = pages[-1]
    current.build()

    rows = {row.label.text: row.value.text for row in current.past_section.rows}
    assert current.past_section.children[-1].text.startswith("Past ") and current.past.get("months") >= 2
    assert rows["Monthly average"] == f"${current.past['average']:.2f}"
    assert "Trend" in rows and rows["Biggest category"].startswith("Food · ")

    pages[0].build()
    assert pages[0].past_section is None            # Nothing before the first month #


def test_the_screen_follows_changes_while_its_open(app):
    app.open_predictions()
    app.save_transactions([make_entry(5.0, datetime.now(), FOOD)])
    app.update_display()

    assert card_lines(app.predictions_screen.cards[0])["Spent so far"].startswith("$5.00 · ")
