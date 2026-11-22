from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.metrics import dp

from budget_periods import format_money
from transactions import add_transaction, in_budget, refund_for
from ui.common.color_utils import CONFIRM_COLOR
from ui.common.expanding_popup import ExpandingPopup
from ui.inputs.number_input import NumberInput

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
        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10))

        # Partial refunds are typed over the purchase's full amount #
        self.amount_input_box = NumberInput(
            text=f"{entry['amount']:.2f}",
            hint_text="Enter Refund Amount",
            size_hint_y=None,
            height=dp(40)
        )

        # A refund keeps the purchase's Include in budget setting #
        dated = f"The refund is dated on the day of the purchase ({entry['timestamp']:%b} {entry['timestamp'].day})"
        self.message_label = Label(
            text=f"{dated}, so it comes off that week's spending." if in_budget(entry) else f"{dated}. Like the purchase, it isn't in the budget.",
            size_hint_y=None,
            halign="center",
            valign="middle",
            color=(1, 1, 1, 1)
        )
        self.message_label.bind(
            width=lambda inst, val: setattr(inst, "text_size", (val, None)),
            texture_size=lambda inst, val: setattr(inst, "height", val[1])
        )

        cancel_btn = Button(text="Cancel", color=(1, 1, 1, 1))
        cancel_btn.bind(on_release=lambda inst: self.dismiss())

        self.add_btn = Button(
            text="Add Refund",
            background_normal="",
            background_color=CONFIRM_COLOR,
            color=(1, 1, 1, 1)
        )
        self.add_btn.bind(on_release=lambda inst: self.add_refund())

        btn_row = BoxLayout(size_hint=(1, None), height=dp(44), spacing=dp(10))
        btn_row.add_widget(cancel_btn)
        btn_row.add_widget(self.add_btn)

        layout.add_widget(self.amount_input_box)
        layout.add_widget(self.message_label)
        layout.add_widget(btn_row)

        self.title = "Refund"
        self.title_color = (1, 1, 1, 1)
        self.content = layout
        self.size_hint_x = 0.8
        self.fit_to(layout)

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
