from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp

## LOOK ##
# A raised card a shade lighter than the background, with the app's seafoam for what's picked #
# Shared by the budget menu (tap the title) and the sort menu (tap the sort icon) #

CARD_COLOR = (0.15, 0.31, 0.225, 1)
CARD_BORDER_COLOR = (0.51765, 0.878, 0.737, 0.25)       # Seafoam, faint #
CARD_RADIUS = dp(14)
CARD_WIDTH = dp(250)
CARD_PADDING = dp(8)
SHADOW_LAYERS = 4

ROW_HEIGHT = dp(44)
ROW_SPACING = dp(2)
ROW_RADIUS = dp(10)
SELECTED_COLOR = (0.51765, 0.878, 0.737, 0.2)           # Seafoam tint behind what's picked #
PRESSED_COLOR = (1, 1, 1, 0.08)
CHECK_COLOR = (0.51765, 0.878, 0.737, 1)
HEADER_COLOR = (1, 1, 1, 0.5)
HEADER_HEIGHT = dp(18)
DIVIDER_COLOR = (1, 1, 1, 0.12)
DIVIDER_HEIGHT = dp(9)
GAP_BELOW_ANCHOR = dp(6)

## CHECK MARK ON THE PICKED ROW ##

class CheckMark(Widget):
    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(16), dp(16)), **kwargs)
        with self.canvas:
            Color(*CHECK_COLOR)
            self.check = Line(width=dp(1.8), cap="round", joint="round")
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        x, y, w, h = self.x, self.y, self.width, self.height
        self.check.points = [x + w * 0.12, y + h * 0.5, x + w * 0.4, y + h * 0.2, x + w * 0.9, y + h * 0.82]

def _centered(widget):
    # A column as wide as `widget` with it in the middle, so icons sit on the row's center line #
    box = BoxLayout(orientation="vertical", size_hint_x=None, width=widget.width)
    box.add_widget(Widget())
    box.add_widget(widget)
    box.add_widget(Widget())
    return box

## ONE ROW: AN OPTIONAL ICON, THE TEXT, AND A CHECK ON THE ONE PICKED ##

class MenuRow(ButtonBehavior, BoxLayout):
    def __init__(self, text, value, icon=None, selected=False, **kwargs):
        super().__init__(
            orientation="horizontal",
            padding=[dp(12), 0, dp(10), 0],
            spacing=dp(12),
            size_hint_y=None,
            height=ROW_HEIGHT,
            **kwargs
        )
        self.value = value
        self.selected = selected
        self.icon = icon

        with self.canvas.before:
            self.fill_color = Color(*self._fill())
            self.fill = RoundedRectangle(radius=[ROW_RADIUS])
        self.bind(pos=self._draw, size=self._draw, state=lambda inst, val: self._recolor())

        self.label = Label(
            text=text,
            font_size=sp(15),
            bold=selected,
            color=(1, 1, 1, 1),
            halign="left",
            valign="middle",
            shorten=True,
            shorten_from="right"
        )
        self.label.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))

        # Always there, so the text lines up whether or not it's checked #
        self.check = CheckMark(opacity=1 if selected else 0)

        if icon is not None:
            self.add_widget(_centered(icon))
        self.add_widget(self.label)
        self.add_widget(_centered(self.check))

    def _fill(self):
        if self.state == "down":
            return PRESSED_COLOR
        return SELECTED_COLOR if self.selected else (0, 0, 0, 0)

    def _recolor(self):
        self.fill_color.rgba = self._fill()

    def set_selected(self, selected):
        # For a menu that stays open as things are picked (the sort menu) #
        self.selected = selected
        self.label.bold = selected
        self.check.opacity = 1 if selected else 0
        self._recolor()

    def _draw(self, *args):
        self.fill.pos, self.fill.size = self.pos, self.size

## SMALL FADED CAPITALS ABOVE A GROUP OF ROWS ("BUDGETS", "SORT BY") ##

def menu_header(text):
    header = Label(
        text=text,
        font_size=sp(11),
        bold=True,
        color=HEADER_COLOR,
        size_hint_y=None,
        height=HEADER_HEIGHT,
        halign="left",
        valign="middle",
        padding=[dp(12), 0]
    )
    header.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
    return header

## FAINT LINE BETWEEN GROUPS OF ROWS ##

def menu_divider():
    divider = Widget(size_hint_y=None, height=DIVIDER_HEIGHT)
    with divider.canvas:
        Color(*DIVIDER_COLOR)
        divider.line = Line(width=dp(1))
    divider.bind(pos=_place_divider, size=_place_divider)
    return divider

def _place_divider(divider, *args):
    y = divider.y + divider.height / 2
    divider.line.points = [divider.x + dp(10), y, divider.right - dp(10), y]

## THE CARD: OPENS UNDER WHAT WAS TAPPED, AND CALLS on_pick WITH THE ROW'S VALUE ##
# Subclasses fill self.card and set self.height. Tapping outside it, or the back key, closes it without #
# changing anything #

class CardMenu(ModalView):
    def __init__(self, on_pick, width=CARD_WIDTH, **kwargs):
        super().__init__(
            size_hint=(None, None),
            width=width,
            background="",
            background_color=(0, 0, 0, 0),
            overlay_color=(0, 0, 0, 0.25),
            **kwargs
        )
        self.on_pick = on_pick
        self.anchor = None

        self.card = BoxLayout(orientation="vertical", padding=CARD_PADDING, spacing=dp(4))
        with self.card.canvas.before:
            # Soft shadow: a few faint rounded layers, each a little bigger and lower #
            self.shadows = []
            for i in range(SHADOW_LAYERS):
                Color(0, 0, 0, 0.07)
                self.shadows.append(RoundedRectangle(radius=[CARD_RADIUS + dp(i)]))
            Color(*CARD_COLOR)
            self.card_bg = RoundedRectangle(radius=[CARD_RADIUS])
            Color(*CARD_BORDER_COLOR)
            self.card_border = Line(width=dp(1))
        self.card.bind(pos=self._draw_card, size=self._draw_card)
        self.add_widget(self.card)

    def _draw_card(self, *args):
        card = self.card
        for i, shadow in enumerate(self.shadows):
            grow = dp(2) * (i + 1)
            shadow.pos = (card.x - grow / 2, card.y - grow)
            shadow.size = (card.width + grow, card.height + grow / 2)
        self.card_bg.pos, self.card_bg.size = card.pos, card.size
        self.card_border.rounded_rectangle = (card.x, card.y, card.width, card.height, CARD_RADIUS)

    def open_under(self, anchor):
        # ModalView centers itself on the screen as it opens, so it's moved under `anchor` once it's open #
        if self.anchor is not anchor:
            # Follows the anchor if it moves while open (it's laid out, or the screen turns) #
            anchor.bind(pos=self._align_center, size=self._align_center)
        self.anchor = anchor
        self.open()
        self._place()

    def _align_center(self, *args):
        if self._is_open:
            self._place()

    def _place(self, *args):
        # Centered under the anchor instead of the middle of the screen, and kept on screen #
        window = self._window
        if window is None:
            return
        if self.anchor is None:
            self.center = window.center
            return
        x, y = self.anchor.to_window(self.anchor.x + self.anchor.width / 2, self.anchor.y)
        self.x = max(dp(8), min(x - self.width / 2, window.width - self.width - dp(8)))
        self.top = y - GAP_BELOW_ANCHOR

    def pick(self, value):
        self.dismiss()
        self.on_pick(value)
