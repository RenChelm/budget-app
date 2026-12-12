from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp
from kivy.uix.checkbox import CheckBox

from ui import theme
from ui.common.color_utils import contrast_color

## CHECKBOX IN THE APP'S COLORS ##
# In place of Kivy's own (a blue image with a glow around it): a flat rounded box, dark and outlined like the text #
# fields while unticked, and filled with the color scheme's accent with a check in black or white (whichever reads) #
# once ticked. It follows the color scheme as it changes #

BOX_SIZE = dp(20)
BOX_RADIUS = dp(5)
EMPTY_FILL = (0, 0, 0, 0.22)            # Like the text fields #
EMPTY_BORDER = (1, 1, 1, 0.45)
DISABLED_OPACITY = 0.4

class ThemedCheckBox(CheckBox):
    def __init__(self, **kwargs):
        # Kivy's image is drawn see-through, so only the box below shows #
        super().__init__(color=(0, 0, 0, 0), **kwargs)
        with self.canvas.after:
            self.fill_color = Color()
            self.fill = RoundedRectangle(radius=[BOX_RADIUS])
            self.border_color = Color()
            self.border = Line(width=dp(1.2))
            self.check_color = Color()
            self.check = Line(width=dp(2), cap="round", joint="round")
        self.bind(pos=self._draw, size=self._draw, active=self._recolor, disabled=self._recolor)
        theme.follow(self, _repaint)
        self._draw()

    def _draw(self, *args):
        size = min(BOX_SIZE, self.width, self.height)
        x, y = self.center_x - size / 2, self.center_y - size / 2
        self.fill.pos, self.fill.size = (x, y), (size, size)
        self.border.rounded_rectangle = (x, y, size, size, BOX_RADIUS)
        self.check.points = [x + size * 0.24, y + size * 0.52, x + size * 0.43, y + size * 0.3, x + size * 0.77, y + size * 0.7]

    def _recolor(self, *args):
        accent = theme.color("accent")
        if self.active:
            self.fill_color.rgba = accent
            self.border_color.rgba = accent
            self.check_color.rgba = contrast_color(accent)
        else:
            self.fill_color.rgba = EMPTY_FILL
            self.border_color.rgba = EMPTY_BORDER
            self.check_color.rgba = (0, 0, 0, 0)
        self.opacity = DISABLED_OPACITY if self.disabled else 1

def _repaint(box, scheme):
    box._recolor()
