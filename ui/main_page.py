from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget
from kivy.graphics import Color, Line, RoundedRectangle
from kivy.metrics import dp, sp

from core.budget_periods import format_money
from ui.budget.budget_menu import BudgetTitle
from ui.buttons.menu_button import MENU_BUTTON_SIZE, MenuButton
from ui.buttons.rounded_button import RoundedButton
from ui.buttons.search_button import SEARCH_BUTTON_SIZE, SearchButton
from ui.common.card_look import CARD_BORDER_ALPHA
from ui.common.layout import fill_behind, fill_text, wrap_text
from ui.theme import BLACK, follow, follow_instruction
from ui.transactions.sort_controls import SORT_BUTTON_SIZE, SortControls
from ui.transactions.week_carousel import WeekCarousel

## INFO PANEL TEXT (SPENT, LEFT OR OVER, AND HOW MANY TRANSACTIONS, FOR ONE WEEK'S SUMMARY) ##

# Every amount left or over goes on its own line under what it is, so the text stays clear of the buttons beside it #

def left_text(left):
    return f"Over by:\n${-left:.2f}" if left < 0 else f"Left:\n${left:.2f}"

def month_left_text(month_left):
    return f"Month over by:\n${-month_left:.2f}" if month_left < 0 else f"Left this month:\n${month_left:.2f}"

def info_panel_text(week):
    # Monthly mode's weeks also carry the whole month's left or over (`month_left`), the same in every week of it #
    # With a monthly max that's all there is; with weekly maxes it's shown under the week's own #
    per_month = "month_budget" in week
    month_left = week.get("month_left")
    if per_month:
        left = "No monthly max set" if month_left is None else month_left_text(month_left)
    elif week["left"] is None:
        left = "No weekly max set"
    else:
        left = left_text(week["left"])
        if month_left is not None:
            left += f"\n{month_left_text(month_left)}"

    if week["carried_in"] > 0:
        left += f"\n(${week['carried_in']:.2f} added)"
    elif week["carried_in"] < 0:
        left += f"\n(${-week['carried_in']:.2f} subtracted)"

    return f"Spent: {format_money(week['spent'])}", left, f"Transactions: {week['count']}"

def week_label(start):
    # Names the week the panel is showing when the whole month is listed (its divider says the same) #
    return f"Week of {start:%b} {start.day}"

TOP_BUTTON_GAP = dp(6)      # Between the search and menu buttons #
INFO_GAP = dp(10)           # Between the left/over and Spent above it or Transactions below it #

## WHAT FLOATS OVER THE BOTTOM OF THE TRANSACTIONS ##
# Statistics and Add are rounded squares in the corners, with the week's stats between them on a see-through #
# backdrop; the transactions run underneath, all the way to the bottom of the screen #

FLOAT_MARGIN = dp(14)       # From the screen's edges, far enough in that its rounded corners don't cut anything off #
FLOAT_GAP = dp(8)           # Between the squares and the stats #
SQUARE_SIZE = dp(78)
SQUARE_BORDER_SHADE = 0.6   # The squares' outline: their fill this much as bright, so they stand out over the rows #
SQUARE_BORDER_WIDTH = dp(1.5)
PANEL_PADDING = dp(8)
PANEL_ALPHA = 0.85          # The backdrop's see-through card color #
PANEL_RADIUS = dp(14)

def square_border(fill):
    return (*(part * SQUARE_BORDER_SHADE for part in fill[:3]), fill[3])

def paint_square(button, scheme):
    # The color scheme's accent, outlined a few shades darker (both darken further while pressed) #
    button.fill_color = scheme["accent"]
    button.border_color = square_border(scheme["accent"])

class StatsPanel(AnchorLayout):
    # Spent, the left/over and Transactions (`stack`) centered on a rounded, see-through card; at least as tall as the #
    # squares, and taller (growing upward) when there's more to say. Taps on it don't reach the transaction under it #
    def __init__(self, stack, **kwargs):
        super().__init__(size_hint_y=None, padding=PANEL_PADDING, **kwargs)
        self.stack = stack
        self.add_widget(stack)
        with self.canvas.before:
            backdrop = Color()
            self.backdrop = RoundedRectangle(radius=[PANEL_RADIUS])
            outline = Color()
            self.outline = Line(width=dp(1))
        follow_instruction(self, backdrop, "card", alpha=PANEL_ALPHA)
        follow_instruction(self, outline, "accent", alpha=CARD_BORDER_ALPHA)
        self.bind(pos=self._draw, size=self._draw)
        stack.bind(height=self._fit)
        self._fit()

    def _fit(self, *args):
        self.height = max(SQUARE_SIZE, self.stack.height + 2 * PANEL_PADDING)

    def _draw(self, *args):
        self.backdrop.pos, self.backdrop.size = self.pos, self.size
        self.outline.rounded_rectangle = (self.x, self.y, self.width, self.height, PANEL_RADIUS)

    def on_touch_down(self, touch):
        return self.collide_point(*touch.pos) or super().on_touch_down(touch)

