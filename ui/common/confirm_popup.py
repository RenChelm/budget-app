from kivy.uix.label import Label
from kivy.metrics import dp

from ui.buttons.flat_button import flat_button
from ui.common.expanding_popup import ExpandingPopup, button_row, form_layout
from ui.common.layout import wrap_text
from ui.theme import RED

## ASKS BEFORE SOMETHING THAT'S HARD TO UNDO (CANCEL ON THE LEFT, THE RED CONFIRM ON THE RIGHT) ##

class ConfirmPopup(ExpandingPopup):
    def __init__(self, title, message, confirm_text, on_confirm, **kwargs):
        super().__init__(**kwargs)
        self.on_confirm = on_confirm

        self.message_label = wrap_text(Label(text=message, halign="center", valign="middle"))
        self.cancel_btn = flat_button("Cancel", None, self.dismiss)
        self.confirm_btn = flat_button(confirm_text, RED, self.confirm)

        self.fill(title, form_layout(self.message_label, button_row(self.cancel_btn, self.confirm_btn), spacing=dp(14)))

    def confirm(self):
        self.dismiss()
        self.on_confirm()
