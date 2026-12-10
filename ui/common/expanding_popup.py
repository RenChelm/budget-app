from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.popup import Popup

from ui.system.edge_to_edge import safe_area

POPUP_CHROME = dp(28)       # Popup's own 12dp padding above and below its content, plus the 4dp title separator
SCREEN_MARGIN = dp(8)

## WHAT A POPUP HOLDS ##

def form_layout(*widgets, spacing=dp(10)):
    # `widgets` from top to bottom; any that are None are left out #
    layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=spacing)
    for widget in widgets:
        if widget is not None:
            layout.add_widget(widget)
    return layout

def button_row(*buttons):
    row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
    for button in buttons:
        if button is not None:
            row.add_widget(button)
    return row

## POPUP THAT FITS ITS CONTENT AND GROWS DOWNWARD ##

class ExpandingPopup(Popup):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.growing = None     # The part that opens and closes, e.g. an Advanced section #

    def fill(self, title, layout, width=0.8, growing=None):
        # Fills the popup with `layout`; its height then follows the layout as rows are added or opened #
        # `width` is a share of the screen's #
        self.title = title
        self.content = layout
        self.size_hint_x = width
        self.growing = growing
        title_label = self._container.parent.children[-1]
        update = lambda *args: setattr(self, "height", layout.minimum_height + title_label.height + POPUP_CHROME)
        layout.bind(minimum_height=update)
        title_label.bind(height=update)
        layout.do_layout()
        update()

    def _align_center(self, *args):
        # Kivy re-centers a popup whenever it resizes, which would grow it up and down at once #
        # Instead the top stays where it sits with `growing` closed, so opening it only grows the popup downward #
        if not self._is_open:
            return
        window = self._window
        closed_height = self.height - (self.growing.height if self.growing is not None else 0)
        top = window.center[1] + closed_height / 2

        # Shifts up rather than run off the bottom of the screen, and stays clear of the status bar and gesture bar #
        self.center_x = window.center[0]
        self.top = min(max(top, self.height + SCREEN_MARGIN + safe_area.bottom), window.height - safe_area.top)
