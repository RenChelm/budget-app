from kivy.uix.button import Button
from kivy.metrics import dp

from budgets import as_entries, find_budget
from ui.common.confirm_popup import ConfirmPopup
from ui.identifiers.name_select_popup import NameSelectPopup, fit_text, name_color, show_color

## PICK, ADD, RENAME OR REMOVE A BUDGET ##
# The same list as retailers, brands and payment methods: a search bar at the top, New Budget at the bottom #
# (starting with whatever was searched), names kept A-Z with an optional color, Edit to rename or recolor #
# (renaming onto another budget's name merges the two) and X to remove one (its transactions keep its name and #
# still show in All Budgets); unlike the other lists, removing a budget asks first #
# A budget's name, color, period and maxes are all in one popup (BudgetPopup), opened by New Budget, by Edit, and, #
# when the list is opened from the Budget button, by tapping a budget. Opened from a transaction's Budget button #
# the list picks one instead, and a transaction always has a budget, so there's no "No Budget" #

class BudgetListPopup(NameSelectPopup):
    def __init__(self, app, on_select=None, on_rename=None, **kwargs):
        super().__init__(
            app, "budget", on_select=on_select, on_rename=on_rename,
            label="Budget", plural="Budgets", allow_none=False, **kwargs
        )

    @property
    def names(self):
        return as_entries(self.app.budgets)

    def _tap_name(self, name):
        if self.picking:
            self._select(name)
        else:
            self._open_edit_popup(name)

    def _open_add_popup(self):
        # Starts with whatever was searched for, so a search that found nothing is one tap from being added #
        from ui.budget.budget_popup import BudgetPopup
        popup = BudgetPopup(self.app, new=True, initial_name=self.search_input.text.strip(), on_saved=self._added)
        popup.open()
        return popup

    def _open_edit_popup(self, name):
        # Everything about it in one place; the budget being shown stays as it is #
        from ui.budget.budget_popup import BudgetPopup
        popup = BudgetPopup(self.app, budget=name, on_saved=lambda new_name: self._edited(name, new_name))
        popup.open()
        return popup

    def _added(self, name):
        if self.picking:
            self._select(name)
        else:
            self.search_input.text = ""
            self._populate_list()

    def _edited(self, old_name, new_name):
        if self.on_rename is not None and new_name != old_name:
            self.on_rename(old_name, new_name)
        self._populate_list()

    def _delete(self, name):
        # The last budget can't be removed, so that's said straight away instead of asking first #
        if len(self.app.budgets) <= 1:
            self.app.show_error("You need at least one budget.")
            return
        popup = ConfirmPopup(
            title="Delete Budget",
            message=f"Delete the {name} budget?\n\nIts transactions will still show in All Budgets.",
            confirm_text="Delete",
            on_confirm=lambda: self._remove(name)
        )
        popup.open()
        return popup

    def _remove(self, name):
        problem = self.app.remove_budget(name)
        if problem:
            self.app.show_error(problem)
        self._populate_list()

## "BUDGET: ..." BUTTON IN THE ADD AND EDIT TRANSACTION POPUPS (TAP TO PUT THE TRANSACTION IN ANOTHER BUDGET) ##

class BudgetChoiceButton(Button):
    def __init__(self, app, budget, **kwargs):
        super().__init__(size_hint=(1, None), height=dp(44), color=(1, 1, 1, 1), **kwargs)
        fit_text(self)
        self.app = app
        self.set_budget(budget)
        self.bind(on_release=lambda inst: self.open_picker())

    def open_picker(self):
        picker = BudgetListPopup(self.app, on_select=self.set_budget, on_rename=self._on_rename)
        picker.bind(on_dismiss=lambda inst: self._after_picker())
        picker.open()
        return picker

    def _on_rename(self, old, new):
        # Renaming (or merging) the picked budget keeps it picked under its new name #
        if self.budget == old:
            self.set_budget(new)

    def _after_picker(self):
        # A transaction can't be saved to a budget that was just removed, so it goes back to the one being shown #
        if find_budget(self.app.budgets, self.budget) is None:
            self.budget = self.app.current_budget
        self.set_budget(self.budget)

    def set_budget(self, name):
        self.budget = name
        self.text = f"Budget: {name}"
        # Takes the budget's color like the retailer, brand and payment method buttons do #
        show_color(self, name_color(as_entries(self.app.budgets), name))
