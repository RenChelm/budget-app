import math

from kivy.graphics import Color, Line
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.widget import Widget

from ui.theme import follow_bar_button
from ui.buttons.rounded_button import RoundedButton
from ui.common.card_menu import (
    CARD_PADDING, DIVIDER_HEIGHT, HEADER_HEIGHT, ROW_HEIGHT, ROW_SPACING, CardMenu, MenuRow, menu_divider, menu_header
)
from ui.budget.budget_list_popup import BudgetListPopup
from ui.identifiers.identifier_lists import IDENTIFIER_LISTS, open_identifier_list

## MENU ICON (THREE BARS) ##
# The same rounded button as the budget title and the sort icon (the top bar's color, a shade darker outline, #
# darker while pressed), square and as tall as the title. Tapping it opens the app menu (budgets, identifiers, Import CSV #
# and Settings). Search has its own button beside it (see search_button.py) #

MENU_BUTTON_SIZE = dp(40)
APP_MENU_WIDTH = dp(220)          # Room for "Retailers/Platforms" #

## ROW ICONS ##

class GearIcon(Widget):
    # A ring with teeth around it, for Settings #
    TEETH = 8

    def __init__(self, **kwargs):
        super().__init__(size_hint=(None, None), size=(dp(16), dp(16)), **kwargs)
        with self.canvas:
            Color(1, 1, 1, 0.85)
            self.ring = Line(width=dp(1.4))
            self.teeth = [Line(width=dp(1.6), cap="round") for _ in range(self.TEETH)]
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        cx, cy = self.center
        radius = self.width * 0.3
        self.ring.circle = (cx, cy, radius)
        for i, tooth in enumerate(self.teeth):
            angle = 2 * math.pi * i / self.TEETH
            cos, sin = math.cos(angle), math.sin(angle)
            tooth.points = [cx + cos * radius, cy + sin * radius, cx + cos * self.width / 2, cy + sin * self.width / 2]

## THE APP MENU (THE SAME CARD AS THE BUDGET AND SORT MENUS) ##
# Budgets (the list to add, edit or remove budgets), "CUSTOM": the user's own lists (categories, retailers, #
# brands, payment methods), then Import CSV and Settings #
# Budgets and the identifier lists open over the menu, which stays showing under them until they close; closing one #
# (however it's closed) closes the menu too, back to the main page. Settings is a screen of its own and Import CSV #
# starts with a file picker (Android's own, on a phone), so picking one closes the menu, and it opens once that's gone #

BUDGETS = "budgets"
IMPORT = "import"
SETTINGS = "settings"

class AppMenu(CardMenu):
    def __init__(self, on_pick, **kwargs):
        super().__init__(on_pick, width=APP_MENU_WIDTH, **kwargs)
        self.rows = []

    def pick(self, value):
        # Only these close the menu, and they only open once the menu has finished fading away #
        if value[0] in (IMPORT, SETTINGS):
            self.dismiss()
            self.when_closed(lambda: self.on_pick(value))
        else:
            self.on_pick(value)

    def when_closed(self, callback):
        # Calls `callback` once the menu is off the screen (Kivy keeps it open while it fades out) #
        if not self._is_open:
            callback()
            return

        def closed(menu, is_open):
            if not is_open:
                self.unbind(_is_open=closed)
                callback()

        self.bind(_is_open=closed)

    def show(self):
        self.card.clear_widgets()
        self.budgets_row = self._row("Budgets", (BUDGETS,))
        self.card.add_widget(self.budgets_row)
        self.card.add_widget(menu_divider())
        self.card.add_widget(menu_header("CUSTOM"))
        self.identifier_rows = [self._row(text, ("identifier", kind)) for kind, text in IDENTIFIER_LISTS.items()]
        self.card.add_widget(self._group(self.identifier_rows))
        self.card.add_widget(menu_divider())
        self.settings_row = self._row("Settings", (SETTINGS,), GearIcon())
        self.import_row = self._row("Import CSV", (IMPORT,))
        self.card.add_widget(self._group([self.import_row, self.settings_row]))
        self.rows = [self.budgets_row] + self.identifier_rows + [self.import_row, self.settings_row]

        # Worked out from the row sizes, since the card isn't laid out yet: Budgets on its own, then two groups of rows #
        # with spacing between their rows, but not between groups #
        rows = len(self.rows)
        self.height = (2 * CARD_PADDING + HEADER_HEIGHT + 2 * DIVIDER_HEIGHT + 5 * self.card.spacing
                       + rows * ROW_HEIGHT + (rows - 3) * ROW_SPACING)

    def _row(self, text, value, icon=None):
        row = MenuRow(text, value, icon)
        row.bind(on_release=lambda row: self.pick(row.value))
        return row

    @staticmethod
    def _group(rows):
        group = BoxLayout(orientation="vertical", spacing=ROW_SPACING, size_hint_y=None,
                          height=len(rows) * ROW_HEIGHT + (len(rows) - 1) * ROW_SPACING)
        for row in rows:
            group.add_widget(row)
        return group

## THE BUTTON ##

class MenuButton(RoundedButton):
    def __init__(self, app=None, **kwargs):
        super().__init__(**kwargs)
        follow_bar_button(self)
        self.app = app
        self.opened = None      # The list or budget list opened from the menu, while it's open #
        self.menu = AppMenu(on_pick=self._picked)
        self.bind(on_release=lambda inst: self.open_menu())

        with self.canvas.after:
            Color(1, 1, 1, 1)
            self.bars = [Line(width=dp(1.5), cap="round") for _ in range(3)]

        self.bind(pos=self.update_icon, size=self.update_icon)

    def open_menu(self):
        # A menu that's still closing stays on screen for a moment; tapping again then does nothing #
        if self.menu.parent is not None:
            return
        self.menu.show()
        self.menu.open_under(self)

    def _picked(self, value):
        # The menu stays open under what it opened, so a second quick tap on a row would open it again; it's ignored #
        # until that's closed #
        if self.app is None or self.opened is not None:
            return
        if value[0] == SETTINGS:
            self.app.open_settings()
            return
        if value[0] == IMPORT:
            self.app.open_import()
            return
        if value[0] == BUDGETS:
            popup = BudgetListPopup(self.app)
            popup.open()
        else:
            popup = open_identifier_list(self.app, value[1])
        # The menu closes along with it, so backing out goes straight to the main page #
        self.opened = popup
        popup.bind(on_dismiss=lambda *args: self._closed())

    def _closed(self):
        self.opened = None
        self.menu.dismiss()

    def update_icon(self, *args):
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        half_w = dp(10)
        gap = dp(6)

        for i, bar in enumerate(self.bars):
            y = cy + (1 - i) * gap
            bar.points = [cx - half_w, y, cx + half_w, y]
