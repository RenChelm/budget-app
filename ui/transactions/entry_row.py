import os

from kivy.app import App
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.properties import BooleanProperty, StringProperty, NumericProperty, ListProperty
from kivy.metrics import dp

from transactions import in_budget
from ui.common.color_utils import contrast_color
from ui.common.stretched_text import StretchedText

BORDER_WIDTH = dp(1.1)
BORDER_RADIUS = dp(10)
ROW_HEIGHT = dp(70)
UNCATEGORIZED_ROW_COLOR = [0.30, 0.45, 0.32, 1]     # Muted green; History's week rows use gray instead #
NOT_IN_BUDGET_OPACITY = 0.5                         # Dims a transaction left out of the budget #
CATEGORY_TEXT_OPACITY = 0.1                         # The category name fills the row, so it's see-through over the other text #
CATEGORY_TEXT_INSET = dp(3)                         # Room around the category name; keeps its letters inside the border and the rounded corners #
_MOTION_CONTROL = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "fonts", "motion-control", "MotionControl-Bold.otf"))
CATEGORY_FONT = _MOTION_CONTROL if os.path.exists(_MOTION_CONTROL) else "Roboto"   # assets/fonts/ isn't in git, so a fresh copy uses Kivy's own font #
TEXT_INSET = dp(8)                                  # Room between the text and the row's left/right edges; clears the rounded corners #
AMOUNT_FONT_SIZE = ROW_HEIGHT * 0.38                # Its line is a bit under half the row's height #
NOTE_FONT_SIZE = ROW_HEIGHT * 0.19                  # Each of its lines is a bit under a quarter of the row's height #
NOTE_WIDTH = 1 / 2                                  # Share of the row's width the note runs across before wrapping; the retailer and brand get the rest #
NOTE_LINES = 2                                      # Anything past the second line is left off #
DATE_FONT_SIZE = dp(11)                             # Small but legible #
NOT_IN_BUDGET_TEXT = "Not in budget"

## WHAT A ROW SHOWS FOR ONE TRANSACTION ##

def row_data(index, entry):
    # `index` is the transaction's place in the saved list, for opening it to edit #
    # A transaction left out of the budget is marked at the bottom of its row, and its row is dimmed #
    category, retailer, brand = entry.get("category"), entry.get("retailer"), entry.get("brand")
    return {
        "timestamp_text": entry["timestamp"].strftime("%b %d, %I:%M %p"),
        "category_text": category["name"] if category else "Uncategorized",
        "amount_text": f"${entry['amount']:.2f}",
        "note_text": entry.get("note") or "",
        "retailer_text": f"from {retailer}" if retailer else "",
        "brand_text": f"by {brand}" if brand else "",
        "payment_method_text": entry.get("payment_method") or "",
        "index": index,
        "category_color": category["color"] if category else UNCATEGORIZED_ROW_COLOR,
        "in_budget": in_budget(entry)
    }

## TRANSACTION ROW (TAP TO EDIT; SIDEWAYS SWIPES BELONG TO THE WEEK CAROUSEL) ##

