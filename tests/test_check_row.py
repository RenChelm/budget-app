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


## LOOK: THE COLOR SCHEME'S ACCENT, NO GLOW ##

def test_the_box_is_drawn_in_the_color_schemes_accent_once_ticked(kivy_window):
    from ui import theme
    from ui.inputs.check_box import EMPTY_FILL

    row = CheckRow("Include in budget")
    box = row.checkbox
    assert tuple(box.color)[3] == 0                     # Kivy's own image (and its glow) isn't shown #
    assert tuple(box.fill_color.rgba) == pytest.approx(theme.color("accent"))
    assert box.check_color.rgba[3] == 1

    row.active = False
    assert tuple(box.fill_color.rgba) == pytest.approx(EMPTY_FILL)
    assert box.check_color.rgba[3] == 0


def test_the_box_follows_the_color_scheme_as_it_changes(kivy_window):
    from ui import theme

    box = CheckRow("Include in budget").checkbox
    theme.set_scheme(theme.named_scheme("Rose"))
    assert tuple(box.fill_color.rgba) == pytest.approx(theme.named_scheme("Rose")["accent"])


## SLIDERS: THE SAME ACCENT, NO GLOW ##

def test_the_slider_knob_and_filled_track_are_the_color_schemes_accent(kivy_window):
    from kivy.uix.image import Image
    from ui import theme
    from ui.inputs.themed_slider import ThemedSlider

    slider = ThemedSlider(min=0, max=1, value=0.5)
    assert all(child.opacity == 0 for child in slider.children if isinstance(child, Image))     # Kivy's knob and glow #
    assert slider.background_width == 0
    assert tuple(slider.knob_color.rgba) == pytest.approx(theme.color("accent"))

    theme.set_scheme(theme.named_scheme("Ocean"))
    assert tuple(slider.fill_color.rgba) == pytest.approx(theme.named_scheme("Ocean")["accent"])


def test_the_slider_knob_sits_on_its_value(kivy_window):
    from ui.inputs.themed_slider import KNOB_RADIUS, ThemedSlider

    slider = ThemedSlider(min=0, max=1, value=0.25, size=(200, 36), pos=(0, 0))
    assert slider.knob.pos[0] + KNOB_RADIUS == pytest.approx(slider.value_pos[0])
    slider.value = 1
    assert slider.knob.pos[0] + KNOB_RADIUS == pytest.approx(slider.value_pos[0])
