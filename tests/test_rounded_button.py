import pytest

from kivy.graphics import RoundedRectangle

from ui.theme import BORDER_RADIUS, MINT
from ui.buttons.rounded_button import PRESSED_SHADE, RoundedButton



def test_corners_are_rounded_as_much_as_the_entry_rows(kivy_window):
    button = RoundedButton(fill_color=MINT)

    assert [tuple(corner) for corner in button.bg_rect.radius] == [(BORDER_RADIUS, BORDER_RADIUS)] * 4


def test_buttons_own_square_background_is_hidden(kivy_window):
    button = RoundedButton(fill_color=MINT)

    assert tuple(button.background_color) == (0, 0, 0, 0)
    assert button.background_normal == "" and button.background_down == ""


def test_rounded_background_follows_the_button(kivy_window):
    button = RoundedButton(fill_color=MINT)

    button.pos = (12, 30)
    button.size = (90, 91)

    assert tuple(button.bg_rect.pos) == (12, 30)
    assert tuple(button.bg_rect.size) == (90, 91)


def test_fills_with_its_color_and_darkens_while_pressed(kivy_window):
    button = RoundedButton(fill_color=MINT)
    assert tuple(button.fill_instruction.rgba) == pytest.approx(MINT)

    button.state = "down"
    r, g, b, a = MINT
    assert tuple(button.fill_instruction.rgba) == pytest.approx((r * PRESSED_SHADE, g * PRESSED_SHADE, b * PRESSED_SHADE, a))

    button.state = "normal"
    assert tuple(button.fill_instruction.rgba) == pytest.approx(MINT)


def test_main_pages_two_buttons_are_rounded_squares(tmp_path, kivy_window):
    import main

    app = main.BudgetApp()
    app._user_data_dir = str(tmp_path)
    root = app.build()

    labels = {"Spending\nHistory", "Add"}
    buttons = [w for w in root.walk() if getattr(w, "text", None) in labels]
    assert len(buttons) == 2
    assert all(isinstance(button, RoundedButton) for button in buttons)
    assert all(button.width == button.height for button in buttons)
    assert all(tuple(button.fill_color) == pytest.approx(MINT) for button in buttons)
    assert all(any(isinstance(i, RoundedRectangle) for i in button.canvas.before.children) for button in buttons)


def test_has_no_border_unless_given_a_color(kivy_window):
    button = RoundedButton(fill_color=MINT)

    assert tuple(button.border_instruction.rgba) == (0, 0, 0, 0)


def test_border_follows_the_button_inside_its_edges_and_darkens_with_it(kivy_window):
    border = (0.2, 0.3, 0.25, 1)
    button = RoundedButton(fill_color=MINT, border_color=border)
    button.pos = (10, 20)
    button.size = (100, 40)

    inset = button.border_width / 2
    assert button.border_rect == pytest.approx((10 + inset, 20 + inset, 100 - 2 * inset, 40 - 2 * inset))
    assert tuple(button.border_instruction.rgba) == pytest.approx(border)

    button.state = "down"
    assert tuple(button.border_instruction.rgba) == pytest.approx((0.2 * PRESSED_SHADE, 0.3 * PRESSED_SHADE, 0.25 * PRESSED_SHADE, 1))
