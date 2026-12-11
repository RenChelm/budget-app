from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp

from ui import theme

## THE RAISED CARD SHARED BY THE MENUS AND POPUPS ##
# A card a shade lighter than the background (the color scheme's card color), with rounded corners, a faint #
# outline in the accent and a soft shadow; the screen behind is dimmed a little #

CARD_RADIUS = dp(14)
CARD_BORDER_ALPHA = 0.25                    # A faint outline in the accent #
SHADOW_LAYERS = 4
OVERLAY_COLOR = (0, 0, 0, 0.25)             # Dims the screen behind #
OVER_MENU_DIM = 0.2                         # A popup opened from a menu dims it (and the screen) this much more #

def track_closing(view):
    # Gives a menu or popup `closing`: set from when it starts to close (Kivy keeps it open while it fades out) #
    view.closing = False
    view.bind(on_pre_open=lambda *args: setattr(view, "closing", False),
              on_pre_dismiss=lambda *args: setattr(view, "closing", True))

def open_views(window, leaving_out=None):
    # The menus and popups on screen that aren't closing #
    from kivy.uix.modalview import ModalView
    return [w for w in (window.children if window else [])
            if isinstance(w, ModalView) and w is not leaving_out and w._is_open and not getattr(w, "closing", False)]

class CardBackground:
    # Draws the card onto `canvas`; place() moves it. It follows the color scheme for as long as `owner` is around #
    def __init__(self, owner, canvas):
        with canvas:
            # Soft shadow: a few faint rounded layers, each a little bigger and lower #
            self.shadows = []
            for i in range(SHADOW_LAYERS):
                Color(0, 0, 0, 0.07)
                self.shadows.append(RoundedRectangle(radius=[CARD_RADIUS + dp(i)]))
            self.color = Color()
            self.rect = RoundedRectangle(radius=[CARD_RADIUS])
            self.border_color = Color()
            self.border = Line(width=dp(1))
        theme.follow_instruction(owner, self.color, "card")
        theme.follow_instruction(owner, self.border_color, "accent", alpha=CARD_BORDER_ALPHA)

    def place(self, x, y, width, height):
        for i, shadow in enumerate(self.shadows):
            grow = dp(2) * (i + 1)
            shadow.pos = (x - grow / 2, y - grow)
            shadow.size = (width + grow, height + grow / 2)
        self.rect.pos, self.rect.size = (x, y), (width, height)
        self.border.rounded_rectangle = (x, y, width, height, CARD_RADIUS)
