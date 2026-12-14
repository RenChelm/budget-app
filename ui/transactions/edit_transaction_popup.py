from core.budgets import budget_of
from core.named_lists import NAME_KINDS
from core.transactions import in_budget, update_transaction
from ui.buttons.flat_button import flat_button, show_color
from ui.common.expanding_popup import button_row
from ui.theme import GREEN, RED, WHITE
from ui.transactions.refund_popup import RefundPopup
from ui.transactions.transaction_form import TransactionForm

UNCATEGORIZED_BUTTON_COLOR = (0.6, 0.6, 0.6, 1)

class EditTransactionPopup(TransactionForm):
    def __init__(self, app, index, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.index = index

        entry = self.app.saved_amounts[index]
        category = self.app.selected_category = entry.get("category")

        # Only purchases can be refunded, not refunds or other money coming in (negative amounts) #
        # It shares the row with Delete and Save so this popup stays the same size as the add popup #
        self.refund_btn = flat_button("Refund", None, self.open_refund) if entry["amount"] > 0 else None
        buttons = button_row(flat_button("Delete", RED, self.delete), self.refund_btn, flat_button("Save", GREEN, self.save))

        self.fill_form(
            "Edit Transaction", buttons, budget_of(entry, app.default_budget),
            amount=str(entry["amount"]),
            day=entry["timestamp"].date(),
            moment=entry["timestamp"].time(),
            note=entry.get("note") or "",
            in_budget=in_budget(entry),
            details={kind: entry.get(kind) for kind in NAME_KINDS}
        )

        self.category_btn.text = category["name"] if category else "Uncategorized"
        show_color(self.category_btn, category["color"] if category else UNCATEGORIZED_BUTTON_COLOR)
        if not category:
            self.category_btn.color = WHITE

    def save(self):
        # A blank date or time leaves that part of the timestamp as it was #
        before = self.app.saved_amounts[self.index]["timestamp"]
        changes = self.read_form(default_day=before.date(), default_time=before.time(), unchanged=before)
        if changes is None:
            return
        # Only written when it can be changed, so older transactions without one aren't touched otherwise #
        if self.budget_btn is not None:
            changes["budget"] = self.budget_btn.budget

        self.app.save_transactions(update_transaction(self.app.saved_amounts, self.index, changes))
        self.app.update_display()
        self.dismiss()

    def delete(self):
        self.app.delete_entry(self.index)
        self.dismiss()

    def open_refund(self):
        # Refunds the purchase as it was saved; once the refund is added, this popup closes too #
        RefundPopup(self.app, self.index, on_added=self.dismiss).open()
