from kivy.graphics import Color, InstructionGroup, Line, RoundedRectangle
from kivy.metrics import dp

from ui import theme
from ui.theme import faded

## TEXT FIELDS DRAWN TO MATCH THE CARDS THEY'RE ON ##
# A darker rounded box in the card with light text, outlined in the color scheme's accent while it's being typed in #
# (in place of Kivy's white box with black text) #

FIELD_COLOR = (0, 0, 0, 0.22)
FIELD_BORDER = (1, 1, 1, 0.14)
FIELD_RADIUS = dp(8)
TEXT_COLOR = (1, 1, 1, 1)
HINT_COLOR = (1, 1, 1, 0.45)
SIDE_PADDING = dp(10)

def field_look(**kwargs):
    # The colors a field is made with; Kivy only draws a field in the colors it was made with, so they can't be #
    # set afterwards. `kwargs` (the field's own) win #
    return {
        "background_normal": "",
        "background_active": "",
        "background_disabled_normal": "",
        "background_color": (0, 0, 0, 0),         # Hides Kivy's white box; the rounded one is drawn instead #
        "foreground_color": TEXT_COLOR,
        "disabled_foreground_color": faded(TEXT_COLOR, 0.5),
        "hint_text_color": HINT_COLOR,
        "cursor_color": theme.color("accent"),
        "selection_color": faded(theme.color("accent"), 0.35),
        **kwargs,
    }

def style_field(field):
    # Draws the rounded box behind a field made with field_look() #
    # Kivy's own drawing in canvas.before ends with the text's color, which the text (drawn after it) uses, so the #
    # box goes in first. It's built as a group with add(), which binds its own (plain) texture; an instruction slotted #
    # in on its own doesn't, and was drawn with whatever texture was last used, like another field's text #
    box_color, box = Color(*FIELD_COLOR), RoundedRectangle(radius=[FIELD_RADIUS])
    outline_color, outline = Color(*FIELD_BORDER), Line(width=dp(1))
    group = InstructionGroup()
    for instruction in (box_color, box, outline_color, outline):
        group.add(instruction)
    field.canvas.before.insert(0, group)

    def draw(*args):
        box.pos, box.size = field.pos, field.size
        outline.rounded_rectangle = (field.x, field.y, field.width, field.height, FIELD_RADIUS)
        outline_color.rgba = theme.color("accent") if field.focus else FIELD_BORDER
        # One line of text sits in the middle of the box; more than one starts at the top #
        top = dp(8) if field.multiline else max(dp(4), (field.height - field.line_height) / 2)
        field.padding = [SIDE_PADDING, top, SIDE_PADDING, top if not field.multiline else dp(8)]

    field.bind(pos=draw, size=draw, focus=draw, line_height=draw)
    draw()

    # A field typed in while the color scheme changes is outlined in the new accent #
    field.redraw_box = draw
    theme.follow(field, _redraw_box)
    return field

def _redraw_box(field, scheme):
    field.redraw_box()
