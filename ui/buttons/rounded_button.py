from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.properties import ColorProperty, NumericProperty, StringProperty
from kivy.uix.button import Button

from ui import theme
from ui.theme import BORDER_RADIUS, MINT

PRESSED_SHADE = 0.8     # How much darker it gets while held down #

## BUTTON WITH ROUNDED CORNERS (ROUNDED AS MUCH AS THE ENTRY ROWS) ##

class RoundedButton(Button):
    fill_color = ColorProperty(MINT)

    # Optional outline around the rounded fill (none unless a color is given) #
    border_color = ColorProperty(None, allownone=True)
    border_width = NumericProperty(dp(1.2))

    # Button's own square background is hidden; the rounded one is drawn behind it instead #
    background_normal = StringProperty("")
    background_down = StringProperty("")
    background_color = ColorProperty((0, 0, 0, 0))

    def __init__(self, **kwargs):
        # Without a color of its own it's the color scheme's accent at the time it's made #
        kwargs.setdefault("fill_color", theme.color("accent"))
        super().__init__(**kwargs)

        with self.canvas.before:
            self.fill_instruction = Color()
            self.bg_rect = RoundedRectangle(radius=[BORDER_RADIUS])
            self.border_instruction = Color(0, 0, 0, 0)
            self.border_line = Line(width=self.border_width)

        self.bind(pos=self._redraw, size=self._redraw, border_width=self._redraw,
                  state=self._recolor, fill_color=self._recolor, border_color=self._recolor)
        self._redraw()
        self._recolor()

    def _redraw(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size

        # Inset by half its width so the whole line stays inside the button #
        inset = self.border_width / 2
        self.border_line.width = self.border_width
        self.border_rect = (self.x + inset, self.y + inset, self.width - 2 * inset, self.height - 2 * inset)
        self.border_line.rounded_rectangle = (*self.border_rect, BORDER_RADIUS)

    def _recolor(self, *args):
        r, g, b, a = self.fill_color
        shade = PRESSED_SHADE if self.state == "down" else 1
        self.fill_instruction.rgba = (r * shade, g * shade, b * shade, a)
        # The border darkens with the fill, so it stays the same shade darker than it #
        if self.border_color is None:
            self.border_instruction.rgba = (0, 0, 0, 0)
        else:
            br, bg, bb, ba = self.border_color
            self.border_instruction.rgba = (br * shade, bg * shade, bb * shade, ba)
