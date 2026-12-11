from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.popup import Popup

from ui.common.card_look import OVER_MENU_DIM, OVERLAY_COLOR, CardBackground, open_views, track_closing
from ui.common.card_menu import CardMenu

## POPUP DRAWN AS THE SAME RAISED CARD AS THE MENUS ##
# Every popup in the app is one of these: Kivy's own flat gray box and blue line under the title are swapped for #
# the card, a bold white title and a faint line under it (like the menus' dividers) #

TITLE_FONT = "data/fonts/Roboto-Bold.ttf"       # Comes with Kivy #
TITLE_SIZE = sp(17)
SEPARATOR_COLOR = (1, 1, 1, 0.12)

class CardPopup(Popup):
    def __init__(self, **kwargs):
        look = {
            "background": "",
            "background_color": (0, 0, 0, 0),       # Hides Kivy's own box #
            "overlay_color": (0, 0, 0, 0),          # Kivy's dimming would be drawn over the card, so it's drawn below #
            "title_font": TITLE_FONT,
            "title_size": TITLE_SIZE,
            "title_color": (1, 1, 1, 1),
            "separator_color": SEPARATOR_COLOR,
            "separator_height": dp(1),
        }
        super().__init__(**{**look, **kwargs})

        # Under the content: the screen dimmed behind, fading in and out as Kivy's own does, then the card #
        with self.canvas.before:
            self.dim_color = Color(*OVERLAY_COLOR[:3], 0)
            self.dim = Rectangle(pos=(0, 0))
        self.card = CardBackground(self, self.canvas.before)
        self.dim_alpha = OVERLAY_COLOR[3]       # How much it dims what's behind it (see _over_another) #
        self.bind(pos=self._draw_card, size=self._draw_card, _anim_alpha=self._draw_dim, _window=self._draw_dim)
        track_closing(self)
        self.bind(on_pre_open=self._over_another, on_open=self._follow_window, on_dismiss=self._stop_following_window)
        self._draw_card()

    def _over_another(self, *args):
        # Opened from a menu (like the three-bar menu), it dims the menu and screen a little more, leaving the menu #
        # showing where it's not covered. Opened from another popup, it leaves that one as it was instead of dimming #
        # it, so whatever of it this one doesn't cover stays clear; its own shadow and outline set it apart #
        # A menu or popup that's closing doesn't count #
        others = open_views(self._window, leaving_out=self)      # The one on top first #
        if not others:
            self.dim_alpha = OVERLAY_COLOR[3]
        elif isinstance(others[0], CardMenu):
            self.dim_alpha = OVER_MENU_DIM
        else:
            self.dim_alpha = 0
        self._draw_dim()

    def _follow_window(self, *args):
        # The dimmed screen behind stays as big as the window if it's resized or turned while open #
        if self._window is not None:
            self._window.bind(size=self._draw_dim)
            self._draw_dim()

    def _stop_following_window(self, *args):
        if self._window is not None:
            self._window.unbind(size=self._draw_dim)

    def _draw_card(self, *args):
        self.card.place(*self.pos, *self.size)

    def _draw_dim(self, *args):
        self.dim.size = self._window.size if self._window else (0, 0)
        self.dim_color.a = self.dim_alpha * self._anim_alpha
