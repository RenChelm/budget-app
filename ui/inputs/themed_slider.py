from kivy.graphics import Color, Ellipse, Line
from kivy.metrics import dp
from kivy.uix.image import Image
from kivy.uix.slider import Slider

from ui import theme

## SLIDER IN THE APP'S COLORS ##
# In place of Kivy's own (a gray bar and a blue knob with a glow around it): a thin faint track, filled with the color #
# scheme's accent up to a flat round knob in the accent. It follows the color scheme as it changes #

TRACK_WIDTH = dp(1.5)               # A Line's width is half its thickness #
TRACK_COLOR = (1, 1, 1, 0.25)
KNOB_RADIUS = dp(9)

class ThemedSlider(Slider):
    def __init__(self, **kwargs):
        # Kivy's bar is drawn with no height and its value track see-through, and its knob is hidden below #
        super().__init__(background_width=0, value_track=False, **kwargs)
        for child in self.children:
            if isinstance(child, Image):
                child.opacity = 0

        with self.canvas.after:
            Color(*TRACK_COLOR)
            self.track = Line(width=TRACK_WIDTH, cap="round")
            self.fill_color = Color()
            self.filled = Line(width=TRACK_WIDTH, cap="round")
            self.knob_color = Color()
            self.knob = Ellipse()
        self.bind(pos=self._draw, size=self._draw, value_pos=self._draw, padding=self._draw)
        theme.follow(self, _repaint)
        self._draw()

    def _draw(self, *args):
        y = self.center_y
        left, right = self.x + self.padding, self.right - self.padding
        knob_x = self.value_pos[0]
        self.track.points = [left, y, right, y]
        self.filled.points = [left, y, knob_x, y]
        self.knob.pos = (knob_x - KNOB_RADIUS, y - KNOB_RADIUS)
        self.knob.size = (2 * KNOB_RADIUS, 2 * KNOB_RADIUS)

    def recolor(self):
        accent = theme.color("accent")
        self.fill_color.rgba = accent
        self.knob_color.rgba = accent

def _repaint(slider, scheme):
    slider.recolor()
