import pytest

from kivy.tests.common import UnitTestTouch

import ui.inputs.text_box as text_box
from ui.inputs.text_box import TextBox


@pytest.fixture
def focused_box(kivy_window, monkeypatch):
    # Kivy's own touch handling isn't under test; it needs a fully laid-out box #
    monkeypatch.setattr(text_box.TextInput, "on_touch_down", lambda self, touch: True)

    box = TextBox(size_hint=(None, None), size=(200, 40), pos=(0, 0))
    kivy_window.add_widget(box)
    box.focus = True
    box.focus_changes = []
    box.bind(focus=lambda inst, focused: box.focus_changes.append(focused))
    yield box
    box.focus = False
    kivy_window.remove_widget(box)


def tap(box):
    box.on_touch_down(UnitTestTouch(box.center_x, box.center_y))


def test_tap_on_android_reopens_a_hidden_keyboard(focused_box, monkeypatch):
    monkeypatch.setattr(text_box, "platform", "android")
    monkeypatch.setattr(text_box, "keyboard_visible", lambda: False)

    tap(focused_box)

    assert focused_box.focus_changes == [False, True]
    assert focused_box.focus is True


def test_tap_while_keyboard_is_open_leaves_it_alone(focused_box, monkeypatch):
    monkeypatch.setattr(text_box, "platform", "android")
    monkeypatch.setattr(text_box, "keyboard_visible", lambda: True)

    tap(focused_box)

    assert focused_box.focus_changes == []


def test_tap_on_desktop_leaves_focus_alone(focused_box, monkeypatch):
    monkeypatch.setattr(text_box, "platform", "linux")
    monkeypatch.setattr(text_box, "keyboard_visible", lambda: False)

    tap(focused_box)

    assert focused_box.focus_changes == []


def test_text_boxes_that_open_the_keyboard_all_use_text_box(tmp_path, kivy_window):
    from datetime import datetime
    from types import SimpleNamespace

    from ui.transactions.add_transaction_popup import AddTransactionPopup
    from ui.transactions.edit_transaction_popup import EditTransactionPopup
    from ui.identifiers.category_edit_popup import CategoryEditPopup
    from ui.identifiers.name_select_popup import NameSelectPopup
    from ui.inputs.number_input import NumberInput

    app = SimpleNamespace(
        saved_amounts=[{"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}],
        budgets=[{"name": "Budget", "settings": {}}],
        current_budget="Budget",
        default_budget="Budget",
        saved_names={"retailer": [], "brand": [], "payment_method": []}
    )

    assert issubclass(NumberInput, TextBox)
    assert isinstance(AddTransactionPopup(app).note_input_box, TextBox)
    edit_boxes = [w for w in EditTransactionPopup(app, 0).content.walk() if getattr(w, "hint_text", "") == "Enter Note (Optional)"]
    assert len(edit_boxes) == 1 and isinstance(edit_boxes[0], TextBox)

    names_app = SimpleNamespace(saved_names={"retailer": [], "brand": []})
    for kind in ("retailer", "brand"):
        assert isinstance(NameSelectPopup(names_app, kind, on_select=print).search_input, TextBox)
    assert isinstance(CategoryEditPopup(SimpleNamespace(saved_colors=[]), on_save=print, label="Retailer/Platform", color_optional=True).name_input, TextBox)
