from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.metrics import dp

from ui.common.expanding_popup import ExpandingPopup

DANGER_COLOR = (0.8, 0.3, 0.3, 1)       # Red, like the Delete and X buttons #

## ASKS BEFORE SOMETHING THAT'S HARD TO UNDO (CANCEL ON THE LEFT, THE RED CONFIRM ON THE RIGHT) ##

class ConfirmPopup(ExpandingPopup):
    def __init__(self, title, message, confirm_text, on_confirm, **kwargs):
        super().__init__(**kwargs)
        self.on_confirm = on_confirm

        layout = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(14), size_hint_y=None)
        layout.bind(minimum_height=layout.setter("height"))

        self.message_label = Label(text=message, color=(1, 1, 1, 1), halign="center", valign="middle", size_hint_y=None)
        self.message_label.bind(
            width=lambda inst, val: setattr(inst, "text_size", (inst.width, None)),
            texture_size=lambda inst, val: setattr(inst, "height", val[1])
        )

        self.cancel_btn = Button(text="Cancel", color=(1, 1, 1, 1))
        self.cancel_btn.bind(on_release=lambda inst: self.dismiss())
        self.confirm_btn = Button(text=confirm_text, background_normal="", background_color=DANGER_COLOR, color=(1, 1, 1, 1))
        self.confirm_btn.bind(on_release=lambda inst: self.confirm())

        btn_row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        btn_row.add_widget(self.cancel_btn)
        btn_row.add_widget(self.confirm_btn)

        layout.add_widget(self.message_label)
        layout.add_widget(btn_row)

        self.title = title
        self.title_color = (1, 1, 1, 1)
        self.content = layout
        self.size_hint_x = 0.8
        self.fit_to(layout)

    def confirm(self):
        self.dismiss()
        self.on_confirm()
