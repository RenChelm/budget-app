from kivy.uix.label import Label
from kivy.metrics import dp

from ui.buttons.flat_button import wide_button
from ui.common.expanding_popup import ExpandingPopup, form_layout
from ui.common.layout import wrap_text
from ui.inputs.text_box import TextBox

## NAME FOR THE BUDGET SAVED BEFORE THERE COULD BE MORE THAN ONE (ASKED WHEN THE APP OPENS) ##
# `on_save(name)` returns why the name can't be used (shown as an error, popup stays open), or None once it's saved #

class BudgetNamePopup(ExpandingPopup):
    def __init__(self, app, on_save, title, name="", message=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.on_save = on_save

        self.message_label = wrap_text(Label(text=message, halign="center", valign="middle")) if message else None
        self.name_input = TextBox(text=name, hint_text="Budget name", multiline=False, size_hint_y=None, height=dp(40))
        self.name_input.bind(on_text_validate=lambda inst: self.save())

        self.fill(title, form_layout(self.message_label, self.name_input, wide_button("Save", self.save)))

    def save(self):
        problem = self.on_save(self.name_input.text.strip())
        if problem:
            self.app.show_error(problem)
            return
        self.dismiss()
