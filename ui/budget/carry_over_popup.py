from kivy.uix.label import Label
from kivy.metrics import dp

from core.budget_periods import format_money
from ui.buttons.flat_button import flat_button
from ui.common.card_popup import CardPopup
from ui.common.expanding_popup import button_row, form_layout
from ui.common.layout import fill_text
from ui.theme import GREEN

## ASKS WHETHER TO MOVE WHAT WAS LEFT (OR OVERSPENT) IN THE LAST WEEK/MONTH ONTO THE CURRENT ONE ##

class CarryOverPopup(CardPopup):
    def __init__(self, app, span, current, mode, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.span = span

        over = span["carry_over"]["over"]
        amount = abs(span["carry_over"]["amount"])
        unit = "week" if mode == "weekly" else "month"

        if over:
            question = f"Subtract the ${amount:.2f} you went over from this {unit}?"
        else:
            question = f"Add the ${amount:.2f} you didn't spend to this {unit}?"
        message = f"You spent {format_money(span['spent'])} of {format_money(span['budget'])} last {unit}.\n\n{question}"

        # Monthly mode splits it evenly over the month's weeks #
        # (A monthly max isn't split, the whole month gets it) #
        if mode == "monthly" and current.get("monthly_max") is None:
            weeks = len(current["weeks"])
            message += f" Each of its {weeks} weeks gets ${amount / weeks:.2f} {'less' if over else 'more'}."

        self.message_label = fill_text(Label(text=message, halign="center", valign="middle"))
        self.no_btn = flat_button("No Thanks", None, lambda: self.answer(False))
        self.add_btn = flat_button(f"{'Subtract' if over else 'Add'} ${amount:.2f}", GREEN, lambda: self.answer(True))

        self.title = "Over Budget" if over else "Under Budget"
        self.content = form_layout(self.message_label, button_row(self.no_btn, self.add_btn))
        self.size_hint = (0.8, None)
        self.height = dp(280)

        # Only closes through a button so it's asked once; History can change the answer later #
        self.auto_dismiss = False

    def answer(self, carried):
        self.app.set_carry_over(self.span, carried)
        self.dismiss()
