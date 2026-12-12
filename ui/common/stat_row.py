from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.metrics import dp, sp

from ui.common.layout import fill_text

## ONE LINE OF NUMBERS: WHAT IT IS ON THE LEFT, THE AMOUNT ON THE RIGHT ##
# Shared by Predicted Spending's cards and Spending History's past months section #

STAT_HEIGHT = dp(26)
LABEL_COLOR = (1, 1, 1, 0.7)

def stat_row(label, value, value_color=(1, 1, 1, 1)):
    # The label is only as wide as its words, so a long value (like the biggest category) gets the rest #
    row = BoxLayout(size_hint_y=None, height=STAT_HEIGHT, spacing=dp(10))
    row.label = Label(text=label, font_size=sp(14), color=LABEL_COLOR, size_hint_x=None)
    row.label.bind(texture_size=lambda inst, size: setattr(inst, "width", size[0]))
    row.value = fill_text(Label(text=value, font_size=sp(14), bold=True, color=value_color, halign="right",
                                valign="middle", shorten=True, shorten_from="right"))
    row.add_widget(row.label)
    row.add_widget(row.value)
    return row
