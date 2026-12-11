import json
import time
from datetime import datetime

import pytest

from kivy.clock import Clock
from kivy.metrics import dp
from kivy.tests.common import UnitTestTouch

import ui.transactions.advanced_section as advanced_section
from ui.buttons.flat_button import PLAIN_COLOR
from ui.transactions.add_transaction_popup import AddTransactionPopup
from ui.transactions.advanced_section import AdvancedSection
from ui.transactions.edit_transaction_popup import EditTransactionPopup
from helpers import FakeFormApp


@pytest.fixture
def opened_pickers(monkeypatch):
    # Records which picker would open instead of opening it #
    opened = []

    class FakePicker:
        def __init__(self, app, kind, on_select, on_rename=None):
            self.kind, self.on_select, self.on_rename = kind, on_select, on_rename
            self.on_dismiss = None
            opened.append(self)

        def bind(self, on_dismiss):
            self.on_dismiss = on_dismiss

        def open(self):
            pass

        def dismiss(self):
            self.on_dismiss(self)

    monkeypatch.setattr(advanced_section, "NameSelectPopup", FakePicker)
    return opened


def settle(seconds=0):
    # Runs Kivy's clock so layouts (and, given time, animations) finish #
    end = time.monotonic() + seconds
    while True:
        Clock.tick()
        if time.monotonic() >= end:
            break
        time.sleep(0.01)
    for _ in range(10):
        Clock.tick()


def tap(widget):
    touch = UnitTestTouch(widget.center_x, widget.center_y)
    touch.touch_down()
    touch.touch_up()


def save_button(popup):
    return next(w for w in popup.content.walk() if getattr(w, "text", None) == "Save")


def opened_add_popup(tmp_path):
    popup = AddTransactionPopup(FakeFormApp(tmp_path))
    popup.open(animation=False)
    settle()
    return popup


## CLOSED BY DEFAULT ##

def test_add_popup_starts_with_advanced_closed(tmp_path, kivy_window):
    popup = AddTransactionPopup(FakeFormApp(tmp_path))

    assert popup.advanced.expanded is False
    assert popup.advanced.reveal.height == 0
    assert popup.advanced.choices == {"retailer": None, "brand": None, "payment_method": None}


def test_retailer_and_brand_start_unpicked_with_no_default(tmp_path, kivy_window):
    popup = AddTransactionPopup(FakeFormApp(tmp_path))

    assert popup.advanced.choice_btns["retailer"].text == "Select Retailer/Platform"
    assert popup.advanced.choice_btns["brand"].text == "Select Brand/Creator"


def test_hidden_retailer_and_brand_cant_be_tapped(tmp_path, kivy_window, opened_pickers):
    popup = opened_add_popup(tmp_path)

    for btn in popup.advanced.choice_btns.values():
        tap(btn)

    assert opened_pickers == []


## OPENING ADVANCED ##

def test_tapping_advanced_slides_retailer_and_brand_open(tmp_path, kivy_window):
    popup = opened_add_popup(tmp_path)

    tap(popup.advanced.toggle_btn)
    settle(advanced_section.OPEN_DURATION + 0.1)

    assert popup.advanced.expanded is True
    assert popup.advanced.reveal.height == popup.advanced.open_height


def test_tapping_advanced_again_closes_it(tmp_path, kivy_window):
    popup = opened_add_popup(tmp_path)

    tap(popup.advanced.toggle_btn)
    settle(advanced_section.OPEN_DURATION + 0.1)
    tap(popup.advanced.toggle_btn)
    settle(advanced_section.OPEN_DURATION + 0.1)

    assert popup.advanced.expanded is False
    assert popup.advanced.reveal.height == 0


@pytest.mark.parametrize("animate", [False, True])
def test_opening_and_closing_advanced_keeps_the_popup_centered(tmp_path, kivy_window, animate):
    popup = opened_add_popup(tmp_path)
    center, height = popup.center_y, popup.height
    assert center == pytest.approx(kivy_window.center[1])

    popup.advanced.set_expanded(True, animate=animate)
    settle(advanced_section.OPEN_DURATION + 0.1 if animate else 0)

    assert popup.height == pytest.approx(height + popup.advanced.open_height)
    assert popup.center_y == pytest.approx(center)

    popup.advanced.set_expanded(False, animate=animate)
    settle(advanced_section.OPEN_DURATION + 0.1 if animate else 0)

    assert popup.height == pytest.approx(height)
    assert popup.center_y == pytest.approx(center)


