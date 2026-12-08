import time

import pytest

from kivy.clock import Clock
from kivy.uix.modalview import ModalView

import main
import ui.identifiers.identifiers_popup as identifiers_popup
from ui.identifiers.identifiers_popup import IdentifiersPopup
from ui.buttons.rounded_button import RoundedButton


class FakeApp:
    def __init__(self):
        self.saved_categories = []
        self.saved_names = {"retailer": [], "brand": []}


@pytest.fixture(autouse=True)
def close_popups(kivy_window):
    yield
    for widget in list(kivy_window.children):
        if isinstance(widget, ModalView):
            widget.dismiss(animation=False)


@pytest.fixture
def opened_menus(monkeypatch):
    # Records which list would open (and how) instead of opening it #
    opened = []

    class FakeMenu:
        def __init__(self, *args, **kwargs):
            self.args, self.kwargs = args, kwargs

        def open(self):
            opened.append(self)

    class FakeCategories(FakeMenu):
        pass

    class FakeNames(FakeMenu):
        pass

    monkeypatch.setattr(identifiers_popup, "CategorySelectPopup", FakeCategories)
    monkeypatch.setattr(identifiers_popup, "NameSelectPopup", FakeNames)
    return opened


def opened_identifiers_popup(app):
    popup = IdentifiersPopup(app)
    popup.open(animation=False)
    for _ in range(5):
        Clock.tick()
    return popup


def test_lists_categories_retailers_brands_and_payment_methods_in_that_order(kivy_window):
    popup = IdentifiersPopup(FakeApp())

    buttons = [w for w in reversed(popup.content.children)]
    assert [b.text for b in buttons] == ["Categories", "Retailers/Platforms", "Brands/Creators", "Payment Methods"]
    assert all(isinstance(b, RoundedButton) for b in buttons)
    assert popup.title == "Identifiers"


@pytest.mark.parametrize("key, menu, args", [
    ("categories", "FakeCategories", ()),
    ("retailers", "FakeNames", ("retailer",)),
    ("brands", "FakeNames", ("brand",)),
    ("payment_methods", "FakeNames", ("payment_method",)),
])
def test_each_choice_opens_its_list_for_managing(kivy_window, opened_menus, key, menu, args):
    app = FakeApp()
    popup = IdentifiersPopup(app)

    popup.buttons[key].dispatch("on_release")

    assert len(opened_menus) == 1
    assert type(opened_menus[0]).__name__ == menu
    assert opened_menus[0].args == (app, *args)
    assert opened_menus[0].kwargs == {}     # No category button or on_select, so it manages instead of picks #


def test_choosing_closes_it_so_closing_the_list_goes_back_to_the_main_page(kivy_window, opened_menus):
    popup = opened_identifiers_popup(FakeApp())

    assert popup._is_open

    popup.buttons["retailers"].dispatch("on_release")
    end = time.monotonic() + 0.5     # Lets it finish fading out #
    while time.monotonic() < end:
        Clock.tick()
        time.sleep(0.01)

    assert not popup._is_open
    assert popup not in kivy_window.children


def test_fits_its_three_buttons(kivy_window):
    popup = opened_identifiers_popup(FakeApp())

    assert popup.height < kivy_window.height / 2
    for btn in popup.buttons.values():
        assert popup.y < btn.y and btn.top < popup.top


def test_main_page_identifiers_button_opens_it(tmp_path, kivy_window, monkeypatch):
    opened = []
    monkeypatch.setattr(main, "IdentifiersPopup", lambda app: type("Stub", (), {"open": lambda self: opened.append(app)})())
    app = main.BudgetApp()
    app._user_data_dir = str(tmp_path)
    root = app.build()

    texts = [getattr(w, "text", None) for w in root.walk()]
    assert "Identifiers" in texts and "Categories" not in texts

    next(w for w in root.walk() if getattr(w, "text", None) == "Identifiers").dispatch("on_release")

    assert opened == [app]
