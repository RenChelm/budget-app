from datetime import datetime

from kivy.uix.boxlayout import BoxLayout
from kivy.metrics import dp

from ui.buttons.flat_button import show_color
from ui.buttons.rounded_button import RoundedButton
from ui.budget.budget_list_popup import BudgetChoiceButton
from ui.common.expanding_popup import ExpandingPopup, form_layout
from ui.identifiers.category_select_popup import CategorySelectPopup
from ui.inputs.check_row import CheckRow
from ui.inputs.date_input import DateInput
from ui.inputs.number_input import NumberInput
from ui.inputs.text_box import TextBox
from ui.inputs.time_input import TimeInput
from ui.transactions.advanced_section import AdvancedSection

## THE FIELDS OF A TRANSACTION, SHARED BY THE ADD AND EDIT POPUPS ##

class TransactionForm(ExpandingPopup):
    # `buttons` is the row (or button) at the bottom; `budget` is the one the transaction starts in #
    def fill_form(self, title, buttons, budget, amount="", day=None, moment=None, note="", in_budget=True, details=None,
                  date_hint="Enter Date", time_hint="Enter Time"):
        self.amount_input_box = NumberInput(text=amount, hint_text="Enter Amount", size_hint_y=None, height=dp(40))

        self.date_input_box = DateInput(day=day, hint_text=date_hint)
        self.time_input_box = TimeInput(moment=moment, hint_text=time_hint)
        when_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        when_row.add_widget(self.date_input_box)
        when_row.add_widget(self.time_input_box)

        self.category_btn = show_color(RoundedButton(text="Select Category", size_hint_y=None, height=dp(44)), None)
        self.category_btn.bind(on_release=lambda inst: CategorySelectPopup(self.app, self.category_btn).open())

        self.note_input_box = TextBox(
            text=note, hint_text="Enter Note (Optional)", multiline=False, size_hint_y=None, height=dp(40)
        )

        # With more than one budget, a button can put it in another one #
        self.budget_btn = BudgetChoiceButton(self.app, budget) if len(self.app.budgets) > 1 else None

        # Unticked, the transaction counts toward nothing (spent, left, graphs or counts) #
        self.in_budget_row = CheckRow("Include in budget", active=in_budget)

        # Optional retailer, brand and payment method, hidden until Advanced is tapped unless it already has one #
        self.advanced = AdvancedSection(self.app, **(details or {}))

        self.fill(title, form_layout(
            self.amount_input_box, when_row, self.category_btn, self.note_input_box, self.budget_btn, self.in_budget_row,
            self.advanced, buttons
        ))

    def read_form(self, default_day, default_time, unchanged=None):
        # The transaction as filled in (but its budget), or None after showing what's wrong #
        # A blank date or time is `default_day` or `default_time`; only `unchanged` (a moment) may be in the future #
        try:
            amount = float(self.amount_input_box.text.strip())
        except ValueError:
            self.app.show_error("Please enter a valid number.")
            return None

        try:
            day = self.date_input_box.parse_day()
            time_of_day = self.time_input_box.parse_time()
        except ValueError as error:
            self.app.show_error(str(error))
            return None

        timestamp = datetime.combine(day or default_day, time_of_day or default_time)
        if timestamp != unchanged and timestamp > datetime.now():
            self.app.show_error("Time can't be in the future.")
            return None

        return {
            "amount": amount,
            "timestamp": timestamp,
            "category": self.app.selected_category,
            "note": self.note_input_box.text.strip() or None,
            **self.advanced.choices,       # Retailer, brand and payment method #
            "in_budget": self.in_budget_row.active
        }