def test_retailer_and_brand_open_between_advanced_and_save(tmp_path, kivy_window):
    popup = opened_add_popup(tmp_path)
    popup.advanced.set_expanded(True, animate=False)
    settle()

    toggle, save = popup.advanced.toggle_btn, save_button(popup)
    retailer, brand = popup.advanced.choice_btns["retailer"], popup.advanced.choice_btns["brand"]

    assert toggle.y > retailer.top > retailer.y > brand.top > brand.y > save.top
    assert save.y >= popup.y


def test_open_retailer_and_brand_can_be_tapped(tmp_path, kivy_window, opened_pickers):
    popup = opened_add_popup(tmp_path)
    popup.advanced.set_expanded(True, animate=False)
    settle()

    tap(popup.advanced.choice_btns["retailer"])
    tap(popup.advanced.choice_btns["brand"])

    assert [picker.kind for picker in opened_pickers] == ["retailer", "brand"]


@pytest.mark.parametrize("expanded", [False, True])
def test_save_sits_under_advanced_with_room_to_tap_each(tmp_path, kivy_window, expanded):
    popup = opened_add_popup(tmp_path)
    popup.advanced.set_expanded(expanded, animate=False)
    settle()

    above_save = popup.advanced.choice_btns["brand"] if expanded else popup.advanced.toggle_btn
    save = save_button(popup)

    assert above_save.y - save.top >= dp(16)
    assert save.height >= dp(44) and popup.advanced.toggle_btn.height >= dp(44)


def test_tall_popup_moves_up_instead_of_running_off_the_screen(tmp_path, kivy_window):
    popup = opened_add_popup(tmp_path)
    popup.advanced.set_expanded(True, animate=False)
    popup.advanced.height += kivy_window.height     # Taller than the screen can fit below its usual top #
    settle()

    assert popup.y >= 0


## PICKING ##

def test_picking_shows_the_name_on_its_button(tmp_path, kivy_window):
    section = AdvancedSection(FakeFormApp(tmp_path))

    section.set_choice("retailer", "Walmart")
    section.set_choice("brand", "Lay's")

    assert section.choice_btns["retailer"].text == "Retailer/Platform: Walmart"
    assert section.choice_btns["brand"].text == "Brand/Creator: Lay's"


def test_picking_no_retailer_clears_it(tmp_path, kivy_window):
    section = AdvancedSection(FakeFormApp(tmp_path), retailer="Walmart")

    section.set_choice("retailer", None)

    assert section.choices["retailer"] is None
    assert section.choice_btns["retailer"].text == "Select Retailer/Platform"


def test_picker_choice_lands_on_the_right_field(tmp_path, kivy_window, opened_pickers):
    section = AdvancedSection(FakeFormApp(tmp_path))

    section.open_picker("brand")
    opened_pickers[-1].on_select("Lay's")

    assert section.choices == {"retailer": None, "brand": "Lay's", "payment_method": None}


def test_renaming_the_picked_name_keeps_it_picked(tmp_path, kivy_window, opened_pickers):
    section = AdvancedSection(FakeFormApp(tmp_path), retailer="Walmrat")

    section.open_picker("retailer")
    opened_pickers[-1].on_rename("Walmrat", "Walmart")
    opened_pickers[-1].on_rename("Target", "Tarjay")

    assert section.choices["retailer"] == "Walmart"


