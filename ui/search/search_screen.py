from datetime import datetime

from kivy.clock import Clock
from kivy.graphics import Color, Line
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.metrics import dp, sp

from core.budget_periods import format_period, format_range
from core.search import FIELDS, SCOPES, results_text, scope_bounds, search_transactions, step_scope
from ui.buttons.chevron_button import ChevronButton
from ui.buttons.rounded_button import RoundedButton
from ui.common.back_screen import BackScreen
from ui.common.card_menu import CARD_PADDING, HEADER_HEIGHT, ROW_HEIGHT as MENU_ROW_HEIGHT, ROW_SPACING, CardMenu, MenuRow, menu_header
from ui.common.layout import fill_text
from ui.inputs.choice_row import ChoiceRow
from ui.inputs.text_box import TextBox
from ui.theme import follow_bar_button
from ui.transactions.entry_row import ROW_HEIGHT, EntryRow, row_data
from ui.transactions.week_carousel import category_opacity

SIDE_PADDING = dp(10)
FIELD_BUTTON_WIDTH = dp(124)        # Room for "Payment Method" #
FIELD_MENU_WIDTH = dp(210)          # Room for "Retailer/Platform" and its check #
HINT_COLOR = (1, 1, 1, 0.65)
SEARCH_DELAY = 0.15                 # Seconds after the last key before searching, so a long list isn't searched every key #

EMPTY_QUERY_TEXT = "Search by amount, date, category, note,\nretailer, brand or payment method."

## SEARCH IN BUTTON (WHAT'S BEING SEARCHED, WITH A SMALL DOWN ARROW LIKE THE BUDGET TITLE'S) ##

class FieldButton(RoundedButton):
    def __init__(self, **kwargs):
        super().__init__(font_size=sp(13), shorten=True, shorten_from="right", halign="center", valign="middle",
                         padding=[dp(8), 0, dp(20), 0], size_hint_x=None, width=FIELD_BUTTON_WIDTH, **kwargs)
        follow_bar_button(self)
        with self.canvas.after:
            Color(1, 1, 1, 1)
            self.chevron = Line(width=dp(1.3), cap="round", joint="round")
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        # The padding (room for the arrow) is inside the text size, so it's the button's whole size #
        self.text_size = self.size
        cx, cy, half = self.right - dp(13), self.center_y, dp(4)
        self.chevron.points = [cx - half, cy + half / 2, cx, cy - half / 2, cx + half, cy + half / 2]

## SEARCH IN MENU (THE SAME CARD AS THE SORT MENU: EVERYTHING, OR ONE FIELD, WITH A CHECK ON THE ONE IN USE) ##

class SearchFieldMenu(CardMenu):
    def __init__(self, on_pick, **kwargs):
        super().__init__(on_pick, width=FIELD_MENU_WIDTH, **kwargs)
        self.rows = []

    def show(self, field):
        self.card.clear_widgets()
        self.card.add_widget(menu_header("SEARCH IN"))
        group = BoxLayout(orientation="vertical", spacing=ROW_SPACING, size_hint_y=None,
                          height=len(FIELDS) * MENU_ROW_HEIGHT + (len(FIELDS) - 1) * ROW_SPACING)
        self.rows = []
        for key, text in FIELDS.items():
            row = MenuRow(text, key, selected=key == field)
            row.bind(on_release=lambda row: self.pick(row.value))
            self.rows.append(row)
            group.add_widget(row)
        self.card.add_widget(group)

        # Worked out from the row sizes, since the card isn't laid out yet #
        self.height = 2 * CARD_PADDING + HEADER_HEIGHT + self.card.spacing + group.height

## SEARCH SCREEN (OPENED BY THE SEARCH BUTTON, LEFT OF THE THREE-BAR MENU) ##
# A search box with what to search in beside it, then All Time, Month or Week. Month and Week start on the current #
# one, and the arrows step back (and forward again) through earlier ones. What's found is listed below like the week #
# lists, sorted the same way, and tapping a row edits it. It searches the budget being shown (every budget's #
# transactions in All Budgets) #

