from kivy.config import Config
Config.set('graphics', 'width', '360')
Config.set('graphics', 'height', '800')

from kivy.app import App
from kivy.core.window import Window

from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.widget import Widget
from kivy.uix.screenmanager import ScreenManager, Screen

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp

from datetime import datetime

from ui.transactions.add_transaction_popup import AddTransactionPopup
from ui.transactions.edit_transaction_popup import EditTransactionPopup
from ui.identifiers.identifiers_popup import IdentifiersPopup
from ui.identifiers.name_select_popup import NAME_KINDS
from ui.transactions.sort_controls import SORT_BUTTON_SIZE, SortControls
from ui.buttons.menu_button import MENU_BUTTON_SIZE, MenuButton
from ui.history.history_screen import HistoryScreen
from ui.transactions.week_carousel import WeekCarousel
from ui.history.week_screen import WeekScreen
from ui.budget.budget_list_popup import BudgetListPopup
from ui.budget.budget_menu import ALL_BUDGETS, BudgetTitle
from ui.budget.budget_name_popup import BudgetNamePopup
from ui.budget.carry_over_popup import CarryOverPopup
from ui.system.back_swipe import filter_back_swipes
from ui.system.edge_to_edge import SafeAreaStrip, draw_edge_to_edge
from ui.buttons.rounded_button import RoundedButton
from ui.common.color_utils import contrast_color

from budgets import add_budget, delete_budget, edit_budget, name_problem, rename_budget, replace_settings, settings_for, with_budgets_filled_in
from budget_periods import pending_carry_over, period_bounds, set_carry_over, set_weekly_max, week_summary
from storage import SavedData, decode_budget_settings
from transactions import delete_transaction, rename_in_transactions

KEEP = object()     # update_budget's default for the monthly max: leave it as it was #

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

    return f"Spent: ${week['spent']:.2f}", left, f"Transactions: {week['count']}"

INFO_GAP = dp(10)           # Between the left/over and Spent above it or Transactions below it #

def hug_text(label, gap=0):
    # Wraps at the label's width and is as tall as its lines, plus `gap` above and below; nothing when it's empty #
    # Only the width is fixed: with a height too, Kivy drops the last line well before the text runs out of room #
    def fit(*args):
        label.height = label.texture_size[1] + 2 * gap if label.text else 0
    label.bind(width=lambda inst, val: setattr(inst, "text_size", (inst.width, None)), texture_size=fit, text=fit)
    fit()