def test_picked_names_show_their_color_like_a_category(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_names = {"retailer": [], "brand": [], "payment_method": [], **{"retailer": [{"name": "Target", "color": [0.9, 0.3, 0.3, 1]}], "brand": [{"name": "Lay's", "color": None}]}}
    section = AdvancedSection(app, retailer="Target", brand="Lay's")
    retailer_btn, brand_btn = section.choice_btns["retailer"], section.choice_btns["brand"]

    assert list(retailer_btn.fill_color) == [0.9, 0.3, 0.3, 1]
    assert tuple(retailer_btn.color) == (1, 1, 1, 1)
    assert tuple(brand_btn.fill_color) == PLAIN_COLOR        # No color picked: plain button look

    section.set_choice("retailer", None)
    assert tuple(retailer_btn.fill_color) == PLAIN_COLOR


def test_a_color_changed_in_the_list_shows_once_it_closes(tmp_path, kivy_window, opened_pickers):
    app = FakeFormApp(tmp_path)
    app.saved_names = {"retailer": [], "brand": [], "payment_method": [], **{"retailer": [{"name": "Target", "color": None}], "brand": []}}
    section = AdvancedSection(app, retailer="Target")

    section.open_picker("retailer")
    app.saved_names["retailer"] = [{"name": "Target", "color": [0.3, 0.6, 0.9, 1]}]
    opened_pickers[-1].dismiss()

    assert list(section.choice_btns["retailer"].fill_color) == [0.3, 0.6, 0.9, 1]


## SAVING ##

def test_add_saves_no_retailer_or_brand_when_none_are_picked(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(app)
    popup.amount_input_box.text = "5"

    popup.save()

    assert app.saved_amounts[0]["retailer"] is None
    assert app.saved_amounts[0]["brand"] is None


def test_add_saves_the_picked_retailer_and_brand(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(app)
    popup.amount_input_box.text = "4.29"
    popup.advanced.set_choice("retailer", "Walmart")
    popup.advanced.set_choice("brand", "Lay's")

    popup.save()

    assert app.saved_amounts[0]["retailer"] == "Walmart"
    assert app.saved_amounts[0]["brand"] == "Lay's"
    with open(app.transactions_file) as f:
        saved = json.load(f)[0]
    assert (saved["retailer"], saved["brand"]) == ("Walmart", "Lay's")


## EDITING ##

def make_entry(**details):
    return {"amount": 4.29, "timestamp": datetime(2026, 10, 20, 12, 0), "category": None, "note": None, **details}


@pytest.mark.parametrize("details, expanded", [
    ({}, False),
    ({"retailer": None, "brand": None}, False),
    ({"retailer": "Walmart", "brand": None}, True),
    ({"retailer": None, "brand": "Lay's"}, True),
])
def test_edit_opens_advanced_only_when_the_transaction_has_a_retailer_or_brand(tmp_path, kivy_window, details, expanded):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [make_entry(**details)]

    popup = EditTransactionPopup(app, 0)

    assert popup.advanced.expanded is expanded
    assert popup.advanced.reveal.height == (popup.advanced.open_height if expanded else 0)


def test_edit_shows_the_transactions_retailer_brand_and_payment_method(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [{**make_entry(retailer="Walmart", brand="Lay's"), "payment_method": "Visa"}]

    popup = EditTransactionPopup(app, 0)

    assert popup.advanced.choices == {"retailer": "Walmart", "brand": "Lay's", "payment_method": "Visa"}
    assert popup.advanced.choice_btns["retailer"].text == "Retailer/Platform: Walmart"
    assert popup.advanced.choice_btns["payment_method"].text == "Payment Method: Visa"


def test_edit_opens_advanced_for_a_payment_method_alone(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [{**make_entry(), "payment_method": "Cash"}]

    popup = EditTransactionPopup(app, 0)

    assert popup.advanced.expanded is True


def test_payment_method_is_saved_with_the_transaction(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(app)
    popup.amount_input_box.text = "5"
    popup.advanced.set_choice("payment_method", "Visa")

    popup.save()

    assert app.saved_amounts[0]["payment_method"] == "Visa"
    with open(app.transactions_file) as f:
        assert json.load(f)[0]["payment_method"] == "Visa"


def test_edit_changes_the_payment_method(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [{**make_entry(), "payment_method": "Visa"}]
    popup = EditTransactionPopup(app, 0)
    popup.advanced.set_choice("payment_method", "Cash")

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert app.saved_amounts[0]["payment_method"] == "Cash"


def test_edit_opened_with_advanced_sits_where_add_would_after_opening_it(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [make_entry(retailer="Walmart")]
    add = opened_add_popup(tmp_path)
    add.advanced.set_expanded(True, animate=False)
    settle()

    edit = EditTransactionPopup(app, 0)
    edit.open(animation=False)
    settle()

    assert edit.top == pytest.approx(add.top)
    assert edit.height == pytest.approx(add.height)


def test_edit_saves_changed_and_cleared_details(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [make_entry(retailer="Walmart", brand="Lay's")]
    popup = EditTransactionPopup(app, 0)
    popup.advanced.set_choice("retailer", "Target")
    popup.advanced.set_choice("brand", None)

    popup.amount_input_box.text = "4.29"
    popup.note_input_box.text = ""
    popup.save()

    assert app.saved_amounts[0]["retailer"] == "Target"
    assert app.saved_amounts[0]["brand"] is None


def test_edit_of_an_older_transaction_without_details_saves_none(tmp_path, kivy_window):
    app = FakeFormApp(tmp_path)
    app.saved_amounts = [make_entry()]
    popup = EditTransactionPopup(app, 0)

    popup.amount_input_box.text = "6"
    popup.note_input_box.text = ""
    popup.save()

    assert app.saved_amounts[0]["retailer"] is None
    assert app.saved_amounts[0]["brand"] is None
