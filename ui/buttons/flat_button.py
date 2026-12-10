from kivy.metrics import dp
from kivy.uix.button import Button

from ui.common.color_utils import contrast_color
from ui.theme import MINT

## PLAIN SQUARE BUTTONS FILLED WITH ONE COLOR ##

def show_color(btn, color):
    # Fills a button with a color, its text black or white to suit, or puts back Kivy's own gray look #
    btn.background_normal = "" if color else "atlas://data/images/defaulttheme/button"
    btn.background_color = color or (1, 1, 1, 1)
    btn.color = contrast_color(color) if color else (1, 1, 1, 1)
    return btn

def flat_button(text, color, on_release, **kwargs):
    # `on_release` is called without the button; a color of None is Kivy's own gray #
    btn = show_color(Button(text=text, **kwargs), color)
    btn.bind(on_release=lambda inst: on_release())
    return btn

def wide_button(text, on_release, color=MINT, height=dp(44)):
    # As wide as what it's in, like a popup's Save #
    return flat_button(text, color, on_release, size_hint_y=None, height=height)