class EntryRow(ButtonBehavior, FloatLayout):
    timestamp_text = StringProperty("")
    category_text = StringProperty("")
    amount_text = StringProperty("")
    note_text = StringProperty("")
    retailer_text = StringProperty("")
    brand_text = StringProperty("")
    payment_method_text = StringProperty("")
    index = NumericProperty(0)
    category_color = ListProperty(UNCATEGORIZED_ROW_COLOR)
    in_budget = BooleanProperty(True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = ROW_HEIGHT

        with self.canvas.before:
            self.bg_color_instruction = Color(*self.category_color)
            self.bg_rect = RoundedRectangle(
                radius=[BORDER_RADIUS],
                pos=self.pos,
                size=self.size
            )
            Color(0, 0, 0, 1)
            self.border_line = Line(
                rounded_rectangle=(self.x, self.y, self.width, self.height, BORDER_RADIUS),
                width=BORDER_WIDTH,
            )

        ## CATEGORY (STRETCHED TO FILL THE ROW EDGE TO EDGE, BEHIND THE OTHER TEXT) ##

        self.category_label = StretchedText(
            pos_hint={"x": 0, "y": 0},      # Without a pos_hint, a FloatLayout never moves a child to its row #
            font_name=CATEGORY_FONT,
            padding=CATEGORY_TEXT_INSET,
            opacity=CATEGORY_TEXT_OPACITY,
            color=contrast_color(self.category_color)
        )
        self.add_widget(self.category_label)

        ## AMOUNT (TOP-LEFT, LARGE AND BOLD) ##

        self.amount_label = self._make_label(AMOUNT_FONT_SIZE, bold=True)

        ## NOTE (UNDER THE AMOUNT; WRAPS ONCE HALFWAY ACROSS THE ROW) ##
        # Kivy's max_lines doesn't stop a wrapping label, so the note is cut off at two lines' height instead #

        self.note_label = self._make_label(NOTE_FONT_SIZE, valign="top")
        self.note_line_height = CoreLabel(font_size=NOTE_FONT_SIZE).get_extents("")[1]

        ## RETAILER AND BRAND (RIGHT HALF, ON THE SAME LINES AS THE NOTE; A LONG NAME ENDS IN "...") ##

        self.retailer_label = self._make_label(NOTE_FONT_SIZE, halign="right", shorten=True)
        self.brand_label = self._make_label(NOTE_FONT_SIZE, halign="right", shorten=True)

        ## PAYMENT METHOD (TOP-RIGHT, JUST ABOVE THE RETAILER) ##

        self.payment_method_label = self._make_label(NOTE_FONT_SIZE, halign="right", shorten=True)

        ## DATE (CENTERED, AGAINST THE ROW'S TOP EDGE) ##

        self.timestamp_label = self._make_label(DATE_FONT_SIZE)

        ## NOT IN BUDGET MARK (CENTERED, AGAINST THE ROW'S BOTTOM EDGE, LIKE THE DATE; ONLY ON A TRANSACTION LEFT OUT OF THE BUDGET) ##

        self.not_in_budget_label = self._make_label(DATE_FONT_SIZE)

        self.bind(
            timestamp_text=self.timestamp_label.setter("text"),
            category_text=lambda inst, value: setattr(self.category_label, "text", value.upper()),     # Shown in capitals #
            note_text=self.note_label.setter("text"),
            retailer_text=self.retailer_label.setter("text"),
            brand_text=self.brand_label.setter("text"),
            payment_method_text=self.payment_method_label.setter("text"),
            amount_text=self.amount_label.setter("text"),
            category_color=self.update_color,
            in_budget=self.update_in_budget,
            pos=self.update_rect, size=self.update_rect,
        )

    def _make_label(self, font_size, halign="left", valign="bottom", bold=False, shorten=False):
        # Each label is exactly as big as its text, and update_rect places it in the row #
        # (A FloatLayout leaves a child alone when it has no size_hint or pos_hint) #
        label = Label(
            text="",
            font_size=font_size,
            bold=bold,
            shorten=shorten,
            shorten_from="right",
            size_hint=(None, None),
            halign=halign,
            valign=valign,
            color=contrast_color(self.category_color)
        )
        label.bind(texture_size=label.setter("size"), size=self.update_rect)
        self.add_widget(label)
        return label

    def on_release(self):
        App.get_running_app().open_edit_window(self.index)

    def update_rect(self, *args):
        self.bg_rect.pos = (self.x, self.y)
        self.bg_rect.size = (self.width, self.height)
        self.border_line.rounded_rectangle = (self.x, self.y, self.width, self.height, BORDER_RADIUS)

        # The amount and note wrap at the same width; the note's second line is as long as its first #
        text_width = max(0, self.width * NOTE_WIDTH - TEXT_INSET)
        self.amount_label.text_size = (text_width, None)
        self.note_label.text_size = (text_width, NOTE_LINES * self.note_line_height)

        # The payment method, retailer and brand fill the rest of the row, with the same room on both sides #
        side_width = max(0, self.width * (1 - NOTE_WIDTH) - 2 * TEXT_INSET)
        self.payment_method_label.text_size = self.retailer_label.text_size = self.brand_label.text_size = (side_width, None)

        self.amount_label.pos = (self.x + TEXT_INSET, self.top - BORDER_WIDTH - self.amount_label.height)
        self.note_label.pos = (self.x + TEXT_INSET, self.amount_label.y - self.note_label.height)
        self.timestamp_label.pos = (self.center_x - self.timestamp_label.width / 2, self.top - BORDER_WIDTH - self.timestamp_label.height)
        self.payment_method_label.pos = (self.right - TEXT_INSET - self.payment_method_label.width, self.note_label.top)
        self.retailer_label.pos = (self.right - TEXT_INSET - self.retailer_label.width, self.note_label.top - self.retailer_label.height)
        self.brand_label.pos = (self.right - TEXT_INSET - self.brand_label.width, self.note_label.top - self.note_line_height - self.brand_label.height)
        self.not_in_budget_label.pos = (self.center_x - self.not_in_budget_label.width / 2, self.y + BORDER_WIDTH)

    def update_color(self, instance, value):
        self.bg_color_instruction.rgba = value
        color = contrast_color(value)
        for label in (
            self.category_label, self.amount_label, self.note_label, self.retailer_label, self.brand_label,
            self.payment_method_label, self.timestamp_label, self.not_in_budget_label
        ):
            label.color = color

    def update_in_budget(self, instance, value):
        self.opacity = 1 if value else NOT_IN_BUDGET_OPACITY
        self.not_in_budget_label.text = "" if value else NOT_IN_BUDGET_TEXT
