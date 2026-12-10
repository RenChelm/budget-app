from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.metrics import dp

from ui.common.expanding_popup import ExpandingPopup
from ui.inputs.text_box import TextBox

## NAME FOR THE BUDGET SAVED BEFORE THERE COULD BE MORE THAN ONE (ASKED WHEN THE APP OPENS) ##
# `on_save(name)` returns why the name can't be used (shown as an error, popup stays open), or None once it's saved #

class BudgetNamePopup(ExpandingPopup):
    def __init__(self, app, on_save, title, name="", message=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.on_save = on_save

        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(10), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))

        if message:
            self.message_label = Label(text=message, color=(1, 1, 1, 1), halign="center", valign="middle", size_hint_y=None)
            self.message_label.bind(
                width=lambda inst, val: setattr(inst, "text_size", (inst.width, None)),
                texture_size=lambda inst, val: setattr(inst, "height", val[1])
            )
            layout.add_widget(self.message_label)

        self.name_input = TextBox(text=name, hint_text="Budget name", multiline=False, size_hint_y=None, height=dp(40))
        self.name_input.bind(on_text_validate=lambda inst: self.save())

        save_btn = Button(
            text="Save",
            size_hint_y=None,
            height=dp(44),
            background_normal="",
            background_color=(0.51765, 0.878, 0.737, 1),
            color=(0, 0, 0, 1)
        )
        save_btn.bind(on_release=lambda inst: self.save())

        layout.add_widget(self.name_input)
        layout.add_widget(save_btn)

        self.title = title
        self.title_color = (1, 1, 1, 1)
        self.content = layout
        self.size_hint_x = 0.8
        self.fit_to(layout)

    def save(self):
        problem = self.on_save(self.name_input.text.strip())
        if problem:
            self.app.show_error(problem)
            return
        self.dismiss()
