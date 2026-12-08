import pytest

from kivy.core.text import Label as CoreLabel

from ui.common.stretched_text import StretchedText, ink_bounds, shrink_steps, stretched_rect, text_texture

LONG_NAME = "Household Supplies, Repairs and Home Improvement Projects"


def inked_edges(texture):
    # Whether any letter pixel touches the (left, bottom, right, top) edge of the texture #
    width, height = texture.size
    alpha = texture.pixels[3::4]
    rows = [alpha[y * width:(y + 1) * width] for y in range(height)]
    columns = [alpha[x::width] for x in (0, width - 1)]
    return any(columns[0]), any(rows[0]), any(columns[1]), any(rows[-1])


## WHERE THE LETTERS ARE ##

def test_ink_bounds_skip_the_room_fonts_leave_around_a_line(kivy_window):
    label = CoreLabel(text="T", font_size=100)
    label.refresh()

    x, y, width, height = ink_bounds(label.texture)

    assert y > 0 and y + height < label.texture.height
    assert 0 <= x and x + width <= label.texture.width


def test_stretched_rect_puts_the_letters_exactly_on_the_box():
    # Letters 100x50 inside a 200x100 texture, starting 20 across and 10 up #
    pos, size = stretched_rect((200, 100), (20, 10, 100, 50), pos=(5, 7), size=(300, 70))

    assert pos == pytest.approx((5 - 20 * 3, 7 - 10 * 1.4))
    assert size == pytest.approx((200 * 3, 100 * 1.4))


## SHRINKING IN STEPS ##

def test_shrink_steps_at_most_halve_each_way_and_end_on_the_size():
    steps = shrink_steps((1000, 300), (100, 70))

    assert steps[-1] == (100, 70)
    for (width, height), (next_width, next_height) in zip([(1000, 300)] + steps, steps):
        assert next_width >= width / 2 and next_height >= height / 2


def test_shrink_steps_take_one_step_when_already_the_size():
    # The one step still cuts the letters out of the room around them #
    assert shrink_steps((100, 70), (100, 70)) == [(100, 70)]


## STRETCHED TEXT ##

@pytest.mark.parametrize("text", ["Gas", LONG_NAME])
def test_texture_is_exactly_the_widgets_pixels_with_nothing_blended(kivy_window, text):
    widget = StretchedText(text=text, pos=(10, 20), size=(300, 70))

    assert widget.texture.size == (300, 70)
    assert (widget.texture.mag_filter, widget.texture.min_filter) == ("nearest", "nearest")
    assert (tuple(widget.rect.pos), tuple(widget.rect.size)) == ((10, 20), (300, 70))


@pytest.mark.parametrize("text", ["Gas", "Food", LONG_NAME])
def test_letters_reach_all_four_edges(kivy_window, text):
    texture = text_texture(text, "Roboto", 300, 70)

    assert inked_edges(texture) == (True, True, True, True)


def test_letters_follow_the_widget_when_it_moves(kivy_window):
    widget = StretchedText(text="Food", pos=(0, 0), size=(300, 70))
    widget.pos = (40, 500)

    assert tuple(widget.rect.pos) == (40, 500)


def test_same_text_and_size_reuse_one_texture(kivy_window):
    assert text_texture("Food", "Roboto", 300, 70) is text_texture("Food", "Roboto", 300, 70)


def test_changing_the_font_redraws_the_text(kivy_window):
    widget = StretchedText(text="Food", size=(300, 70))
    before = widget.texture
    widget.font_name = "RobotoMono-Regular"

    assert widget.texture is not before
    assert widget.texture is text_texture("Food", "RobotoMono-Regular", 300, 70)


def test_padding_leaves_room_between_the_letters_and_each_edge(kivy_window):
    # [left, top, right, bottom] #
    widget = StretchedText(text="Food", pos=(10, 20), size=(300, 70), padding=[1, 2, 3, 4])

    assert widget.texture.size == (300 - 1 - 3, 70 - 2 - 4)
    assert tuple(widget.rect.pos) == (10 + 1, 20 + 4)


def test_blank_text_draws_nothing(kivy_window):
    widget = StretchedText(text="Food", size=(300, 70))
    widget.text = "  "

    assert tuple(widget.rect.size) == (0, 0)


def test_color_changes_the_letters(kivy_window):
    widget = StretchedText(text="Food", size=(300, 70))
    widget.color = [0, 0, 0, 1]

    assert list(widget.color_instruction.rgba) == [0, 0, 0, 1]
