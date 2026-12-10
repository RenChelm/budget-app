from kivy.config import Config
Config.set('graphics', 'width', '360')
Config.set('graphics', 'height', '800')

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import ScreenManager

from datetime import datetime

from budgets import add_budget, edit_budget, name_problem, rename_budget, replace_settings, settings_for, with_budgets_filled_in
from budget_periods import pending_carry_over, period_bounds, set_carry_over, week_summary, with_maxes
from named_lists import NAME_KINDS, delete_entry
from storage import SavedData, decode_budget_settings
from transactions import delete_transaction, rename_in_transactions
from ui.budget.budget_menu import ALL_BUDGETS
from ui.budget.budget_name_popup import BudgetNamePopup
from ui.budget.carry_over_popup import CarryOverPopup
from ui.buttons.flat_button import show_color
from ui.history.history_screen import HistoryScreen
from ui.history.week_screen import WeekScreen
from ui.main_page import MainPage, info_panel_text
from ui.system.back_swipe import filter_back_swipes
from ui.system.edge_to_edge import SafeAreaStrip, draw_edge_to_edge
from ui.theme import FOREST, SEAFOAM
from ui.transactions.add_transaction_popup import AddTransactionPopup
from ui.transactions.edit_transaction_popup import EditTransactionPopup

class BudgetApp(SavedData, App):
    def build(self):

        # Android moves the app up so the text box being typed in stays above the keyboard #
        Window.softinput_mode = "below_target"

        self.sort_by = "date"
        self.sort_descending = True
        self.carry_over_popup = None
        self.name_popup = None
        self.selected_category = None       # Picked in the add or edit popup that's open #

        # Transactions, categories, saved colors, retailers, brands and budget settings #
        self.load_saved_data(self.user_data_dir, NAME_KINDS)

        ## SCREENS ##

        main_page = MainPage(self, name="main")
        self.title_label = main_page.title_label
        self.week_carousel = main_page.week_carousel
        self.spent_label = main_page.spent_label
        self.left_label = main_page.left_label
        self.trans_label = main_page.trans_label
        self.week_carousel.bind(index=lambda inst, val: self.update_info_panel())

        self.screen_manager = ScreenManager()
        self.screen_manager.add_widget(main_page)

        self.history_screen = HistoryScreen(self, name="history")
        self.screen_manager.add_widget(self.history_screen)

        self.week_screen = WeekScreen(self, name="week")
        self.screen_manager.add_widget(self.week_screen)

        self.update_display()

        # On Android the app draws behind the status bar, camera and gesture bar; these strips keep the screens clear of them #
        app_root = BoxLayout(orientation="vertical")
        app_root.add_widget(SafeAreaStrip("top", SEAFOAM))     # Like the top bars #
        app_root.add_widget(self.screen_manager)
        app_root.add_widget(SafeAreaStrip(
            "bottom", FOREST,     # Like the background #
            # Temporarily off: thin Light Gray bar for the gesture handle to sit on #
            # bar_color=LIGHT_GRAY,         # As thin as the dividers #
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

    def show_current_week(self):
        self.week_carousel.index = self.week_carousel.week_index_for(datetime.now())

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

    def _changed_settings(self, settings, changes=None, now=None, **maxes):
        # `changes` holds any of mode, start_day, start_weekday and max_per; `maxes` are with_maxes' (none leaves them all) #
        # A new max applies from the current period on, leaving past periods' max as it was #
        settings = {**settings, **(changes or {})}
        return with_maxes(settings, period_bounds(now or datetime.now(), settings)[0], **maxes) if maxes else settings

    def update_budget(self, changes, weekly_max, long_week_max=None, now=None, budget=None, **monthly_max):
        # The monthly max (monthly mode's other choice) is left as it was unless given as `monthly_max` #
        # Changes the budget being shown unless another `budget` is named #
        budget = budget or self.current_budget
        settings = self._changed_settings(
            settings_for(self.budgets, budget), changes, now, weekly_max=weekly_max, long_week_max=long_week_max, **monthly_max
        )
        self.save_budgets(replace_settings(self.budgets, budget, settings), self.current_budget)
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

    def create_budget(self, name, color=None, show=True, changes=None):
        # A new budget starts with no transactions and the default settings, plus any `changes` (see _changed_settings), #
        # and is shown straight away unless `show` is off #
        # Returns why `name` can't be used, or None once it's added #
        problem = name_problem(self.budgets, name)
        if problem:
            return problem
        budgets = add_budget(self.budgets, name, self._changed_settings(decode_budget_settings(None), **(changes or {})), color)
        if show:
            self.showing_all = False
        self.save_budgets(budgets, name if show else self.current_budget)
        if show:
            self.after_budget_change()
        else:
            self.update_display()
        return None

    def edit_budget(self, old, new, color, changes=None):
        # Renames and recolors a budget from the budget list; renaming onto another budget's name merges them, #
        # moving its transactions over. `changes` (see _changed_settings) are made to its settings first #
        # Returns the name to use #
        transactions = with_budgets_filled_in(self.saved_amounts, self.default_budget)
        settings = self._changed_settings(settings_for(self.budgets, old), **(changes or {}))
        budgets, new = edit_budget(replace_settings(self.budgets, old, settings), old, new, color)
        current = new if self.current_budget == old else self.current_budget
        self.save_budgets(budgets, current, needs_name=False if current == new else None)
        if new != old:
            self.save_transactions(rename_in_transactions(transactions, "budget", old, new))
        self.update_display()
        return new

    def remove_budget(self, name):
        # Removes a budget from the list; like a removed retailer or brand, its transactions keep its name, so they're #
        # hidden until a budget with that name is added again. Returns why it can't be removed, or None #
        if len(self.budgets) <= 1:
            return "You need at least one budget."
        self.save_transactions(with_budgets_filled_in(self.saved_amounts, self.default_budget))
        budgets = delete_entry(self.budgets, name)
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
        self.history_screen.update_title()
        if self.showing_all:
            self.title_label.text = ALL_BUDGETS
        else:
            self.title_label.text = self.current_budget if len(self.budgets) > 1 else "Transactions"

    ## CARRY-OVER - METHODS ##

    def check_carry_over(self):
        # Asks once whether to move what was left (or overspent) in the week/period that just ended onto the current one #
        # Waits while the budget is being named, which asks about it once it's done #
        if self.carry_over_popup is not None or self.name_popup is not None:
            return

        pending = pending_carry_over(self.history_periods(datetime.now()), self.budget_settings["mode"])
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
            show_color(category_btn, category["color"])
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

        # A week opened from History is laid out again each time it's opened, so it only needs this while it's showing #
        if self.screen_manager.current == "week":
            self.week_screen.carousel.refresh(now)

        self.update_info_panel(now)
        self.update_title()

    def update_info_panel(self, now=None):
        page = self.week_carousel.current_slide
        if page is None:
            return

        week = week_summary(self.history_periods(now or datetime.now(), since=page.start), page.start)
        if week is None:
            return

        self.spent_label.text, self.left_label.text, self.trans_label.text = info_panel_text(week)

        # There's no max across every budget, so instead of "No weekly max set" there's nothing in between #
        if self.showing_all:
            self.left_label.text = ""

if __name__ == "__main__":
    BudgetApp().run()