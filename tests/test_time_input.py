from datetime import datetime, time

import pytest

from kivy.clock import Clock
from kivy.tests.common import UnitTestTouch

import ui.inputs.time_input as time_input
from ui.inputs.time_input import TimeInput
from ui.inputs import picker_input


## PARSING ##

def test_blank_means_no_time(kivy_window):
    assert TimeInput().parse_time() is None
    assert TimeInput(text="   ").parse_time() is None


def test_time_shows_in_readable_format_and_parses_back(kivy_window):
    box = TimeInput(moment=time(18, 45))

    assert box.text == "06:45 PM"
    assert box.parse_time() == time(18, 45)


@pytest.mark.parametrize("text, expected", [
    ("6:45 pm", time(18, 45)),
    ("6:45PM", time(18, 45)),
    ("6 am", time(6, 0)),
    ("18:45", time(18, 45)),
    ("12:00 AM", time(0, 0)),
])
def test_typed_times_are_accepted(kivy_window, text, expected):
    assert TimeInput(text=text).parse_time() == expected


@pytest.mark.parametrize("text", ["noon-ish", "25:00", "13:00 PM"])
def test_text_that_isnt_a_time_is_rejected(kivy_window, text):
    with pytest.raises(ValueError, match="valid time"):
        TimeInput(text=text).parse_time()


def test_untouched_time_keeps_its_seconds(kivy_window):
    # The field only shows minutes; saving an edit shouldn't drop the seconds and move the transaction #
    box = TimeInput(moment=time(18, 45, 12, 345))

    assert box.parse_time() == time(18, 45, 12, 345)


def test_changed_time_has_no_seconds(kivy_window):
    box = TimeInput(moment=time(18, 45, 12, 345))
    box.text = "07:10 PM"

    assert box.parse_time() == time(19, 10)


## CLEARING THE FIELD ##

def test_cleared_time_reverts_to_what_it_was(kivy_window):
    box = TimeInput(moment=time(18, 45))

    box.focus = True
    box.text = ""
    box.focus = False

    assert box.parse_time() == time(18, 45)


def test_field_that_started_blank_stays_blank(kivy_window):
    box = TimeInput()

    box.focus = True
    box.focus = False

    assert box.parse_time() is None


## ANDROID TIME PICKER ##

@pytest.fixture
def fake_android(monkeypatch):
    shown = []
    monkeypatch.setattr(picker_input, "platform", "android")
    monkeypatch.setattr(time_input, "_TimeSetListener", lambda callback: callback, raising=False)
    monkeypatch.setattr(time_input, "_show_time_picker", lambda initial, listener: shown.append((initial, listener)), raising=False)
    return shown


@pytest.fixture
def placed_box(kivy_window):
    box = TimeInput(size_hint=(None, None), size=(200, 40), pos=(0, 0))
    kivy_window.add_widget(box)
    yield box
    kivy_window.remove_widget(box)


def test_tap_on_android_opens_picker_on_now_instead_of_keyboard(placed_box, fake_android):
    before = datetime.now().time()
    touch = UnitTestTouch(100, 20)
    touch.touch_down()
    touch.touch_up()

    assert len(fake_android) == 1
    assert before <= fake_android[0][0] <= datetime.now().time()
    assert placed_box.focus is False


def test_picker_opens_on_the_time_already_entered(placed_box, fake_android):
    placed_box.set_time(time(9, 30))

    placed_box.open_picker()

    assert fake_android[0][0] == time(9, 30)


def test_picking_a_time_fills_the_field(placed_box, fake_android):
    placed_box.open_picker()
    _, on_time_set = fake_android[0]

    on_time_set(21, 5)
    Clock.tick()  # The picker answers on Android's UI thread; the text is set on Kivy's #

    assert placed_box.text == "09:05 PM"
    assert placed_box.parse_time() == time(21, 5)


def test_tap_on_desktop_is_handled_as_typing(placed_box, fake_android, monkeypatch):
    from kivy.uix.textinput import TextInput

    monkeypatch.setattr(picker_input, "platform", "linux")
    monkeypatch.setattr(TextInput, "on_touch_down", lambda self, touch: "typing")

    assert placed_box.on_touch_down(UnitTestTouch(100, 20)) == "typing"
    assert fake_android == []