class SearchScreen(BackScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, title="Search", **kwargs)
        self.field = "all"
        self.scope = "all"
        self.bounds = None      # The month or week being searched, or None for All Time #
        self.results = []

        controls = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8),
                             padding=[SIDE_PADDING, dp(10), SIDE_PADDING, dp(4)])

        ## SEARCH BOX AND SEARCH IN ##

        search_row = BoxLayout(size_hint_y=None, height=dp(42), spacing=dp(6))
        self.search_box = TextBox(hint_text="Search transactions", multiline=False, write_tab=False)
        self.search_box.bind(text=lambda inst, text: self._search_soon())
        self._search_soon = Clock.create_trigger(lambda dt: self.refresh(), SEARCH_DELAY)
        search_row.add_widget(self.search_box)

        self.field_button = FieldButton()
        self.field_button.bind(on_release=lambda inst: self.open_field_menu())
        self.field_menu = SearchFieldMenu(on_pick=self.set_field)
        search_row.add_widget(self.field_button)
        controls.add_widget(search_row)

        ## ALL TIME, MONTH OR WEEK ##

        self.scope_row = ChoiceRow(SCOPES, size_hint_y=None, height=dp(36))
        self.scope_row.value = self.scope
        self.scope_row.bind(value=lambda inst, scope: self.set_scope(scope))
        controls.add_widget(self.scope_row)

        ## THE MONTH OR WEEK (ARROWS STEP THROUGH THEM; HIDDEN, NOT REMOVED, SO THE TEXT STAYS CENTERED) ##

        period_row = BoxLayout(size_hint_y=None, height=dp(30))
        self.prev_btn = ChevronButton(pointing="left", size_hint_x=None, width=dp(44))
        self.prev_btn.bind(on_release=lambda inst: self.step(-1))
        self.period_label = Label(font_size=sp(15), bold=True)
        self.next_btn = ChevronButton(pointing="right", size_hint_x=None, width=dp(44))
        self.next_btn.bind(on_release=lambda inst: self.step(1))
        for widget in (self.prev_btn, self.period_label, self.next_btn):
            period_row.add_widget(widget)
        controls.add_widget(period_row)

        ## HOW MANY WERE FOUND AND WHAT THEY ADD UP TO ##

        self.results_label = fill_text(Label(font_size=sp(13), color=HINT_COLOR, halign="center", valign="middle",
                                             size_hint_y=None, height=dp(18)))
        controls.add_widget(self.results_label)

        controls.height = sum(child.height for child in controls.children) + 3 * controls.spacing + dp(14)
        self.layout.add_widget(controls)

        ## WHAT WAS FOUND ##

        body = FloatLayout()
        self.rv = RecycleView(do_scroll_x=False, pos_hint={"x": 0, "y": 0})
        # Every row is the same height, as in the week lists #
        rows = RecycleBoxLayout(default_size=(None, ROW_HEIGHT), default_size_hint=(1, None), size_hint=(1, None),
                                orientation="vertical")
        rows.bind(minimum_height=rows.setter("height"))
        self.rv.add_widget(rows)
        self.rv.layout_manager = rows
        self.rv.viewclass = EntryRow
        self.rv.data = []

        self.empty_label = Label(font_size=sp(14), color=HINT_COLOR, halign="center", size_hint=(1, None),
                                 height=dp(70), pos_hint={"x": 0, "top": 1})
        body.add_widget(self.rv)
        body.add_widget(self.empty_label)
        self.layout.add_widget(body)

        self.refresh()

    ## CHANGING WHAT'S SEARCHED ##

    def open_field_menu(self):
        # A menu that's still closing stays on screen for a moment; tapping again then does nothing #
        if self.field_menu.parent is not None:
            return
        self.field_menu.show(self.field)
        self.field_menu.open_under(self.field_button)

    def set_field(self, field):
        self.field = field
        self.refresh()

    def set_scope(self, scope, now=None):
        # Month and Week start on the current one #
        self.scope = scope
        self.scope_row.value = scope
        self.bounds = scope_bounds(scope, now or datetime.now(), self.app.budget_settings)
        self.refresh(now)

    def step(self, direction, now=None):
        # To the month or week before (-1) or after (1), never past the current one or before the first transaction #
        if self.bounds is None or not self._can_step(direction, now or datetime.now()):
            return
        self.bounds = step_scope(self.scope, self.bounds, self.app.budget_settings, direction)
        self.refresh(now)

    def _can_step(self, direction, now):
        if direction > 0:
            return self.bounds[1] <= now
        first = min((entry["timestamp"] for entry in self.app.budget_transactions()), default=None)
        return first is not None and first < self.bounds[0]

    ## SHOWING WHAT'S FOUND ##

    def on_enter(self, *args):
        # Ready to type straight away (opening the keyboard on a phone) #
        if not self.search_box.text:
            self.search_box.focus = True

    def show(self, now=None):
        # Opened from the app menu: the budget (or its settings) may have changed since, so a month or week is #
        # worked out again, from the current one #
        if self.scope != "all":
            self.bounds = scope_bounds(self.scope, now or datetime.now(), self.app.budget_settings)
        self.refresh(now)

    def refresh(self, now=None):
        now = now or datetime.now()
        app = self.app
        self.field_button.text = FIELDS[self.field]
        self.scope_row.update_buttons()         # In case only the color scheme changed #
        self._show_period(now)

        query = self.search_box.text
        self.results = search_transactions(
            app.saved_amounts, query, self.field, self.bounds, keep=app.in_current_budget,
            sort_by=app.sort_by, descending=app.sort_descending
        )
        opacity = category_opacity(app)
        self.rv.data = [row_data(index, entry, opacity) for index, entry in self.results]

        searching = bool(query.split())
        self.results_label.text = results_text(self.results) if searching else ""
        if not searching:
            self.empty_label.text = EMPTY_QUERY_TEXT
        elif not self.results:
            self.empty_label.text = "No transactions found."
        else:
            self.empty_label.text = ""

    def _show_period(self, now):
        if self.bounds is None:
            self.period_label.text = "Every transaction"
        else:
            start, end = self.bounds
            current = start <= now < end
            if self.scope == "month":
                name = format_period(start, end, self.app.budget_settings["mode"], with_year=True)
                self.period_label.text = f"This Month · {name}" if current else name
            else:
                name = format_range(start, end, with_year=True)
                self.period_label.text = f"This Week · {name}" if current else name
        for button, direction in ((self.prev_btn, -1), (self.next_btn, 1)):
            usable = self.bounds is not None and self._can_step(direction, now)
            button.disabled = not usable
            button.opacity = 1 if usable else 0

    def go_back(self):
        self.search_box.focus = False
        self.app.show_main()
