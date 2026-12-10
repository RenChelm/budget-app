from kivy.core.text import Label as CoreLabel
from kivy.effects.scroll import ScrollEffect
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.graphics import Color, Ellipse, Line
from kivy.metrics import dp, sp

from budgets import as_entries
from ui.buttons.rounded_button import RoundedButton
from ui.common.card_menu import (  # noqa: F401 (SELECTED_COLOR is looked up here too)
    CARD_COLOR, CARD_PADDING, ROW_HEIGHT, ROW_SPACING, SELECTED_COLOR, CardMenu, MenuRow, menu_divider, menu_header
)

ALL_BUDGETS = "All Budgets"
ALL = None                  # What the menu picks for All Budgets (any string could be a budget's name) #

## LOOK ##
# The card, rows and check mark are shared with the sort menu (see ui/common/card_menu.py) #

VISIBLE_ROWS = 5.5          # Past this the budgets scroll; the half row shows there's more #
NO_COLOR_RING = (1, 1, 1, 0.45)                         # A budget with no color gets an empty ring #

## ROW ICONS ##

class ColorDot(Widget):
    # The budget's color, or an empty ring when it has none #
    def __init__(self, color, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(14), dp(14)), **kwargs)
        self.color = color
        with self.canvas:
            if color:
                Color(*color)
                self.shape = Ellipse()
            else:
                Color(*NO_COLOR_RING)
                self.shape = Line(width=dp(1.2))
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        if self.color:
            self.shape.pos, self.shape.size = self.pos, self.size
        else:
            r = self.width / 2
            self.shape.circle = (self.x + r, self.y + r, r - dp(0.6))

class ColorCluster(Widget):
    # Overlapping dots of the budgets' colors, for All Budgets (rings for ones without a color) #
    def __init__(self, colors, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(30), dp(14)), **kwargs)
        self.colors = (list(colors) or [None])[:4]
        self.shapes = []
        with self.canvas:
            for color in self.colors:
                # A ring of the card's color around each dot keeps the overlaps readable #
                Color(*CARD_COLOR)
                edge = Ellipse()
                if color:
                    Color(*color)
                    dot = Ellipse()
                else:
                    Color(*NO_COLOR_RING)
                    dot = Line(width=dp(1.2))
                self.shapes.append((edge, dot, color))
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        size = self.height
        step = (self.width - size) / max(len(self.shapes) - 1, 1)
        for i, (edge, dot, color) in enumerate(self.shapes):
            x = self.x + i * step
            edge.pos, edge.size = (x - dp(1.5), self.y - dp(1.5)), (size + dp(3), size + dp(3))
            if color:
                dot.pos, dot.size = (x, self.y), (size, size)
            else:
                dot.circle = (x + size / 2, self.y + size / 2, size / 2 - dp(0.6))

## THE MENU: ALL BUDGETS PINNED AT THE TOP, THEN EVERY BUDGET A-Z (SCROLLING WHEN THERE ARE MANY) ##
# Tapping outside it, or the back key, closes it without changing anything #

class BudgetMenu(CardMenu):
    def __init__(self, on_pick, **kwargs):
        super().__init__(on_pick, **kwargs)
        self.rows = []
        self.all_row = None

    def show(self, budgets, current, showing_all):
        # `budgets` are {"name", "color"} entries; `current` is checked, or All Budgets when `showing_all` #
        self.card.clear_widgets()
        budgets = sorted(budgets, key=lambda budget: budget["name"].casefold())

        self.all_row = MenuRow(
            ALL_BUDGETS, ALL, ColorCluster([budget["color"] for budget in budgets]), selected=showing_all
        )
        self.all_row.label.bold = True
        self.all_row.bind(on_release=lambda row: self.pick(row.value))
        self.card.add_widget(self.all_row)

        divider = menu_divider()
        self.card.add_widget(divider)

        self.header = menu_header("BUDGETS")
        self.card.add_widget(self.header)

        # Stops at its ends instead of bouncing past them, so the list never slides out of the card #
        self.list = BoxLayout(orientation="vertical", spacing=ROW_SPACING, size_hint_y=None)
        self.list.bind(minimum_height=self.list.setter("height"))
        self.rows = []
        for budget in budgets:
            row = MenuRow(budget["name"], budget["name"], ColorDot(budget["color"]),
                          selected=budget["name"] == current and not showing_all)
            row.bind(on_release=lambda row: self.pick(row.value))
            self.rows.append(row)
            self.list.add_widget(row)

        visible = min(len(budgets), VISIBLE_ROWS)
        self.scroll = ScrollView(
            do_scroll_x=False,
            effect_cls=ScrollEffect,
            bar_width=dp(3),
            bar_color=(0.51765, 0.878, 0.737, 0.7),
            bar_inactive_color=(0.51765, 0.878, 0.737, 0.25),
            bar_margin=dp(1),
            scroll_type=["bars", "content"],
            size_hint_y=None,
            height=visible * ROW_HEIGHT + max(int(visible + 0.5) - 1, 0) * ROW_SPACING
        )
        self.scroll.add_widget(self.list)
        self.card.add_widget(self.scroll)

        spacing = self.card.spacing * 3
        self.height = 2 * CARD_PADDING + ROW_HEIGHT + divider.height + self.header.height + self.scroll.height + spacing

        # Opens with the budget being shown in view (one row down from the top), if it's further down the list #
        # Worked out from the row sizes, since the list isn't laid out yet #
        list_height = len(budgets) * ROW_HEIGHT + max(len(budgets) - 1, 0) * ROW_SPACING
        self.scroll.scroll_y = 1
        if list_height > self.scroll.height and not showing_all:
            index = next((i for i, budget in enumerate(budgets) if budget["name"] == current), 0)
            room = list_height - self.scroll.height
            offset = (index - 1) * (ROW_HEIGHT + ROW_SPACING)
            self.scroll.scroll_y = 1 - min(max(offset, 0), room) / room

