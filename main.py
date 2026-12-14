from kivy.config import Config
Config.set('graphics', 'width', '360')
Config.set('graphics', 'height', '800')

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager

from datetime import datetime

from core.budgets import add_budget, edit_budget, name_problem, rename_budget, replace_settings, settings_for, with_budgets_filled_in
from core.budget_periods import pending_carry_over, period_bounds, set_carry_over, week_summary, with_maxes, with_period_changes
from core.named_lists import NAME_KINDS, delete_entry
from core.statement_import import mark_seen, read_statement, to_transaction
from core.storage import SavedData, decode_budget_settings, with_app_changes
from core.transactions import delete_transaction, rename_in_transactions
from ui.budget.budget_menu import ALL_BUDGETS
from ui.budget.budget_name_popup import BudgetNamePopup
from ui.budget.carry_over_popup import CarryOverPopup
from ui.common.card_popup import CardPopup
from ui.buttons.flat_button import show_color
from ui.history.history_screen import HistoryScreen
from ui.history.spending_popup import SpendingPopup
from ui.history.week_screen import WeekScreen
from ui.importing.file_picker import pick_file
from ui.importing.import_popup import ImportPopup
from ui.main_page import MainPage, info_panel_text, week_label
from ui.predictions.predictions_screen import PredictionsScreen
from ui.search.search_screen import SearchScreen
from ui.settings.settings_screen import SettingsScreen
from ui import theme
from ui.system.back_swipe import filter_back_swipes
from ui.system.edge_to_edge import SafeAreaStrip, draw_edge_to_edge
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
        self.importing = False      # From picking a bank statement until it's imported or backed out of #
        self.selected_category = None       # Picked in the add or edit popup that's open #

        # Transactions, categories, saved colors, retailers, brands and budget settings #
        self.load_saved_data(self.user_data_dir, NAME_KINDS)

        # The screens are made in the colors they open with #
        theme.set_scheme(self.color_scheme())

        ## SCREENS ##

        main_page = MainPage(self, name="main")
        self.title_label = main_page.title_label
        self.week_carousel = main_page.week_carousel
        self.spent_label = main_page.spent_label
        self.left_label = main_page.left_label
        self.trans_label = main_page.trans_label
        self.week_carousel.bind(index=lambda inst, val: self.update_info_panel())
        # With the whole month in one list, the panel follows the week taking up most of the screen #
        self.week_carousel.bind(visible_week=lambda inst, val: self.update_info_panel())

        self.screen_manager = ScreenManager()
        self.screen_manager.add_widget(main_page)

        self.history_screen = HistoryScreen(self, name="history")
        self.screen_manager.add_widget(self.history_screen)

        self.week_screen = WeekScreen(self, name="week")
        self.screen_manager.add_widget(self.week_screen)

        self.settings_screen = SettingsScreen(self, name="settings")
        self.screen_manager.add_widget(self.settings_screen)

        self.search_screen = SearchScreen(self, name="search")
        self.screen_manager.add_widget(self.search_screen)

        self.predictions_screen = PredictionsScreen(self, name="predictions")
        self.screen_manager.add_widget(self.predictions_screen)

        self.update_display()

        # On Android the app draws behind the status bar, camera and gesture bar; these strips keep the screens clear of them #
        app_root = BoxLayout(orientation="vertical")
        app_root.add_widget(SafeAreaStrip("top", "bar"))     # Like the top bars #
        app_root.add_widget(self.screen_manager)
        app_root.add_widget(SafeAreaStrip(
            "bottom", "background",     # Like the background #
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

    def open_spending_popup(self, instance=None):
        # The Statistics button: Spending History or Predicted Spending #
        popup = SpendingPopup(self)
        popup.open()
        return popup

    def open_predictions(self):
        self.predictions_screen.refresh()
        self.go_to_screen("predictions", "left")

    def open_history(self, instance=None):
        self.history_screen.refresh()
        self.go_to_screen("history", "left")

    def open_week(self, start, end, week_index):
        self.week_screen.show_period(start, end, week_index)
        self.go_to_screen("week", "left")

    def open_settings(self):
        self.settings_screen.refresh()
        self.go_to_screen("settings", "left")

    def open_search(self):
        self.search_screen.show()
        self.go_to_screen("search", "left")

    def show_history(self, *args):
        # Returns to the period the week came from, not the current one #
        self.history_screen.refresh(open_start=self.week_screen.carousel.period[0])
        self.go_to_screen("history", "right")

    def show_main(self, *args):
        self.go_to_screen("main", "right")

    def show_current_week(self):
        self.week_carousel.show_week_of(datetime.now())

    def show_week_of(self, moment):
        # The main page only holds the current period's weeks #
        start, end = self.week_carousel.period
        if start <= moment < end:
            self.week_carousel.show_week_of(moment)

    def on_back_key(self, window, key, *args):
        # Android back button (Esc on desktop) steps back a screen instead of closing the app #
        if key == 27 and self.screen_manager.current != "main":
            self.screen_manager.current_screen.go_back()
            return True
        return False

    ## BUDGET SETTINGS - METHODS ##

    def _changed_settings(self, settings, changes=None, now=None, **maxes):
        # `changes` holds any of mode, start_day, start_weekday, start_on and max_per (see with_period_changes); #
        # `maxes` are with_maxes' (none leaves them all) #
        # A new max applies from the current period on, leaving past periods' max as it was #
        now = now or datetime.now()
        settings = with_period_changes(settings, changes or {}, now)
        return with_maxes(settings, period_bounds(now, settings)[0], **maxes) if maxes else settings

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
        # Waits while the budget is being named or a statement imported, which ask about it once they're done #
        if self.carry_over_popup is not None or self.name_popup is not None or self.importing:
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

    ## IMPORTING A BANK STATEMENT - METHODS ##

    def open_import(self):
        # Pick a file, say how to read it, choose which of its transactions to add (see ui/importing/) #
        # Coming back from Android's file picker resumes the app, which mustn't ask about carry-overs partway #
        if self.importing:
            return
        self.importing = True
        pick_file(self.open_statement, self.end_import)

    def open_statement(self, data):
        try:
            popup = ImportPopup(self, read_statement(data))
        except ValueError as error:
            self.end_import(str(error))
            return
        popup.bind(on_dismiss=lambda inst: self.end_import() if not inst.imported else None)
        popup.open()

    def end_import(self, problem=None):
        self.importing = False
        if problem:
            self.show_error(problem)
        else:
            self.check_carry_over()

    def import_rows(self, rows, chosen, account, budget, how):
        # Adds the `chosen` rows, and remembers all of the file's `rows` and `how` to read the account's next file #
        # The transactions are saved first: if the app closes in between, they're matched as already added next time #
        self.save_transactions(self.saved_amounts + [to_transaction(row, account, budget) for row in chosen])
        seen = self.imports.get(account, {}).get("seen", {})
        self.save_imports({**self.imports, account: {**how, "seen": mark_seen(rows, seen)}})
        self.update_display()

        count = len(chosen)
        message = f"Added {count} transaction{'' if count == 1 else 's'}\nto {budget}."
        settings = settings_for(self.budgets, budget)
        if any(row["timestamp"] < period_bounds(datetime.now(), settings)[0] for row in chosen):
            message += "\n\nSome are from past months, so what\nthose had left may have changed."
        popup = self.show_message("Import Finished", message)
        popup.bind(on_dismiss=lambda inst: self.end_import())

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

    ## MESSAGE POPUPS - METHODS ##

    def show_error(self, message):
        self.show_message("Error", message, size_hint=(0.6, 0.3))

    def show_message(self, title, message, size_hint=(0.8, 0.3)):
        popup = CardPopup(
            title=title,
            content=Label(text=message, halign="center"),
            size_hint=size_hint
        )
        popup.open()
        return popup

    ## SORTING - METHODS ##
    # The week pages sort with these settings (see sorted_transactions in transactions.py) #

    def set_sort_method(self, method):
        self.sort_by = method
        self.sort_descending = True
        self.update_display()

    def toggle_sort_order(self):
        self.sort_descending = not self.sort_descending
        self.update_display()

    ## SETTINGS SCREEN - METHODS ##

    def change_app_settings(self, **changes):
        # Saves the Settings screen's changes and shows them straight away #
        old = self.app_settings
        old_all_budgets = self.all_budgets_settings
        new = with_app_changes(old, changes, datetime.now())
        if new == old:
            return
        self.save_app_settings(new)

        if self.showing_all and self.all_budgets_settings is not old_all_budgets:
            # All Budgets' months changed, so the main page shows the month it's in now #
            self.update_display()
            self.show_current_week()
        elif self.week_carousel.whole_period != self.week_carousel.lists_whole_period():
            # The main page's pages are made again, a week each or one for the whole month #
            start, end = self.week_carousel.period
            self.week_carousel.show_period(start, end)
            self.update_info_panel()
        elif (new["category_text"], new["category_opacity"]) != (old["category_text"], old["category_opacity"]):
            self.week_carousel.refresh()

        self.apply_color_scheme()
        if self.screen_manager.current == "settings":
            self.settings_screen.refresh()

    def color_scheme(self):
        # The scheme picked in Settings, or with "Match the budget's color" one made from the shown budget's color #
        # (All Budgets, and a budget with no color, keep the picked one) #
        settings = self.app_settings
        if settings["match_budget"] and not self.showing_all:
            color = next((budget.get("color") for budget in self.budgets if budget["name"] == self.current_budget), None)
            if color:
                return theme.scheme_from_color(color)
        return theme.named_scheme(settings["color_scheme"])

    def apply_color_scheme(self):
        # Screens, top bars, buttons and menus follow the scheme on their own; rows with no category are given #
        # their color as they're laid out, so the lists showing are laid out again #
        if not theme.set_scheme(self.color_scheme()):
            return
        self.week_carousel.refresh()
        if self.screen_manager.current == "week":
            self.week_screen.carousel.refresh()
        if self.screen_manager.current == "search":
            self.search_screen.refresh()
        if self.screen_manager.current == "predictions":
            self.predictions_screen.refresh()
        if self.screen_manager.current == "settings":
            self.settings_screen.refresh()

    ## UPDATE DISPLAY - METHODS ##

    def update_display(self):
        now = datetime.now()
        start, end = period_bounds(now, self.budget_settings)

        # Rebuild the week pages when a new period begins, the budget settings change, or a switch to or from All #
        # Budgets changes whether it's a week a page or the whole month (All Budgets is always the whole month) #
        if self.week_carousel.period != (start, end) or self.week_carousel.whole_period != self.week_carousel.lists_whole_period():
            self.week_carousel.show_period(start, end, now=now)
        else:
            self.week_carousel.refresh(now)

        # A week opened from History is laid out again each time it's opened, so it only needs this while it's showing #
        if self.screen_manager.current == "week":
            self.week_screen.carousel.refresh(now)

        # What's found is searched again, so an edited or deleted transaction shows as it is now #
        if self.screen_manager.current == "search":
            self.search_screen.refresh(now)
        if self.screen_manager.current == "predictions":
            self.predictions_screen.refresh(now)

        self.update_info_panel(now)
        self.update_title()

        # A different budget (or its color) can mean different colors #
        self.apply_color_scheme()

    def update_info_panel(self, now=None):
        page = self.week_carousel.current_slide
        if page is None:
            return

        # The whole month in one list shows the week taking up most of the screen, named above what it spent #
        start = page.start
        if page.whole_period:
            start = page.visible_week or self.week_carousel.current_week_start(now or datetime.now())
        week = week_summary(self.history_periods(now or datetime.now(), since=start), start)
        if week is None:
            return

        self.spent_label.text, self.left_label.text, self.trans_label.text = info_panel_text(week)
        if page.whole_period:
            self.spent_label.text = f"{week_label(week['start'])}\n{self.spent_label.text}"

        # There's no max across every budget, so instead of "No weekly max set" there's nothing in between #
        if self.showing_all:
            self.left_label.text = ""

if __name__ == "__main__":
    BudgetApp().run()