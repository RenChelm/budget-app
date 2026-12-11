from kivy.uix.boxlayout import BoxLayout
from kivy.properties import ObjectProperty
from kivy.metrics import dp, sp

from ui import theme
from ui.buttons.rounded_button import RoundedButton

# The color scheme's accent (like the main buttons) for the one picked, and its bar color for the rest #

## ROW OF BUTTONS WHERE EXACTLY ONE IS SELECTED ##

class ChoiceRow(BoxLayout):
    value = ObjectProperty(None)

    def __init__(self, options, font_size=sp(15), **kwargs):
        super().__init__(orientation="horizontal", spacing=dp(4), **kwargs)

        # `options` maps each value to its button text #
        self.buttons = {}
        for option, text in options.items():
            btn = RoundedButton(text=text, font_size=font_size)
            btn.bind(on_release=lambda inst, o=option: setattr(self, "value", o))
            self.buttons[option] = btn
            self.add_widget(btn)

        self.bind(value=lambda inst, val: self.update_buttons())
        self.update_buttons()

    def update_buttons(self):
        for option, btn in self.buttons.items():
            selected = option == self.value
            btn.fill_color = theme.color("accent" if selected else "bar")
            btn.color = (0, 0, 0, 1) if selected else (1, 1, 1, 1)
