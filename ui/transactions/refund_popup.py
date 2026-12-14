from kivy.uix.label import Label
from kivy.metrics import dp

from core.budget_periods import format_money
from core.transactions import add_transaction, in_budget, refund_for
from ui.buttons.flat_button import flat_button
from ui.common.expanding_popup import ExpandingPopup, button_row, form_layout
from ui.common.layout import wrap_text
from ui.inputs.number_input import NumberInput
from ui.theme import GREEN

## THE AMOUNT TYPED IN FOR A REFUND ##

def parse_refund(text, purchase_amount):
    # The refund amount, or a ValueError with a message to show the user #
    try:
        amount = float(text)
    except ValueError:
        raise ValueError("Please enter a valid number.") from None
    if amount <= 0:
        raise ValueError("A refund has to be more than $0.")
    if amount > purchase_amount:
        raise ValueError(f"A refund can't be more than the purchase ({format_money(purchase_amount)}).")
    return amount

## REFUND POPUP (OPENED FROM A PURCHASE'S EDIT POPUP) ##

class RefundPopup(ExpandingPopup):
    def __init__(self, app, index, on_added=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.index = index
        self.on_added = on_added    # Closes the edit popup it was opened from #

        entry = self.app.saved_amounts[index]

        # Partial refunds are typed over the purchase's full amount #
        self.amount_input_box = NumberInput(
            text=f"{entry['amount']:.2f}",
            hint_text="Enter Refund Amount",
            size_hint_y=None,
            height=dp(40)
        )

        # A refund keeps the purchase's Include in budget setting #
        dated = f"The refund is dated on the day of the purchase ({entry['timestamp']:%b} {entry['timestamp'].day})"
        self.message_label = wrap_text(Label(
            text=f"{dated}, so it comes off that week's spending." if in_budget(entry) else f"{dated}. Like the purchase, it isn't in the budget.",
            halign="center",
            valign="middle"
        ))
        self.add_btn = flat_button("Add Refund", GREEN, self.add_refund)

        self.fill("Refund", form_layout(
            self.amount_input_box, self.message_label, button_row(flat_button("Cancel", None, self.dismiss), self.add_btn)
        ))

    def add_refund(self):
        entry = self.app.saved_amounts[self.index]
        try:
            amount = parse_refund(self.amount_input_box.text.strip(), entry["amount"])
        except ValueError as error:
            self.app.show_error(str(error))
            return

        self.app.save_transactions(add_transaction(self.app.saved_amounts, refund_for(entry, amount)))
        self.app.update_display()
        self.dismiss()
        if self.on_added is not None:
            self.on_added()