## THE TRANSACTIONS PAGE'S TITLE (TAP TO SWITCH BUDGETS) ##
# A rounded button the top bar's own green, with a slightly darker outline, that darkens while pressed like the #
# main page's other buttons. It's as wide as the name plus the chevron, up to its max width. The transactions page #
# and History both have one; picking from either switches the budget for the whole app #

TOP_BAR_COLOR = (0.192, 0.4, 0.29, 1)                   # Seafoam Green, like the top bar #
TITLE_BORDER_COLOR = (0.13, 0.28, 0.2, 1)               # A shade darker #
TITLE_FONT_SIZE = sp(20)
TITLE_PADDING = dp(12)                                  # Leaves room for "All Budgets" in full #
CHEVRON_SPACE = dp(20)                                  # The chevron and the gap before it #
CHEVRON_HALF = dp(4.5)
TITLE_MAX_WIDTH = dp(190)

def possessive(name):
    # "Everyday's", "Gifts'" #
    return name + ("'" if name.casefold().endswith("s") else "'s")

class BudgetTitle(RoundedButton):
    # `max_width` lets a screen with more beside the title (History's "History") give it the room it has #
    def __init__(self, app, max_width=TITLE_MAX_WIDTH, **kwargs):
        self.max_width = max_width
        super().__init__(
            fill_color=TOP_BAR_COLOR,
            border_color=TITLE_BORDER_COLOR,
            font_size=TITLE_FONT_SIZE,
            color=(1, 1, 1, 1),
            shorten=True,
            shorten_from="right",
            halign="center",
            valign="middle",
            padding=[TITLE_PADDING, 0, TITLE_PADDING + CHEVRON_SPACE, 0],
            **kwargs
        )
        self.app = app

        with self.canvas.after:
            Color(1, 1, 1, 1)
            self.chevron = Line(width=dp(1.3), cap="round", joint="round")

        self.bind(text=self._fit, pos=self._draw_chevron, size=self._draw_chevron)
        self._fit()

        self.menu = BudgetMenu(on_pick=self._picked)
        self.bind(on_release=lambda inst: self.open_menu())

    def _fit(self, *args):
        # Hugs the name; a name too long for TITLE_MAX_WIDTH ends in "..." #
        measure = CoreLabel(text=self.text, font_size=self.font_size)
        measure.refresh()
        extra = 2 * TITLE_PADDING + CHEVRON_SPACE
        self.width = min(measure.texture.size[0] + dp(2) + extra, self.max_width)
        # The padding (room for the chevron) is inside the text size, so it's the button's whole width #
        self.text_size = (self.width, None)
        self._draw_chevron()

    def _draw_chevron(self, *args):
        # Just right of the name, on the middle line (worked out from pos and size, which are never stale) #
        cx = self.x + self.width - TITLE_PADDING - CHEVRON_HALF
        cy = self.y + self.height / 2
        self.chevron.points = [
            cx - CHEVRON_HALF, cy + CHEVRON_HALF / 2, cx, cy - CHEVRON_HALF / 2, cx + CHEVRON_HALF, cy + CHEVRON_HALF / 2
        ]

    def open_menu(self):
        # A menu that's still closing stays on screen for a moment; tapping again then does nothing #
        if self.menu.parent is not None:
            return
        self.menu.show(as_entries(self.app.budgets), self.app.current_budget, getattr(self.app, "showing_all", False))
        self.menu.open_under(self)

    def _picked(self, value):
        if value is ALL:
            self.app.show_all_budgets()
        else:
            self.app.switch_budget(value)
