from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.metrics import dp

from datetime import datetime

from transactions import in_budget, update_transaction
from ui.transactions.advanced_section import AdvancedSection
from ui.budget.budget_list_popup import BudgetChoiceButton
from budgets import budget_of
from ui.inputs.check_row import CheckRow
from ui.identifiers.category_select_popup import CategorySelectPopup
from ui.inputs.date_input import DateInput
from ui.inputs.time_input import TimeInput
from ui.common.expanding_popup import ExpandingPopup
from ui.inputs.number_input import NumberInput
from ui.inputs.text_box import TextBox
from ui.transactions.refund_popup import RefundPopup
from ui.common.color_utils import CONFIRM_COLOR, contrast_color

class EditTransactionPopup(ExpandingPopup):
    def __init__(self, app, index, **kwargs):
        super().__init__(**kwargs)
        self.app = app

        entry = self.app.saved_amounts[index]
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))

        self.app.selected_category = entry.get("category")

        self.amount_input_box = amount_input_box = NumberInput(
            text=str(entry["amount"]),
            hint_text="Enter Amount",
            size_hint_y=None,
            height=dp(40)
        )

        self.date_input_box = DateInput(day=entry["timestamp"].date(), hint_text="Enter Date")
        self.time_input_box = TimeInput(moment=entry["timestamp"].time(), hint_text="Enter Time")
        when_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(10))
        when_row.add_widget(self.date_input_box)
        when_row.add_widget(self.time_input_box)

        existing_cat = entry.get("category")

        note_input_box = TextBox(
            hint_text="Enter Note (Optional)",
            multiline=False,
            size_hint_y=None,
            height=dp(40)
        )
        note_input_box.text = entry.get("note") or ""

        # Unticked, the transaction counts toward nothing (spent, left, graphs or counts) #
        self.in_budget_row = CheckRow("Include in budget", active=in_budget(entry))

        # With more than one budget, a button can move it to another one #
        self.budget_btn = None
        if len(app.budgets) > 1:
            self.budget_btn = BudgetChoiceButton(app, budget_of(entry, app.default_budget))

        category_btn = Button(
            text=existing_cat["name"] if isinstance(existing_cat, dict) else "Uncategorized",
            background_normal="",
            background_color=existing_cat["color"] if isinstance(existing_cat, dict) else (0.6, 0.6, 0.6, 1),
            color=contrast_color(existing_cat["color"]) if isinstance(existing_cat, dict) else (1, 1, 1, 1),
            size_hint=(1, None),
            height=dp(44)
        )

        category_btn.bind(on_release=lambda inst: self.open_category_window_for_edit(index, category_btn))

        # Opens already showing if the transaction has a retailer, brand or payment method #
        self.advanced = AdvancedSection(
            app, retailer=entry.get("retailer"), brand=entry.get("brand"), payment_method=entry.get("payment_method")
        )

        save_btn = Button(
            text="Save",
            background_normal="",
            background_color=CONFIRM_COLOR,
            color=(1, 1, 1, 1)
        )
        save_btn.bind(
            on_release=lambda inst: self.save_edit(index, amount_input_box.text, note_input_box.text)
        )

        delete_btn = Button(
            text="Delete",
            background_normal="",
            background_color=(0.8, 0.3, 0.3, 1),
            color=(1, 1, 1, 1)
        )
        delete_btn.bind(on_release=lambda inst: self.delete(index))

        # Only purchases can be refunded, not refunds or other money coming in (negative amounts) #
        # It shares the row with Delete and Save so this popup stays the same size as the add popup #
        self.refund_btn = None
        if entry["amount"] > 0:
            self.refund_btn = Button(text="Refund", color=(1, 1, 1, 1))
            self.refund_btn.bind(on_release=lambda inst: self.open_refund(index))

        btn_row = BoxLayout(size_hint=(1, None), height=dp(44), spacing=dp(10))
        btn_row.add_widget(delete_btn)
        if self.refund_btn is not None:
            btn_row.add_widget(self.refund_btn)
        btn_row.add_widget(save_btn)

        layout.add_widget(amount_input_box)
        layout.add_widget(when_row)
        layout.add_widget(category_btn)
        layout.add_widget(note_input_box)
        if self.budget_btn is not None:
            layout.add_widget(self.budget_btn)
        layout.add_widget(self.in_budget_row)
        layout.add_widget(self.advanced)
        layout.add_widget(btn_row)

        self.title = "Edit Transaction"
        self.title_color = (1, 1, 1, 1)
        self.content = layout
        self.size_hint_x = 0.8
        self.fit_to(layout, growing=self.advanced.reveal)

    def save_edit(self, index, new_amount, new_note):
        try:
            new_amount = float(new_amount)
        except ValueError:
            return

        try:
            new_day = self.date_input_box.parse_day()
            new_time = self.time_input_box.parse_time()
        except ValueError as error:
            self.app.show_error(str(error))
            return

        new_note = new_note.strip()
        entry = self.app.saved_amounts[index]

        # A blank date or time leaves that part of the timestamp as it was #
        timestamp = datetime.combine(new_day or entry["timestamp"].date(), new_time or entry["timestamp"].time())
        if timestamp != entry["timestamp"] and timestamp > datetime.now():
            self.app.show_error("Time can't be in the future.")
            return

        changes = {
            "amount": new_amount,
            "category": getattr(self.app, "selected_category", entry["category"]),
            "note": new_note if new_note else None,
            **self.advanced.choices,       # Retailer, brand and payment method #
            "in_budget": self.in_budget_row.active,
            "timestamp": timestamp
        }
        # Only written when it can be changed, so older transactions without one aren't touched otherwise #
        if self.budget_btn is not None:
            changes["budget"] = self.budget_btn.budget

        self.app.save_transactions(update_transaction(self.app.saved_amounts, index, changes))
        self.app.update_display()
        self.dismiss()  

    def delete(self, index):
        self.app.delete_entry(index)
        self.dismiss()

    def open_refund(self, index):
        # Refunds the purchase as it was saved; once the refund is added, this popup closes too #
        RefundPopup(self.app, index, on_added=self.dismiss).open()

    def open_category_window_for_edit(self, index, category_btn):
        CategorySelectPopup(self.app, category_btn).open()