## THE MAIN PAGE: TOP BAR, THEN THE WEEKS OF THE CURRENT BUDGET PERIOD WITH THE BUTTONS AND STATS FLOATING OVER THEM ##

class MainPage(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app

        layout = BoxLayout(orientation="vertical")
        fill_behind(layout, "background")
        layout.add_widget(self._make_top_bar())

        main = FloatLayout()

        # Swipe sideways to change week; it fills the page, under what floats over its bottom #
        self.week_carousel = WeekCarousel(app, follow_list_by=True, size_hint=(1, 1), pos_hint={"x": 0, "y": 0})
        main.add_widget(self.week_carousel)

        self.floating = self._make_floating(app)
        main.add_widget(self.floating)

        # The lists end with that much room, so their last transactions can scroll up clear of it #
        self.floating.bind(height=lambda inst, height: setattr(self.week_carousel, "bottom_space", height))
        self.week_carousel.bottom_space = self.floating.height

        layout.add_widget(main)
        self.add_widget(layout)

    def _make_top_bar(self):
        top_bar = FloatLayout(size_hint=(1, 0.1))
        fill_behind(top_bar, "bar")

        # Title is its own layer so it stays centered on any screen width #
        # It names the budget being shown when there's more than one (see update_title in main.py); tapping it opens a #
        # menu of every budget to switch to #
        self.title_label = BudgetTitle(
            self.app, size_hint=(None, None), height=dp(40), pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        top_bar.add_widget(self.title_label)

        controls = BoxLayout(pos_hint={"x": 0, "y": 0}, padding=[dp(6), dp(10)])
        controls.add_widget(SortControls(
            self.app, size_hint=(None, None), size=(SORT_BUTTON_SIZE, SORT_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        ))
        controls.add_widget(Widget())  # Spacer #
        self.search_btn = SearchButton(  # Opens the Search screen #
            self.app, size_hint=(None, None), size=(SEARCH_BUTTON_SIZE, SEARCH_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        )
        controls.add_widget(self.search_btn)
        controls.add_widget(Widget(size_hint_x=None, width=TOP_BUTTON_GAP))
        controls.add_widget(MenuButton(  # Opens the app menu (budgets, the Custom lists, Import CSV and Settings) #
            self.app, size_hint=(None, None), size=(MENU_BUTTON_SIZE, MENU_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        ))
        top_bar.add_widget(controls)
        return top_bar

    def _make_floating(self, app):
        # A see-through strip across the bottom: the squares sit on its floor and the stats between them grow upward #
        # Taps between them go through to the transactions #
        strip = BoxLayout(size_hint=(1, None), pos_hint={"x": 0, "y": 0}, padding=FLOAT_MARGIN, spacing=FLOAT_GAP)
        # Opens a popup to choose Spending History or Predicted Spending #
        self.history_btn = self._make_square("Statistics", app.open_spending_popup)
        self.add_btn = self._make_square("Add", app.open_transaction_window)
        self.stats_panel = self._make_info_panel()

        strip.add_widget(self.history_btn)
        strip.add_widget(self.stats_panel)
        strip.add_widget(self.add_btn)
        fit = lambda *args: setattr(strip, "height", max(SQUARE_SIZE, self.stats_panel.height) + 2 * FLOAT_MARGIN)
        self.stats_panel.bind(height=fit)
        fit()
        return strip

    def _make_square(self, text, on_release):
        button = RoundedButton(
            text=text, font_size=sp(14), halign="center", valign="middle", color=BLACK,
            size_hint=(None, None), size=(SQUARE_SIZE, SQUARE_SIZE), border_width=SQUARE_BORDER_WIDTH, on_release=on_release
        )
        follow(button, paint_square)
        return fill_text(button)

    def _make_info_panel(self):
        # Spent, the left/over and Transactions are one block, so Spent and Transactions sit just above and below the #
        # left/over and move apart or together as it grows or shrinks; it's centered up and down in the panel #
        # The left/over can be up to five lines (the week's, the month's over-by on two lines, and anything added or #
        # subtracted); with nothing there (All Budgets) Spent and Transactions sit right together #
        stack = BoxLayout(orientation="vertical", size_hint_y=None)
        stack.bind(minimum_height=stack.setter("height"))

        self.spent_label = wrap_text(Label(halign="center"))
        self.left_label = wrap_text(Label(halign="center"), gap=INFO_GAP)
        self.trans_label = wrap_text(Label(halign="center"))
        for label in (self.spent_label, self.left_label, self.trans_label):
            stack.add_widget(label)
        return StatsPanel(stack)
