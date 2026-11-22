import pytest

from kivy.tests.common import UnitTestTouch

from ui.inputs.check_row import CheckRow


@pytest.fixture
def check_row(kivy_window):
    row = CheckRow("Include in budget")
    row.size_hint_x = None
    row.pos = (0, 0)
    row.size = (300, 40)
    row.do_layout()
    kivy_window.add_widget(row)
    yield row
    kivy_window.remove_widget(row)


def tap(x, y):
    touch = UnitTestTouch(x, y)
    touch.touch_down()
    touch.touch_up()


def test_starts_ticked_unless_told_otherwise(kivy_window):
    assert CheckRow("Include in budget").active is True
    assert CheckRow("Include in budget", active=False).checkbox.active is False


def test_tapping_the_label_ticks_and_unticks_the_box(check_row):
    label = check_row.label

    tap(*label.center)
    assert (check_row.active, check_row.checkbox.active) == (False, False)

    tap(*label.center)
    assert (check_row.active, check_row.checkbox.active) == (True, True)


def test_tapping_the_box_toggles_it_once(check_row):
    tap(*check_row.checkbox.center)

    assert (check_row.active, check_row.checkbox.active) == (False, False)
