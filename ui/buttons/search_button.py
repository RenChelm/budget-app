import math

from kivy.graphics import Color, Line
from kivy.metrics import dp

from ui.buttons.rounded_button import RoundedButton
from ui.theme import follow_bar_button

## SEARCH BUTTON (MAGNIFYING GLASS, LEFT OF THE THREE-BAR MENU BUTTON) ##
# The same rounded button as the menu button (the top bar's color, a shade darker outline, darker while pressed), #
# square and as tall as the title. Tapping it opens the Search screen #

SEARCH_BUTTON_SIZE = dp(40)
ICON_SIZE = dp(20)

class SearchButton(RoundedButton):
    def __init__(self, app=None, **kwargs):
        super().__init__(**kwargs)
        follow_bar_button(self)
        self.app = app
        self.bind(on_release=lambda inst: self.open_search())

        with self.canvas.after:
            Color(1, 1, 1, 1)
            self.ring = Line(width=dp(1.5))
            self.handle = Line(width=dp(1.8), cap="round")

        self.bind(pos=self.update_icon, size=self.update_icon)

    def open_search(self):
        if self.app is not None:
            self.app.open_search()

    def update_icon(self, *args):
        # A ring up and to the left of the middle, with its handle running down to the right #
        radius = ICON_SIZE * 0.3
        left, top = self.center_x - ICON_SIZE / 2, self.center_y + ICON_SIZE / 2
        cx, cy = left + radius + dp(1), top - radius - dp(1)
        edge = radius * math.sqrt(0.5)
        self.ring.circle = (cx, cy, radius)
        self.handle.points = [cx + edge, cy - edge, left + ICON_SIZE - dp(2), top - ICON_SIZE + dp(2)]
