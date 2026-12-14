from datetime import datetime

from kivy.effects.scroll import ScrollEffect
from kivy.graphics import Color, Ellipse, Line, RoundedRectangle
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.metrics import dp, sp

from core.budget_periods import format_money, format_range
from core.predictions import based_on_text, predict_budgets
from ui import theme
from ui.common.back_screen import BackScreen
from ui.common.card_look import CARD_BORDER_ALPHA
from ui.common.layout import fill_text, wrap_text
from ui.common.stat_row import stat_row
from ui.theme import RED, faded, follow_instruction

SIDE_PADDING = dp(12)
CARD_PADDING = dp(12)
CARD_RADIUS = dp(14)
HINT_COLOR = (1, 1, 1, 0.55)
DOT_SIZE = dp(12)

class ColorDot(Widget):
    def __init__(self, color, **kwargs):
        super().__init__(size_hint=(None, None), size=(DOT_SIZE, DOT_SIZE), **kwargs)
        with self.canvas:
            Color(*color)
            self.dot = Ellipse()
        self.bind(pos=self._draw, size=self._draw)

    def _draw(self, *args):
        self.dot.pos, self.dot.size = self.pos, self.size

## ONE BUDGET'S PREDICTIONS, ON A ROUNDED CARD LIKE THE MAIN PAGE'S STATS ##
# Only predictions and what they're worked from (spent so far and the max); how past months went (their average, #
# trend and biggest category) is on Spending History #

def stat_lines(prediction):
    # (label, value, color) for each line, top to bottom #
    lines = [
        ("Spent so far", f"{format_money(prediction['spent'])} · {prediction['days_left']} "
                         f"day{'' if prediction['days_left'] == 1 else 's'} left", None),
        ("Predicted this month", format_money(prediction["projected"]), None),
    ]
    left = prediction["projected_left"]
    if left is not None:
        lines.append(("Max", format_money(prediction["budget"]), None))
        if left < 0:
            lines.append(("Predicted over by", format_money(-left), RED))
        else:
            lines.append(("Predicted left", format_money(left), theme.color("accent")))
    if prediction["next_month"] is not None:
        lines.append(("Predicted next month", format_money(prediction["next_month"]), None))
    return lines

class PredictionCard(BoxLayout):
    def __init__(self, budget, prediction, **kwargs):
        super().__init__(orientation="vertical", size_hint_y=None, padding=CARD_PADDING, spacing=dp(2), **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.budget = budget
        self.prediction = prediction

        with self.canvas.before:
            fill = Color()
            self.fill = RoundedRectangle(radius=[CARD_RADIUS])
            outline = Color()
            self.outline = Line(width=dp(1))
        follow_instruction(self, fill, "card")
        follow_instruction(self, outline, "accent", alpha=CARD_BORDER_ALPHA)
        self.bind(pos=self._draw, size=self._draw)

        ## BUDGET NAME (WITH A DOT OF ITS COLOR) AND THE MONTH ##

        header = BoxLayout(size_hint_y=None, height=dp(28), spacing=dp(8))
        dot_box = BoxLayout(orientation="vertical", size_hint_x=None, width=DOT_SIZE)
        dot_box.add_widget(Widget())
        dot_box.add_widget(ColorDot(budget.get("color") or theme.color("accent")))
        dot_box.add_widget(Widget())
        header.add_widget(dot_box)
        self.name_label = fill_text(Label(text=budget["name"], font_size=sp(17), bold=True, halign="left",
                                          valign="middle", shorten=True, shorten_from="right"))
        header.add_widget(self.name_label)
        self.month_label = fill_text(Label(text=format_range(prediction["start"], prediction["end"]), font_size=sp(13),
                                           color=HINT_COLOR, halign="right", valign="middle", size_hint_x=0.5))
        header.add_widget(self.month_label)
        self.add_widget(header)

        ## THE PREDICTIONS (OR WHY THERE AREN'T ANY) ##

        self.rows = []
        if not prediction["has_data"]:
            self.hint_label = wrap_text(Label(text="No spending yet to predict from.", font_size=sp(13),
                                              color=HINT_COLOR, halign="left"), gap=dp(4))
            self.add_widget(self.hint_label)
            return

        for label, value, color in stat_lines(prediction):
            row = stat_row(label, value, color or (1, 1, 1, 1))
            self.rows.append(row)
            self.add_widget(row)
        self.hint_label = wrap_text(Label(text=based_on_text(prediction["based_on"]), font_size=sp(12),
                                          color=HINT_COLOR, halign="left"), gap=dp(4))
        self.add_widget(self.hint_label)

    def _draw(self, *args):
        self.fill.pos, self.fill.size = self.pos, self.size
        self.outline.rounded_rectangle = (self.x, self.y, self.width, self.height, CARD_RADIUS)

## PREDICTED SPENDING SCREEN (FROM THE STATISTICS BUTTON'S POPUP) ##
# A card for every budget, A-Z, worked out again each time it's opened (see predictions.py) #

class PredictionsScreen(BackScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, title="Predicted Spending", **kwargs)
        self.cards = []

        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                                 padding=[SIDE_PADDING, dp(12), SIDE_PADDING, dp(30)])
        self.content.bind(minimum_height=self.content.setter("height"))

        # Stops at its ends instead of bouncing past them, like Settings #
        self.scroll = ScrollView(do_scroll_x=False, effect_cls=ScrollEffect, bar_width=dp(3))
        self.scroll.add_widget(self.content)
        self.layout.add_widget(self.scroll)

    def refresh(self, now=None):
        now = now or datetime.now()
        app = self.app
        self.content.clear_widgets()
        self.cards = [
            PredictionCard(budget, prediction)
            for budget, prediction in predict_budgets(app.budgets, app.saved_amounts, app.default_budget, now)
        ]
        for card in self.cards:
            self.content.add_widget(card)
        self.scroll.bar_color = faded(theme.color("accent"), 0.7)
        self.scroll.bar_inactive_color = faded(theme.color("accent"), 0.25)
        self.scroll.scroll_y = 1

    def go_back(self):
        self.app.show_main()
