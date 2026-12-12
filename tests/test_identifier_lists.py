import time

import pytest

from kivy.app import App
from kivy.clock import Clock

import ui.identifiers.identifier_lists as identifier_lists
from helpers import build_app


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


@pytest.fixture
def opened_menus(monkeypatch):
    # Records which list would open (and how) instead of opening it #
    opened = []

    class FakeMenu:
        def __init__(self, *args, **kwargs):
            self.args, self.kwargs = args, kwargs

        def open(self):
            opened.append(self)

        def bind(self, **events):
            self.events = events

    class FakeCategories(FakeMenu):
        pass

    class FakeNames(FakeMenu):
        pass

    monkeypatch.setattr(identifier_lists, "CategorySelectPopup", FakeCategories)
    monkeypatch.setattr(identifier_lists, "NameSelectPopup", FakeNames)
    return opened


def menu_button(app):
    from ui.buttons.menu_button import MenuButton

    return next(w for w in app.screen_manager.walk() if isinstance(w, MenuButton))


def opened_menu(app):
    button = menu_button(app)
    button.open_menu()
    for _ in range(5):
        Clock.tick()
    return button.menu


def test_the_main_page_has_no_identifiers_button(app):
    texts = [getattr(w, "text", None) for w in app.screen_manager.walk()]
    assert "Identifiers" not in texts and "Add" in texts


def test_the_app_menu_lists_budgets_then_the_identifiers_then_import_and_settings(app):
    menu = opened_menu(app)

    assert [row.label.text for row in menu.rows] == [
        "Budgets", "Categories", "Retailers/Platforms", "Brands/Creators", "Payment Methods", "Import CSV", "Settings"
    ]
    menu.dismiss(animation=False)


def test_the_app_menu_fits_every_row(app):
    menu = opened_menu(app)
    menu.card.do_layout()

    for row in menu.rows:
        assert menu.y <= row.y and row.top <= menu.top
    menu.dismiss(animation=False)


@pytest.mark.parametrize("position, menu, args", [
    (0, "FakeCategories", ()),
    (1, "FakeNames", ("retailer",)),
    (2, "FakeNames", ("brand",)),
    (3, "FakeNames", ("payment_method",)),
])
def test_each_identifier_opens_its_list_for_managing(app, opened_menus, position, menu, args):
    opened_menu(app).identifier_rows[position].dispatch("on_release")

    assert len(opened_menus) == 1
    assert type(opened_menus[0]).__name__ == menu
    assert opened_menus[0].args == (app, *args)
    assert opened_menus[0].kwargs == {}     # No category button or on_select, so it manages instead of picks #


def test_choosing_a_list_keeps_the_menu_open_under_it(app, opened_menus, kivy_window):
    menu = opened_menu(app)

    menu.identifier_rows[1].dispatch("on_release")
    settle_fade()

    assert menu._is_open and menu in kivy_window.children and not menu.closing
    assert len(opened_menus) == 1
    menu.dismiss(animation=False)


def test_the_menu_stays_showing_a_little_darker_under_a_list_opened_from_it(app, kivy_window):
    from ui.common.card_look import OVER_MENU_DIM
    from ui.identifiers.category_select_popup import CategorySelectPopup

    menu = opened_menu(app)
    menu.identifier_rows[0].dispatch("on_release")
    settle_fade()

    popup = next(w for w in kivy_window.children if isinstance(w, CategorySelectPopup))
    assert popup.dim_color.a == pytest.approx(OVER_MENU_DIM)     # The menu (and screen) a little darker under it #

    popup.dismiss(animation=False)


@pytest.mark.parametrize("how", ["dismiss", "back key"])
def test_backing_out_of_a_list_from_the_menu_closes_the_menu_too(app, kivy_window, how):
    from ui.identifiers.category_select_popup import CategorySelectPopup

    menu = opened_menu(app)
    menu.identifier_rows[0].dispatch("on_release")
    settle_fade()
    popup = next(w for w in kivy_window.children if isinstance(w, CategorySelectPopup))

    if how == "dismiss":
        popup.dismiss()
    else:
        kivy_window.dispatch("on_keyboard", 27, 0, None, [])
    settle_fade()

    assert not popup._is_open and not menu._is_open
    assert menu not in kivy_window.children
    assert app.screen_manager.current == "main"


def test_budgets_keeps_the_menu_open_too(app, kivy_window, monkeypatch):
    from ui.budget.budget_list_popup import BudgetListPopup

    opened = []
    monkeypatch.setattr(BudgetListPopup, "open", lambda self: opened.append(self))
    menu = opened_menu(app)
    menu.budgets_row.dispatch("on_release")
    settle_fade()

    assert len(opened) == 1 and menu._is_open and not menu.closing
    opened[0].dispatch("on_dismiss")        # Closing it closes the menu too #
    settle_fade()
    assert not menu._is_open


def test_settings_closes_the_menu_before_the_screen_changes(app, kivy_window):
    menu = opened_menu(app)
    seen = []
    app.screen_manager.bind(current=lambda manager, screen: seen.append((screen, menu._is_open, menu in kivy_window.children)))

    menu.settings_row.dispatch("on_release")
    assert app.screen_manager.current == "main"         # Not while the menu is still fading out #
    settle_fade()

    assert seen == [("settings", False, False)]         # The menu was already gone when it changed #


def settle_fade():
    end = time.monotonic() + 0.5     # Long enough for a menu that's closing to finish fading out #
    while time.monotonic() < end:
        Clock.tick()
        time.sleep(0.01)


def test_a_quick_second_tap_on_a_menu_row_opens_only_one_list(app, opened_menus):
    menu = opened_menu(app)

    menu.identifier_rows[0].dispatch("on_release")
    menu.identifier_rows[0].dispatch("on_release")
    menu.identifier_rows[1].dispatch("on_release")

    assert len(opened_menus) == 1
    menu.dismiss(animation=False)


def test_the_menu_opens_lists_again_once_the_last_one_is_closed(app, kivy_window):
    from ui.identifiers.category_select_popup import CategorySelectPopup

    button = next(w for w in app.screen_manager.walk() if type(w).__name__ == "MenuButton")
    for _ in range(2):
        button.open_menu()
        settle_fade()
        button.menu.identifier_rows[0].dispatch("on_release")
        settle_fade()
        popup = next(w for w in kivy_window.children if isinstance(w, CategorySelectPopup))
        popup.dismiss()
        settle_fade()
        assert button.opened is None and not button.menu._is_open
