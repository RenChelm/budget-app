from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.metrics import dp

from datetime import datetime

from transactions import add_transaction
from ui.transactions.advanced_section import AdvancedSection
from ui.budget.budget_list_popup import BudgetChoiceButton
from ui.identifiers.category_select_popup import CategorySelectPopup
from ui.inputs.check_row import CheckRow
from ui.inputs.date_input import DateInput
from ui.inputs.time_input import TimeInput
from ui.common.expanding_popup import ExpandingPopup
from ui.inputs.number_input import NumberInput
from ui.inputs.text_box import TextBox

class AddTransactionPopup(ExpandingPopup):
    def __init__(self, app, day=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.app.selected_category = None

        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))

        self.amount_input_box = NumberInput(
            hint_text="Enter Amount",
            size_hint_y=None,
            height=dp(40)
        )

        # Blank means today and now; `day` pre-fills the date when adding to a past week #
        self.date_input_box = DateInput(day=day, hint_text="Date (today)")
        self.time_input_box = TimeInput(hint_text="Time (now)")
        when_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        when_row.add_widget(self.date_input_box)
        when_row.add_widget(self.time_input_box)

        self.category_btn = Button(text="Select Category", size_hint=(1, None), height=dp(44), color=(1, 1, 1, 1))

        self.note_input_box = TextBox(
            hint_text="Enter Note (Optional)",
            multiline=False,
            size_hint_y=None,
            height=dp(40)
        )

        # Unticked, the transaction counts toward nothing (spent, left, graphs or counts) #
        self.in_budget_row = CheckRow("Include in budget")

        # Goes in the budget being shown; with more than one budget, a button can put it in another #
        self.budget_btn = BudgetChoiceButton(app, app.current_budget) if len(app.budgets) > 1 else None

        self.category_btn.bind(on_release=lambda x: self.open_category_window())

        # Optional retailer, brand and payment method, hidden until Advanced is tapped #
        self.advanced = AdvancedSection(app)

        save_btn = Button(text="Save", size_hint=(1, None), height=dp(44), color=(1, 1, 1, 1))
        save_btn.bind(on_release=lambda x: self.save_text())

        layout.add_widget(self.amount_input_box)
        layout.add_widget(when_row)
        layout.add_widget(self.category_btn)
        layout.add_widget(self.note_input_box)
        if self.budget_btn is not None:
            layout.add_widget(self.budget_btn)
        layout.add_widget(self.in_budget_row)
        layout.add_widget(self.advanced)
        layout.add_widget(save_btn)

        self.title = "Add Transaction"
        self.title_color = (1, 1, 1, 1)
        self.content = layout
        self.size_hint_x = 0.8
        self.fit_to(layout, growing=self.advanced.reveal)

    def open_category_window(self):
        CategorySelectPopup(self.app, self.category_btn).open()

    def save_text(self):
        value_amount = self.amount_input_box.text.strip()

        try:
            amount = float(value_amount)
        except ValueError:
            self.app.show_error("Please enter a valid number.")
            return

        try:
            day = self.date_input_box.parse_day()
            time_of_day = self.time_input_box.parse_time()
        except ValueError as error:
            self.app.show_error(str(error))
            return

        # A blank date is today and a blank time is now, so a picked day alone keeps the current time of day #
        now = datetime.now()
        timestamp = datetime.combine(day or now.date(), time_of_day or now.time())
        if timestamp > now:
            self.app.show_error("Time can't be in the future.")
            return

        value_note = self.note_input_box.text.strip()

        entry = {
            "amount": amount,
            "timestamp": timestamp,
            "category": getattr(self.app, "selected_category", None),
            "note": value_note if value_note else None,
            **self.advanced.choices,       # Retailer, brand and payment method #
            "in_budget": self.in_budget_row.active,
            "budget": self.budget_btn.budget if self.budget_btn is not None else self.app.current_budget
        }

        self.app.save_transactions(add_transaction(self.app.saved_amounts, entry))
        self.app.update_display()
        self.app.show_week_of(timestamp)
        self.dismiss()
