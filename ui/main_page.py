from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.widget import Widget
from kivy.metrics import dp

from budget_periods import format_money
from ui.budget.budget_list_popup import BudgetListPopup
from ui.budget.budget_menu import BudgetTitle
from ui.buttons.menu_button import MENU_BUTTON_SIZE, MenuButton
from ui.buttons.rounded_button import RoundedButton
from ui.common.layout import fill_behind, fill_text, wrap_text
from ui.identifiers.identifiers_popup import IdentifiersPopup
from ui.theme import BLACK, FOREST, LIGHT_GRAY, SEAFOAM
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

INFO_GAP = dp(10)           # Between the left/over and Spent above it or Transactions below it #

## THE MAIN PAGE: TOP BAR, THE WEEKS OF THE CURRENT BUDGET PERIOD, AND THE WEEK'S STATS BETWEEN THE MAIN BUTTONS ##

class MainPage(Screen):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app

        layout = BoxLayout(orientation="vertical")
        fill_behind(layout, FOREST)
        layout.add_widget(self._make_top_bar())

        main = FloatLayout()

        # Swipe sideways to change week #
        self.week_carousel = WeekCarousel(app, size_hint=(1, 0.7), pos_hint={"center_y": 0.63})
        main.add_widget(self.week_carousel)
        main.add_widget(self._make_divider(0.264))
        main.add_widget(self._make_divider(0.984))

        # Far enough in that the screen's rounded corners don't cut the buttons off #
        main.add_widget(self._make_buttons(
            {"x": 0.03}, ("Spending\nHistory", app.open_history), ("Budget", lambda inst: BudgetListPopup(app).open())
        ))
        main.add_widget(self._make_info_panel())
        main.add_widget(self._make_buttons(
            {"right": 0.97}, ("Add", app.open_transaction_window), ("Identifiers", lambda inst: IdentifiersPopup(app).open())
        ))

        layout.add_widget(main)
        self.add_widget(layout)

    def _make_top_bar(self):
        top_bar = FloatLayout(size_hint=(1, 0.1))
        fill_behind(top_bar, SEAFOAM)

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
        controls.add_widget(MenuButton(  # Does nothing yet #
            size_hint=(None, None), size=(MENU_BUTTON_SIZE, MENU_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        ))
        top_bar.add_widget(controls)
        return top_bar

    def _make_divider(self, y):
        divider = Widget(size_hint=(1, None), height=dp(9), pos_hint={"y": y})
        fill_behind(divider, LIGHT_GRAY)
        return divider

    def _make_buttons(self, side, *buttons):
        # A column of (text, what it does) buttons against one side of the screen #
        column = BoxLayout(
            orientation="vertical", size_hint=(None, None), width=dp(90), pos_hint={**side, "y": 0.005}, spacing=dp(3)
        )
        for text, on_release in buttons:
            column.add_widget(fill_text(RoundedButton(
                text=text, halign="center", valign="middle", color=BLACK, size_hint=(1, None), height=dp(91), on_release=on_release
            )))
        return column

    def _make_info_panel(self):
        # Spent, the left/over and Transactions are one block, centered between the buttons, so Spent and #
        # Transactions sit just above and below the left/over and move apart or together as it grows or shrinks #
        # The left/over can be up to five lines (the week's, the month's over-by on two lines, and anything added or #
        # subtracted); with nothing there (All Budgets) Spent and Transactions sit right together #
        panel = AnchorLayout(size_hint=(0.5, None), height=dp(185), pos_hint={"center_x": 0.5, "y": 0.005})
        stack = BoxLayout(orientation="vertical", size_hint_y=None)
        stack.bind(minimum_height=stack.setter("height"))
        panel.add_widget(stack)

        self.spent_label = wrap_text(Label(halign="center"))
        self.left_label = wrap_text(Label(halign="center"), gap=INFO_GAP)
        self.trans_label = wrap_text(Label(halign="center"))
        for label in (self.spent_label, self.left_label, self.trans_label):
            stack.add_widget(label)
        return panel
