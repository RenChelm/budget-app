from datetime import datetime

from core.transactions import add_transaction
from ui.buttons.flat_button import wide_button
from ui.transactions.transaction_form import TransactionForm

class AddTransactionPopup(TransactionForm):
    def __init__(self, app, day=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.app.selected_category = None

        # Blank means today and now; `day` pre-fills the date when adding to a past week #
        # Goes in the budget being shown, unless another is picked #
        self.fill_form(
            "Add Transaction", wide_button("Save", self.save, color=None), app.current_budget,
            day=day, date_hint="Date (today)", time_hint="Time (now)"
        )

    def save(self):
        # A picked day alone keeps the current time of day #
        now = datetime.now()
        entry = self.read_form(default_day=now.date(), default_time=now.time())
        if entry is None:
            return
        entry["budget"] = self.budget_btn.budget if self.budget_btn is not None else self.app.current_budget

        self.app.save_transactions(add_transaction(self.app.saved_amounts, entry))
        self.app.update_display()
        self.app.show_week_of(entry["timestamp"])
        self.dismiss()
