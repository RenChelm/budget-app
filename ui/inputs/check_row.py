from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.properties import BooleanProperty
from kivy.metrics import dp

from ui.common.layout import fill_text
from ui.inputs.check_box import ThemedCheckBox

## CHECKBOX WITH ITS LABEL (TAPPING THE LABEL TICKS IT TOO) ##

class CheckRow(ButtonBehavior, BoxLayout):
    active = BooleanProperty(True)

    def __init__(self, text, active=True, **kwargs):
        super().__init__(size_hint_y=None, height=dp(40), spacing=dp(4), **kwargs)

        self.checkbox = ThemedCheckBox(active=active, size_hint_x=None, width=dp(36))
        self.label = Label(text=text, halign="left", valign="middle")
        fill_text(self.label)

        self.add_widget(self.checkbox)
        self.add_widget(self.label)

        self.active = active
        self.checkbox.bind(active=self.setter("active"))
        self.bind(active=self.checkbox.setter("active"))

    def on_release(self):
        # A tap on the box itself is the checkbox's own; this is a tap anywhere else on the row #
        self.active = not self.active
