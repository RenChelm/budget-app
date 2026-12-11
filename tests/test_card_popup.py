import pytest

from kivy.graphics import Color, InstructionGroup

from ui import theme
from ui.common.card_popup import CardPopup


## THE POPUP FRAME ##

@pytest.mark.parametrize("module, name", [
    ("ui.common.expanding_popup", "ExpandingPopup"),
    ("ui.identifiers.search_list_popup", "SearchListPopup"),
    ("ui.budget.carry_over_popup", "CarryOverPopup"),
])
def test_every_kind_of_popup_is_a_card_popup(module, name):
    import importlib

    assert issubclass(getattr(importlib.import_module(module), name), CardPopup)


def test_the_card_is_drawn_under_the_content_and_hides_kivys_own_box(kivy_window):
    popup = CardPopup(title="Hi")

    # Kivy adds the content's drawing to the popup's canvas, so a card there would cover it #
    assert popup.card.rect in popup.canvas.before.children
    assert tuple(popup.background_color) == (0, 0, 0, 0)
    assert tuple(popup.overlay_color)[3] == 0       # Drawn under the card instead #


def test_the_card_is_the_schemes_card_color_with_a_faint_accent_outline(kivy_window):
    from ui.common.card_look import CARD_BORDER_ALPHA

    theme.set_scheme(theme.named_scheme("Ocean"))
    popup = CardPopup(title="Hi")

    assert tuple(popup.card.color.rgba) == pytest.approx(theme.color("card"))
    assert tuple(popup.card.border_color.rgba) == pytest.approx(theme.faded(theme.color("accent"), CARD_BORDER_ALPHA))


def test_the_screen_behind_dims_as_the_popup_opens(kivy_window):
    from ui.common.card_look import OVERLAY_COLOR

    popup = CardPopup(title="Hi")
    popup.open(animation=False)

    assert popup.dim_color.a == pytest.approx(OVERLAY_COLOR[3])
    assert tuple(popup.dim.size) == tuple(kivy_window.size)
    popup.dismiss(animation=False)


def test_the_card_follows_the_popup(kivy_window):
    popup = CardPopup(title="Hi", size_hint=(None, None), size=(200, 100), pos=(10, 20))

    assert tuple(popup.card.rect.pos) == (10, 20) and tuple(popup.card.rect.size) == (200, 100)


## BUTTONS ##

def test_popup_buttons_are_rounded_with_a_plain_look_when_they_have_no_color(kivy_window):
    from ui.buttons.flat_button import PLAIN_COLOR, flat_button
    from ui.buttons.rounded_button import RoundedButton

    plain = flat_button("Cancel", None, lambda: None)
    red = flat_button("Delete", theme.RED, lambda: None)

    assert isinstance(plain, RoundedButton) and tuple(plain.fill_color) == PLAIN_COLOR
    assert tuple(red.fill_color) == theme.RED


## TEXT FIELDS ##

@pytest.fixture(params=["text_box", "date_input"])
def field(request, kivy_window):
    if request.param == "text_box":
        from ui.inputs.text_box import TextBox
        return TextBox(text="hello")
    from ui.inputs.date_input import DateInput
    return DateInput()


def test_fields_have_light_text_on_a_dark_rounded_box(field):
    from ui.inputs.field_look import HINT_COLOR, TEXT_COLOR

    assert tuple(field.foreground_color) == TEXT_COLOR
    assert tuple(field.hint_text_color) == HINT_COLOR
    assert tuple(field.background_color) == (0, 0, 0, 0)     # Kivy's white box is hidden #


def test_the_fields_box_is_drawn_first_so_the_text_keeps_its_color(field):
    # Kivy's drawing ends with the text's color; a box added after it would draw the text in the box's color #
    before = field.canvas.before.children
    assert isinstance(before[0], InstructionGroup)
    colors = [instruction for instruction in before if isinstance(instruction, Color)]
    assert colors[-1].rgba == list(field.foreground_color if field.text else field.hint_text_color)


def test_a_field_is_outlined_in_the_accent_while_typed_in(field):
    from ui.inputs.field_look import FIELD_BORDER

    outline = [i for i in field.canvas.before.children[0].children if isinstance(i, Color)][1]
    assert tuple(outline.rgba) == FIELD_BORDER
    field.focus = True
    assert tuple(outline.rgba) == pytest.approx(theme.color("accent"))
    field.focus = False


## POPUPS OPENED FROM ANOTHER ##

def test_a_popup_opened_over_another_leaves_it_undimmed(kivy_window):
    from ui.common.card_look import OVERLAY_COLOR

    first, second = CardPopup(title="First"), CardPopup(title="Second", size_hint=(0.5, 0.2))
    first.open(animation=False)
    second.open(animation=False)

    assert first.dim_color.a == pytest.approx(OVERLAY_COLOR[3])     # The screen behind the first is still dimmed #
    assert second.dim_color.a == 0                                    # But the first isn't dimmed again #
    assert first.parent is kivy_window and first._is_open             # And it stays open, behind the second #
    second.dismiss(animation=False)
    first.dismiss(animation=False)


def test_a_popup_opened_as_a_menu_closes_still_dims(kivy_window):
    from ui.common.card_look import OVERLAY_COLOR
    from ui.common.card_menu import CardMenu

    menu = CardMenu(on_pick=lambda value: None)
    menu.open(animation=False)
    menu.dismiss()          # Still fading out when the popup opens #
    popup = CardPopup(title="Budgets")
    popup.open(animation=False)

    assert popup.dim_color.a == pytest.approx(OVERLAY_COLOR[3])
    popup.dismiss(animation=False)


def test_a_popup_opened_from_an_open_menu_dims_it_a_little_more(kivy_window):
    from ui.common.card_look import OVER_MENU_DIM
    from ui.common.card_menu import CardMenu

    menu = CardMenu(on_pick=lambda value: None)
    menu.open(animation=False)
    popup = CardPopup(title="Categories")
    popup.open(animation=False)

    assert popup.dim_color.a == pytest.approx(OVER_MENU_DIM)
    popup.dismiss(animation=False)
    menu.dismiss(animation=False)


## FOUND IN THE FINAL CHECK ##

def test_the_dimmed_screen_follows_the_window_when_its_resized(kivy_window):
    popup = CardPopup(title="Hi")
    popup.open(animation=False)
    size = tuple(kivy_window.size)
    try:
        kivy_window.size = (size[0] + 60, size[1] - 100)
        assert tuple(popup.dim.size) == tuple(kivy_window.size)
    finally:
        popup.dismiss(animation=False)
        kivy_window.size = size


def test_a_focused_fields_outline_follows_the_color_scheme(kivy_window):
    from ui.inputs.text_box import TextBox

    field = TextBox()
    field.focus = True
    theme.set_scheme(theme.named_scheme("Rose"))
    outline = [i for i in field.canvas.before.children[0].children if isinstance(i, Color)][1]

    assert tuple(outline.rgba) == pytest.approx(theme.color("accent"))
    field.focus = False
