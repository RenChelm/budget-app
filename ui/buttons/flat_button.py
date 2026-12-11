from kivy.metrics import dp

from ui.buttons.rounded_button import RoundedButton
from ui.common.color_utils import contrast_color
from ui import theme

ACCENT = "accent"      # wide_button's default: the color scheme's accent when it's made #

# A button with no color of its own (Cancel, an unpicked retailer): a lighter patch of the card it's on #
PLAIN_COLOR = (1, 1, 1, 0.12)

## POPUP BUTTONS FILLED WITH ONE COLOR (ROUNDED, LIKE THE MENUS' ROWS) ##

def show_color(btn, color):
    # Fills a rounded button with a color, its text black or white to suit, or with the plain look when it's None #
    btn.fill_color = color or PLAIN_COLOR
    btn.color = contrast_color(color) if color else (1, 1, 1, 1)
    return btn

def flat_button(text, color, on_release, **kwargs):
    # `on_release` is called without the button; a color of None is the plain look #
    btn = show_color(RoundedButton(text=text, **kwargs), color)
    btn.bind(on_release=lambda inst: on_release())
    return btn

def wide_button(text, on_release, color=ACCENT, height=dp(44)):
    # As wide as what it's in, like a popup's Save #
    # In the accent it follows the color scheme, which can change while its popup is open (recoloring the budget #
    # being shown with "Match the budget's color" on) #
    if color != ACCENT:
        return flat_button(text, color, on_release, size_hint_y=None, height=height)
    btn = flat_button(text, theme.color("accent"), on_release, size_hint_y=None, height=height)
    theme.follow(btn, _show_accent)
    return btn

def _show_accent(btn, scheme):
    show_color(btn, scheme["accent"])
