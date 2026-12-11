from kivy.graphics import Color, Rectangle
from kivy.metrics import dp

from ui import theme

## SMALL PIECES OF LAYOUT SHARED BY THE WHOLE APP ##

def fill_behind(widget, color):
    # A solid background that stays as big as the widget #
    # `color` can instead be one of the color scheme's roles ("background", "bar"), which it then follows #
    role = color if isinstance(color, str) else None
    with widget.canvas.before:
        paint = Color(*(theme.color(role) if role else color))
        rect = Rectangle(pos=widget.pos, size=widget.size)
    if role:
        theme.follow_instruction(widget, paint, role)
    widget.bind(
        pos=lambda inst, pos: setattr(rect, "pos", pos),
        size=lambda inst, size: setattr(rect, "size", size)
    )
    return rect

def fill_text(label):
    # Lines its text up (halign, valign, shorten) within the whole label #
    label.text_size = label.size
    label.bind(size=label.setter("text_size"))
    return label

def wrap_text(label, gap=0):
    # Wraps at the label's width and is as tall as its lines, plus `gap` above and below; nothing when it's empty #
    # Only the width is fixed: with a height too, Kivy drops the last line well before the text runs out of room #
    def fit(*args):
        label.height = label.texture_size[1] + 2 * gap if label.text else 0
    label.size_hint_y = None
    label.bind(width=lambda inst, width: setattr(inst, "text_size", (width, None)), texture_size=fit, text=fit)
    fit()
    return label

def shorten_text(btn):
    # Long names end in "..." instead of running past the button #
    btn.shorten = True
    btn.shorten_from = "right"
    btn.halign = "center"
    btn.valign = "middle"
    btn.bind(size=lambda inst, size: setattr(inst, "text_size", (size[0] - dp(12), size[1])))
    return btn