class BudgetApp(SavedData, App):
    def build(self):

        # Android moves the app up so the text box being typed in stays above the keyboard #
        Window.softinput_mode = "below_target"

        self.sort_by = "date"
        self.sort_descending = True
        self.carry_over_popup = None
        self.name_popup = None

        # Transactions, categories, saved colors, retailers, brands and budget settings #
        self.load_saved_data(self.user_data_dir, NAME_KINDS)

        root = BoxLayout(orientation="vertical")

        with root.canvas.before:
            Color(0.125, 0.259, 0.188, 1)  # Forest Green
            self.bg_rect = Rectangle(pos=root.pos, size=root.size)

        root.bind(
            pos=lambda i, v: setattr(self.bg_rect, "pos", i.pos),
            size=lambda i, v: setattr(self.bg_rect, "size", i.size)
        )

        ## TOP BAR ##

        top_bar = FloatLayout(size_hint=(1, 0.1))

        top_bar.canvas.before.clear()
        with top_bar.canvas.before:
            Color(0.192, 0.4, 0.29, 1)  # Seafoam Green  
            
            self.top_rect = Rectangle(pos=top_bar.pos, size=top_bar.size)

        top_bar.bind(pos = lambda i, v: setattr(self.top_rect, 'pos', i.pos),
                     size = lambda i, v: setattr(self.top_rect, 'size', i.size))

        # Title is its own layer so it stays centered on any screen width #
        # It names the budget being shown when there's more than one (see update_title); tapping it opens a #
        # menu of every budget to switch to #
        self.title_label = BudgetTitle(
            self,
            size_hint=(None, None),
            height=dp(40),
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        top_bar.add_widget(self.title_label)

        top_bar_controls = BoxLayout(
            pos_hint={"x": 0, "y": 0},
            padding=[dp(6), dp(10)]
        )
        top_bar_controls.add_widget(SortControls(  # Rounded button like the title, just the arrows in it #
            self, size_hint=(None, None), size=(SORT_BUTTON_SIZE, SORT_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        ))
        top_bar_controls.add_widget(Widget())  # Spacer #
        top_bar_controls.add_widget(MenuButton(  # Rounded button like the sort icon; does nothing yet #
            size_hint=(None, None), size=(MENU_BUTTON_SIZE, MENU_BUTTON_SIZE), pos_hint={"center_y": 0.5}
        ))
        top_bar.add_widget(top_bar_controls)

        root.add_widget(top_bar)

        ## MAIN CONTENT AREA ##
        
        main = FloatLayout()

        # The weeks of the current budget period; swipe sideways to change week #
        self.week_carousel = WeekCarousel(
            self,
            size_hint=(1, 0.7),
            pos_hint={"center_y": 0.63}
        )

        main.add_widget(self.week_carousel)

        ## BOTTOM DIVIDER ##

        divider_bot = Widget(
            size_hint=(1, None),
            height=dp(9),
            pos_hint={"y": 0.264}
        )
        with divider_bot.canvas.before:
            Color(0.8, 0.8, 0.8, 1)  # Light Gray
            divider_bot.rect = Rectangle(pos=divider_bot.pos, size=divider_bot.size)

        divider_bot.bind(
            pos=lambda inst, val: setattr(inst.rect, "pos", inst.pos),
            size=lambda inst, val: setattr(inst.rect, "size", inst.size)
        )
        main.add_widget(divider_bot)

        ## TOP DIVIDER ##

        divider_top = Widget(
            size_hint=(1, None),
            height=dp(9),
            pos_hint={"y": 0.984}
        )
        with divider_top.canvas.before:
            Color(0.8, 0.8, 0.8, 1)  # Light Gray
            divider_top.rect = Rectangle(pos=divider_top.pos, size=divider_top.size)

        divider_top.bind(
            pos=lambda inst, val: setattr(inst.rect, "pos", inst.pos),
            size=lambda inst, val: setattr(inst.rect, "size", inst.size)
        )
        main.add_widget(divider_top)


        ## BOTTOM CENTER INFO PANEL ##

        # Spent, the left/over and Transactions are one block, centered between the button clusters, so Spent and #
        # Transactions sit just above and below the left/over and move apart or together as it grows or shrinks #
        info_panel = AnchorLayout(
            anchor_x="center",
            anchor_y="center",
            size_hint=(0.5, None),
            height=dp(185),
            pos_hint={"center_x": 0.5, "y": 0.005}
        )
        info_stack = BoxLayout(orientation="vertical", size_hint_y=None)
        info_stack.bind(minimum_height=info_stack.setter("height"))
        info_panel.add_widget(info_stack)

        ## BOTTOM LEFT BUTTON CLUSTER ##

        btn_cluster_left = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            width=dp(90),
            pos_hint={"x": 0.03, "y": 0.005},     # Far enough in that the screen's rounded corners don't cut it off #
            spacing=dp(3)
        )

        ## SPENDING HISTORY BUTTON ##

        btn_history = RoundedButton(
            text="Spending\nHistory",
            halign="center",
            valign="middle",
            fill_color=(0.51765, 0.878, 0.737, 1),
            color=(0, 0, 0, 1),
            size_hint=(1, None),
            height=dp(91),
            on_release=self.open_history
        )

        ## BUDGET BUTTON ##

        btn_budget = RoundedButton(
            text="Budget",
            halign="center",
            valign="middle",
            fill_color=(0.51765, 0.878, 0.737, 1),
            color=(0, 0, 0, 1),
            size_hint=(1, None),
            height=dp(91),
            on_release=lambda x: BudgetListPopup(self).open()
        )

        # Center text #
        btn_history.text_size = btn_history.size
        btn_history.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
        btn_budget.text_size = btn_budget.size
        btn_budget.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))

        btn_cluster_left.add_widget(btn_history)
        btn_cluster_left.add_widget(btn_budget)
        main.add_widget(btn_cluster_left)

        # Stats for whichever week is showing #
        # The left/over can be up to five lines (the week's, the month's over-by on two lines, and anything added or #
        # subtracted); with nothing there (All Budgets) Spent and Transactions sit right together #
        self.spent_label = Label(text="Spent: $0.00", halign="center", color=(1, 1, 1, 1), size_hint_y=None)
        self.left_label = Label(text="", halign="center", color=(1, 1, 1, 1), size_hint_y=None)
        self.trans_label = Label(text="Transactions: 0", halign="center", color=(1, 1, 1, 1), size_hint_y=None)
        hug_text(self.spent_label)
        hug_text(self.left_label, gap=INFO_GAP)
        hug_text(self.trans_label)

        info_stack.add_widget(self.spent_label)
        info_stack.add_widget(self.left_label)
        info_stack.add_widget(self.trans_label)

        self.week_carousel.bind(index=lambda inst, val: self.update_info_panel())

        main.add_widget(info_panel)

        ## BOTTOM RIGHT BUTTON CLUSTER ##

        btn_cluster = BoxLayout(
            orientation="vertical",
            size_hint=(None, None),
            width=dp(90),
            pos_hint={"right": 0.97, "y": 0.005}, # Far enough in that the screen's rounded corners don't cut it off #
            spacing=dp(3)
        )

        ## ADD BUTTON ##

        btn_add = RoundedButton(
            text="Add",
            halign="center",
            valign="middle",
            fill_color=(0.51765, 0.878, 0.737, 1),
            color=(0, 0, 0, 1),
            size_hint=(1, None),
            height=dp(91),
            on_release=self.open_transaction_window
        )

        ## IDENTIFIERS BUTTON (CATEGORIES, RETAILERS, BRANDS AND PAYMENT METHODS) ##

        btn_identifiers = RoundedButton(
            text="Identifiers",
            halign="center",
            valign="middle",
            fill_color=(0.51765, 0.878, 0.737, 1),
            color=(0, 0, 0, 1),
            size_hint=(1, None),
            height=dp(91),
            on_release=lambda x: IdentifiersPopup(self).open()
        )

        # Center text #
        btn_add.text_size = btn_add.size
        btn_add.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
        btn_identifiers.text_size = btn_identifiers.size
        btn_identifiers.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))

        btn_cluster.add_widget(btn_add)
        btn_cluster.add_widget(btn_identifiers)
        main.add_widget(btn_cluster)

        root.add_widget(main)

        ## SCREENS ##

        self.screen_manager = ScreenManager()

        main_screen = Screen(name="main")
        main_screen.add_widget(root)
        self.screen_manager.add_widget(main_screen)

        self.history_screen = HistoryScreen(self, name="history")
        self.screen_manager.add_widget(self.history_screen)

        self.week_screen = WeekScreen(self, name="week")
        self.screen_manager.add_widget(self.week_screen)

        self.update_display()

        # On Android the app draws behind the status bar, camera and gesture bar; these strips keep the screens clear of them #
        app_root = BoxLayout(orientation="vertical")
        app_root.add_widget(SafeAreaStrip("top", (0.192, 0.4, 0.29, 1)))     # Seafoam Green, like the top bars #
        app_root.add_widget(self.screen_manager)
        app_root.add_widget(SafeAreaStrip(
            "bottom", (0.125, 0.259, 0.188, 1),     # Forest Green, like the background #
            # Temporarily off: thin Light Gray bar for the gesture handle to sit on #
            # bar_color=(0.8, 0.8, 0.8, 1),         # Light Gray, as thin as the dividers #
            # bar_height=dp(9)
        ))

        return app_root

    def on_start(self):
        Window.bind(on_keyboard=self.on_back_key)
        filter_back_swipes()
        draw_edge_to_edge()

        # Budgets saved before there could be more than one are asked for a name first, then about carry-overs #
        if self.budget_needs_name:
            self.ask_budget_name()
        else:
            self.check_carry_over()

    def on_resume(self):
        # The app may have been in the background across a week boundary #
        self.update_display()
        self.show_current_week()
        self.check_carry_over()

    ## SCREEN NAVIGATION - METHODS ##

    def go_to_screen(self, name, direction):
        self.screen_manager.transition.direction = direction
        self.screen_manager.current = name

    def open_history(self, instance=None):
        self.history_screen.refresh()
        self.go_to_screen("history", "left")

    def open_week(self, start, end, week_index):
        self.week_screen.show_period(start, end, week_index)
        self.go_to_screen("week", "left")

    def show_history(self, *args):
        # Returns to the period the week came from, not the current one #
        self.history_screen.refresh(open_start=self.week_screen.carousel.period[0])
        self.go_to_screen("history", "right")

    def show_main(self, *args):
        self.go_to_screen("main", "right")

    def show_current_week(self, now=None):
        self.week_carousel.index = self.week_carousel.week_index_for(now or datetime.now())

    def show_week_of(self, moment):
        # The main page only holds the current period's weeks #
        start, end = self.week_carousel.period
        if start <= moment < end:
            self.week_carousel.index = self.week_carousel.week_index_for(moment)

    def on_back_key(self, window, key, *args):
        # Android back button (Esc on desktop) steps back a screen instead of closing the app #
        if key == 27 and self.screen_manager.current != "main":
            self.screen_manager.current_screen.go_back()
            return True
        return False

    ## BUDGET SETTINGS - METHODS ##

    def update_budget(self, changes, weekly_max, long_week_max=None, monthly_max=KEEP, now=None, budget=None):
        # `changes` holds any of mode, start_day, start_weekday and max_per #
        # The monthly max (monthly mode's other choice) is left as it was unless given #
        # Changes the budget being shown unless another `budget` is named #
        budget = budget or self.current_budget
        settings = {**settings_for(self.budgets, budget), **changes}

        # A new max applies from the current period on, leaving past periods' max as it was #
        current_start = period_bounds(now or datetime.now(), settings)[0]
        self.save_budgets(replace_settings(self.budgets, budget, {
            **settings,
            "weekly_max_history": set_weekly_max(settings["weekly_max_history"], current_start, weekly_max),
            "long_week_max_history": set_weekly_max(settings["long_week_max_history"], current_start, long_week_max),
            "monthly_max_history": (
                settings["monthly_max_history"] if monthly_max is KEEP
                else set_weekly_max(settings["monthly_max_history"], current_start, monthly_max)
            )
        }), self.current_budget)
        self.update_display()

    ## MULTIPLE BUDGETS - METHODS ##

    def ask_budget_name(self):
        # The budget from before there could be more than one keeps its settings and transactions, it just needs a name #
        # Saving the name shown keeps it; the popup can't be closed any other way #
        self.name_popup = BudgetNamePopup(
            self,
            on_save=lambda name: self.rename_budget(self.current_budget, name),
            title="Name Your Budget",
            name=self.current_budget,
            message="You can now keep more than one budget.\nWhat would you like to call this one?",
            auto_dismiss=False
        )

        def on_dismiss(popup):
            self.name_popup = None
            self.check_carry_over()

        self.name_popup.bind(on_dismiss=on_dismiss)
        self.name_popup.open()

    def create_budget(self, name, color=None, show=True):
        # A new budget starts with the default settings and no transactions, and is shown straight away unless `show` is off #
        # Returns why `name` can't be used, or None once it's added #
        problem = name_problem(self.budgets, name)
        if problem:
            return problem
        budgets = add_budget(self.budgets, name, decode_budget_settings(None), color)
        if show:
            self.showing_all = False
        self.save_budgets(budgets, name if show else self.current_budget)
        if show:
            self.after_budget_change()
        else:
            self.update_display()
        return None

    def edit_budget(self, old, new, color):
        # Renames and recolors a budget from the budget list; renaming onto another budget's name merges them, #
        # moving its transactions over. Returns the name to use #
        transactions = with_budgets_filled_in(self.saved_amounts, self.default_budget)
        budgets, new = edit_budget(self.budgets, old, new, color)
        current = new if self.current_budget == old else self.current_budget
        self.save_budgets(budgets, current, needs_name=False if current == new else None)
        self.save_transactions(rename_in_transactions(transactions, "budget", old, new))
        self.update_display()
        return new

    def remove_budget(self, name):
        # Removes a budget from the list; like a removed retailer or brand, its transactions keep its name, so they're #
        # hidden until a budget with that name is added again. Returns why it can't be removed, or None #
        if len(self.budgets) <= 1:
            return "You need at least one budget."
        self.save_transactions(with_budgets_filled_in(self.saved_amounts, self.default_budget))
        budgets = delete_budget(self.budgets, name)
        if name == self.current_budget:
            self.save_budgets(budgets, budgets[0]["name"])
            self.after_budget_change()
        else:
            self.save_budgets(budgets, self.current_budget)
            self.update_display()
        return None

    def rename_budget(self, old, new):
        # Renamed in every transaction that belongs to it too; returns why `new` can't be used, or None once it's renamed #
        problem = name_problem(self.budgets, new, old=old)
        if problem:
            return problem
        current = new if self.current_budget == old else self.current_budget
        self.save_budgets(rename_budget(self.budgets, old, new), current, needs_name=False)
        self.save_transactions(rename_in_transactions(self.saved_amounts, "budget", old, new))
        self.update_display()
        return None

    def switch_budget(self, name):
        if name == self.current_budget and not self.showing_all:
            return
        self.showing_all = False
        self.save_budgets(self.budgets, name)
        self.after_budget_change()

    def show_all_budgets(self):
        # Every budget's transactions together, including removed budgets'; spent and counted, with nothing left or over #
        # Adding a transaction here puts it in the last budget that was shown #
        if self.showing_all:
            return
        self.save_show_all(True)
        self.update_display()
        self.show_current_week()
        self.refresh_history_if_shown()

    def after_budget_change(self):
        # Shows the newly picked budget from its current week, and asks about its own carry-over if it has one #
        self.update_display()
        self.show_current_week()
        self.refresh_history_if_shown()
        self.check_carry_over()

    def refresh_history_if_shown(self):
        # Switching from History's own menu shows the picked budget's history there, from its current period #
        if self.screen_manager.current == "history":
            self.history_screen.refresh()

    def update_title(self):
        # History's title names the same budget, so it's kept in step #
        if getattr(self, "history_screen", None) is not None:
            self.history_screen.update_title()
        if self.showing_all:
            self.title_label.text = ALL_BUDGETS
        else:
            self.title_label.text = self.current_budget if len(self.budgets) > 1 else "Transactions"

    ## CARRY-OVER - METHODS ##

    def check_carry_over(self, now=None):
        # Asks once whether to move what was left (or overspent) in the week/period that just ended onto the current one #
        # Waits while the budget is being named, which asks about it once it's done #
        if self.carry_over_popup is not None or self.name_popup is not None:
            return

        pending = pending_carry_over(self.budget_transactions(), self.budget_settings, now or datetime.now())
        if pending is None:
            return

        self.carry_over_popup = CarryOverPopup(self, *pending, mode=self.budget_settings["mode"])
        self.carry_over_popup.bind(on_dismiss=lambda inst: setattr(self, "carry_over_popup", None))
        self.carry_over_popup.open()

    def set_carry_over(self, span, carried):
        # `span` is the finished week/period, with its leftover or overspend in `carry_over` #
        settings = self.budget_settings
        self.save_budget_settings({
            **settings,
            "carry_overs": set_carry_over(
                settings["carry_overs"],
                settings["mode"],
                span["start"],
                span["end"],
                span["carry_over"]["over"],
                carried
            )
        })
        self.update_display()

        # Later weeks' budgets build on this one, so History is redrawn on the page it was showing #
        if self.screen_manager.current == "history":
            self.history_screen.refresh(open_start=self.history_screen.carousel.current_slide.period["start"])

    ## ADD TRANSACTION WINDOW - METHOD ##
    
    def open_transaction_window(self, instance):
        # Adds to the week being viewed: a past week pre-fills its first day, otherwise blank means now #
        page = self.week_carousel.current_slide
        day = page.start.date() if page.end <= datetime.now() else None
        AddTransactionPopup(self, day=day).open()

    ## CATEGORY SELECTION - METHOD ##

    def select_category(self, category, category_btn, popup):
        self.selected_category = category
        if category_btn is not None:
            category_btn.text = category["name"]
            category_btn.background_normal = ""
            category_btn.background_color = category["color"]
            category_btn.color = contrast_color(category["color"])
        popup.dismiss()

    ## DELETE ENTRY - METHOD ##

    def delete_entry(self, index):
        if 0 <= index < len(self.saved_amounts):
            self.save_transactions(delete_transaction(self.saved_amounts, index))
            self.update_display()

    ## EDIT ENTRY WINDOW - METHOD ##

    def open_edit_window(self, index):
        EditTransactionPopup(self, index).open()

    ## ERROR POPUP - METHOD ##

    def show_error(self, message):
        popup = Popup(
            title="Error",
            content=Label(text=message),
            size_hint=(0.6, 0.3)
        )
        popup.open()

    ## SORTING - METHODS ##
    # The week pages sort with these settings (see sorted_transactions in transactions.py) #

    def set_sort_method(self, method):
        self.sort_by = method
        self.sort_descending = True
        self.update_display()

    def toggle_sort_order(self):
        self.sort_descending = not self.sort_descending
        self.update_display()

    ## UPDATE DISPLAY - METHODS ##

    def update_display(self):
        now = datetime.now()
        start, end = period_bounds(now, self.budget_settings)

        # Rebuild the week pages when a new period begins or the budget settings change #
        if self.week_carousel.period != (start, end):
            self.week_carousel.show_period(start, end, now=now)
        else:
            self.week_carousel.refresh(now)

        if self.week_screen.carousel.period is not None:
            self.week_screen.carousel.refresh(now)

        self.update_info_panel(now)
        self.update_title()

    def update_info_panel(self, now=None):
        page = self.week_carousel.current_slide
        if page is None:
            return

        week = week_summary(self.budget_transactions(), self.budget_settings, page.start, now or datetime.now())
        if week is None:
            return

        self.spent_label.text, self.left_label.text, self.trans_label.text = info_panel_text(week)

        # There's no max across every budget, so instead of "No weekly max set" there's nothing in between #
        if self.showing_all:
            self.left_label.text = ""

if __name__ == "__main__":
    BudgetApp().run()