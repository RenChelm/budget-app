from kivy.uix.boxlayout import BoxLayout
from kivy.graphics import Color, Line, Triangle
from kivy.metrics import dp

from ui.budget.budget_menu import TITLE_BORDER_COLOR, TOP_BAR_COLOR
from ui.buttons.rounded_button import RoundedButton
from ui.common.card_menu import (
    CARD_PADDING, DIVIDER_HEIGHT, HEADER_HEIGHT, ROW_HEIGHT, ROW_SPACING, CardMenu, MenuRow, menu_divider, menu_header
)

SORT_LABELS = {"date": "Date", "amount": "Amount"}
ORDER_LABELS = {                                        # Descending (True) first, as a new sort starts #
    "date": {True: "Newest first", False: "Oldest first"},
    "amount": {True: "Largest first", False: "Smallest first"},
}
SORT_MENU_WIDTH = dp(180)

## SORT ICON (UP + DOWN ARROW) ##
# The same rounded button as the budget title (the top bar's green, a shade darker outline, darker while pressed), #
# square and as tall as the title #

SORT_BUTTON_SIZE = dp(40)

class SortIconButton(RoundedButton):
    def __init__(self, **kwargs):
        super().__init__(fill_color=TOP_BAR_COLOR, border_color=TITLE_BORDER_COLOR, **kwargs)

        with self.canvas.after:
            Color(1, 1, 1, 1)
            self.up_shaft = Line(width=dp(1.3))
            self.up_head = Triangle()
            self.down_shaft = Line(width=dp(1.3))
            self.down_head = Triangle()

        self.bind(pos=self.update_icon, size=self.update_icon)

    def update_icon(self, *args):
        cx, cy = self.x + self.width / 2, self.y + self.height / 2
        half_h = dp(9)
        offset = dp(4.5)
        head = dp(4.5)

        # Up arrow (left) #
        ux = cx - offset
        self.up_shaft.points = [ux, cy - half_h, ux, cy + half_h - head]
        self.up_head.points = [ux - head, cy + half_h - head, ux + head, cy + half_h - head, ux, cy + half_h]

        # Down arrow (right) #
        dx = cx + offset
        self.down_shaft.points = [dx, cy + half_h, dx, cy - half_h + head]
        self.down_head.points = [dx - head, cy - half_h + head, dx + head, cy - half_h + head, dx, cy - half_h]

## SORT MENU (THE SAME CARD AS THE BUDGET MENU) ##
# "SORT BY" Date or Amount, then "ORDER" (newest/oldest first, or largest/smallest first), each with a check on #
# the one in use. It stays open as they're picked, so both can be changed at once; only tapping outside it or the #
# back key closes it #

class SortMenu(CardMenu):
    def __init__(self, on_pick, **kwargs):
        super().__init__(on_pick, width=SORT_MENU_WIDTH, **kwargs)
        self.method_rows = []
        self.order_rows = []

    def show(self, sort_by, descending):
        self.card.clear_widgets()
        self.method_rows = self._section("SORT BY", [(text, ("sort_by", method)) for method, text in SORT_LABELS.items()])
        self.card.add_widget(menu_divider())
        self.order_rows = self._section("ORDER", [("", ("descending", order)) for order in (True, False)])
        self.update(sort_by, descending)

        # Worked out from the row sizes, since the card isn't laid out yet #
        rows = len(self.method_rows) + len(self.order_rows)
        self.height = (2 * CARD_PADDING + 2 * HEADER_HEIGHT + DIVIDER_HEIGHT + 4 * self.card.spacing
                       + rows * ROW_HEIGHT + (rows - 2) * ROW_SPACING)

    def update(self, sort_by, descending):
        # Moves the checks to what's in use, and words the order for the sort (by date or by amount) #
        for row in self.method_rows:
            row.set_selected(row.value[1] == sort_by)
        for row in self.order_rows:
            order = row.value[1]
            row.label.text = ORDER_LABELS[sort_by][order]
            row.set_selected(order == descending)

    def pick(self, value):
        # Unlike the budget menu, picking doesn't close it #
        self.on_pick(value)

    def _section(self, title, options):
        # A header, then a row for each (text, value) #
        self.card.add_widget(menu_header(title))
        group = BoxLayout(orientation="vertical", spacing=ROW_SPACING, size_hint_y=None,
                          height=len(options) * ROW_HEIGHT + (len(options) - 1) * ROW_SPACING)
        rows = []
        for text, value in options:
            row = MenuRow(text, value)
            row.bind(on_release=lambda row: self.pick(row.value))
            rows.append(row)
            group.add_widget(row)
        self.card.add_widget(group)
        return rows

## SORT CONTROLS (JUST THE ICON; TAP IT FOR THE SORT MENU) ##

class SortControls(SortIconButton):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.menu = SortMenu(on_pick=self._picked)
        self.bind(on_release=lambda inst: self.open_menu())

    def open_menu(self):
        # A menu that's still closing stays on screen for a moment; tapping again then does nothing #
        if self.menu.parent is not None:
            return
        self.menu.show(self.app.sort_by, self.app.sort_descending)
        self.menu.open_under(self)

    def _picked(self, value):
        setting, choice = value
        if setting == "sort_by":
            self.select_method(choice)
        elif choice != self.app.sort_descending:
            self.app.toggle_sort_order()
        self.menu.update(self.app.sort_by, self.app.sort_descending)

    def select_method(self, method):
        # Picking the sort already in use leaves its order alone (a new sort starts descending) #
        if method != self.app.sort_by:
            self.app.set_sort_method(method)
