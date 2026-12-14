import os

from kivy.app import App
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.core.text import Label as CoreLabel
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.properties import BooleanProperty, StringProperty, NumericProperty, ListProperty
from kivy.metrics import dp

from core.budget_periods import format_money
from core.transactions import in_budget
from ui.common.color_utils import contrast_color
from ui.common.stretched_text import StretchedText
from ui import theme
from ui.theme import BORDER_RADIUS, BORDER_WIDTH, UNCATEGORIZED

ROW_HEIGHT = dp(70)
UNCATEGORIZED_ROW_COLOR = list(UNCATEGORIZED)       # Muted, close to the background (the color scheme's); History's week rows use gray instead #
NOT_IN_BUDGET_OPACITY = 0.5                         # Dims a transaction left out of the budget #
CATEGORY_TEXT_OPACITY = 0.1                         # The category name fills the row, so it's see-through over the other text (changed in Settings) #
CATEGORY_TEXT_INSET = dp(3)                         # Room around the category name; keeps its letters inside the border and the rounded corners #
_MOTION_CONTROL = os.path.normpath(os.path.join(os.path.dirname(__file__), "..", "..", "assets", "fonts", "motion-control", "MotionControl-Bold.otf"))
CATEGORY_FONT = _MOTION_CONTROL if os.path.exists(_MOTION_CONTROL) else "Roboto"   # assets/fonts/ isn't in git, so a fresh copy uses Kivy's own font #
TEXT_INSET = dp(8)                                  # Room between the text and the row's left/right edges; clears the rounded corners #
AMOUNT_FONT_SIZE = ROW_HEIGHT * 0.38                # Its line is a bit under half the row's height #
PAYMENT_METHOD_FONT_SIZE = ROW_HEIGHT * 0.30        # A bit smaller than the amount above it #
NOTE_FONT_SIZE = ROW_HEIGHT * 0.30                  # A short note's size; longer notes shrink to fit, down to NAME_FONT_SIZE #
NAME_FONT_SIZE = ROW_HEIGHT * 0.19                  # The retailer and brand, and the smallest a note gets #
NOTE_FONT_STEP = dp(1)                              # A note shrinks this much at a time until it fits #
LEFT_WIDTH = 1 / 2                                  # Share of the row's width for the amount and payment method; the note, retailer and brand get the rest #
NOTE_LINES = 2                                      # Anything past the second line is left off #
DATE_FONT_SIZE = dp(11)                             # Small but legible #
NOT_IN_BUDGET_TEXT = "Not in budget"

def lines_shown(label):
    # How many lines of a wrapping label's text are drawn (none when it's blank) #
    # Kivy keeps no public count, so this reads the lines its text layout made, which stop at the label's height #
    return len(label._label._cached_lines) if label.text else 0

## SIZING THE NOTE TO FIT ##
# Sizes are whole steps, so only a handful of font sizes are ever loaded and measured #

NOTE_SIZES = [NOTE_FONT_SIZE - step * NOTE_FONT_STEP for step in range(int((NOTE_FONT_SIZE - NAME_FONT_SIZE) / NOTE_FONT_STEP) + 1)]
if NOTE_SIZES[-1] > NAME_FONT_SIZE:
    NOTE_SIZES.append(NAME_FONT_SIZE)
MAX_CACHED_NOTES = 256      # Notes repeat ("Lunch", "Coffee"), so each one's fit is kept instead of measured again #

_measurers = {}             # Font size -> a measurer for note text (bold, like the note) at that size #
_note_fits = {}             # (note, width, height) -> (font size, lines) #

def measurer(size):
    if size not in _measurers:
        _measurers[size] = CoreLabel(font_size=size, bold=True)
    return _measurers[size]

def line_height(size):
    return measurer(size).get_extents("")[1]

def wrapped(text, width, size):
    # The lines `text` wraps into at `width` and `size`, breaking between words the way a label does #
    measure = measurer(size).get_extents
    lines, line = [], ""
    for word in text.split():
        longer = f"{line} {word}" if line else word
        if line and measure(longer)[0] > width:
            lines.append(line)
            line = word
        else:
            line = longer
    return lines + [line] if line else lines

def note_fit(text, width, height):
    # (font size, lines) for the biggest a note can be and still fit in `width` x `height`, on one line or two #
    # A note too long to fit even at the smallest size is drawn at that size and cut off after its second line #
    key = (text, width, height)
    if key not in _note_fits:
        if len(_note_fits) >= MAX_CACHED_NOTES:
            del _note_fits[next(iter(_note_fits))]      # Oldest first #
        _note_fits[key] = (NAME_FONT_SIZE, NOTE_LINES)
        for size in NOTE_SIZES:
            lines = wrapped(text, width, size)
            fits_across = all(measurer(size).get_extents(line)[0] <= width for line in lines)
            if fits_across and len(lines) <= NOTE_LINES and len(lines) * line_height(size) <= height:
                _note_fits[key] = (size, len(lines))
                break
    return _note_fits[key]

## WHAT A ROW SHOWS FOR ONE TRANSACTION ##

def row_data(index, entry, category_opacity=CATEGORY_TEXT_OPACITY):
    # `index` is the transaction's place in the saved list, for opening it to edit #
    # `category_opacity` is how solid the category's name is drawn; 0 hides it (both set in Settings) #
    # A transaction left out of the budget is marked at the bottom of its row, and its row is dimmed #
    category, retailer, brand = entry.get("category"), entry.get("retailer"), entry.get("brand")
    return {
        "timestamp_text": entry["timestamp"].strftime("%b %d, %I:%M %p"),
        "category_text": category["name"] if category else "Uncategorized",
        "amount_text": format_money(entry["amount"]),
        "note_text": entry.get("note") or "",
        "retailer_text": f"from {retailer}" if retailer else "",
        "brand_text": f"by {brand}" if brand else "",
        "payment_method_text": entry.get("payment_method") or "",
        "index": index,
        "category_color": category["color"] if category else list(theme.color("uncategorized")),
        "category_opacity": category_opacity,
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
    category_opacity = NumericProperty(CATEGORY_TEXT_OPACITY)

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
                width=BORDER_WIDTH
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

        ## PAYMENT METHOD (UNDER THE AMOUNT, A BIT SMALLER; A LONG NAME ENDS IN "...") ##

        self.payment_method_label = self._make_label(PAYMENT_METHOD_FONT_SIZE, shorten=True)

        ## NOTE (TOP-RIGHT, BOLD, SHORT OF THE DATE; SHRINKS TO FIT ON ONE LINE OR TWO) ##
        # Kivy's max_lines doesn't stop a wrapping label, so the note is cut off at two lines' height instead #

        self.note_label = self._make_label(NOTE_FONT_SIZE, halign="right", valign="top", bold=True)
        self.note_line_height = CoreLabel(font_size=NOTE_FONT_SIZE).get_extents("")[1]
        self.note_fit = None                                        # The (note, width, height) it was last sized for #
        self.note_line_used = self.note_line_height                 # Height of one of its lines at the size it's drawn #
        self.note_label.bind(texture=self.update_rect)     # A small note's size stays two lines tall, so a change from one line to two only shows here #

        ## RETAILER AND BRAND (RIGHT HALF, RIGHT UNDER THE NOTE'S LAST LINE; A LONG NAME ENDS IN "...") ##

        self.retailer_label = self._make_label(NAME_FONT_SIZE, halign="right", shorten=True)
        self.brand_label = self._make_label(NAME_FONT_SIZE, halign="right", shorten=True)
        self.name_line_height = CoreLabel(font_size=NAME_FONT_SIZE).get_extents("")[1]

        ## DATE (CENTERED, AGAINST THE ROW'S TOP EDGE) ##

        self.timestamp_label = self._make_label(DATE_FONT_SIZE)

        ## NOT IN BUDGET MARK (CENTERED, AGAINST THE ROW'S BOTTOM EDGE, LIKE THE DATE; ONLY ON A TRANSACTION LEFT OUT OF THE BUDGET) ##

        self.not_in_budget_label = self._make_label(DATE_FONT_SIZE)

        self.bind(
            timestamp_text=self.timestamp_label.setter("text"),
            category_text=lambda inst, value: setattr(self.category_label, "text", value.upper()),     # Shown in capitals #
            note_text=self.fit_note,
            retailer_text=self.show_names,
            brand_text=self.show_names,
            payment_method_text=self.payment_method_label.setter("text"),
            amount_text=self.amount_label.setter("text"),
            category_color=self.update_color,
            in_budget=self.update_in_budget,
            category_opacity=self.category_label.setter("opacity"),
            pos=self.update_rect, size=self.update_rect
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

        # The amount and payment method share the left side #
        left_width = max(0, self.width * LEFT_WIDTH - TEXT_INSET)
        self.amount_label.text_size = self.payment_method_label.text_size = (left_width, None)

        # The note, retailer and brand fill the rest of the row, with the same room on both sides #
        side_width = max(0, self.width * (1 - LEFT_WIDTH) - 2 * TEXT_INSET)

        note_width = self.note_width()
        self.fit_note()

        self.amount_label.pos = (self.x + TEXT_INSET, self.top - BORDER_WIDTH - self.amount_label.height)
        self.payment_method_label.pos = (self.x + TEXT_INSET, self.amount_label.y - self.payment_method_label.height)
        self.timestamp_label.pos = (self.center_x - self.timestamp_label.width / 2, self.top - BORDER_WIDTH - self.timestamp_label.height)
        self.note_label.pos = (self.right - TEXT_INSET - self.note_label.width, self.top - BORDER_WIDTH - self.note_label.height)

        # The retailer and brand hug the note (and the brand hugs the note itself when there's no retailer) #
        # With no note they move up beside the date, so there they end short of it too #
        names_top = self.top - BORDER_WIDTH - lines_shown(self.note_label) * self.note_line_used
        brand_top = names_top - (self.name_line_height if self.retailer_label.text else 0)
        date_bottom = self.timestamp_label.y
        self.retailer_label.text_size = (note_width if names_top > date_bottom else side_width, None)
        self.brand_label.text_size = (note_width if brand_top > date_bottom else side_width, None)
        self.retailer_label.pos = (self.right - TEXT_INSET - self.retailer_label.width, names_top - self.retailer_label.height)
        self.brand_label.pos = (self.right - TEXT_INSET - self.brand_label.width, brand_top - self.brand_label.height)
        self.not_in_budget_label.pos = (self.center_x - self.not_in_budget_label.width / 2, self.y + BORDER_WIDTH)

    def note_width(self):
        # The note shares the top of the row with the date, so it ends that far short of it; its second line is as long as its first #
        side_width = max(0, self.width * (1 - LEFT_WIDTH) - 2 * TEXT_INSET)
        date_right = self.center_x + self.timestamp_label.width / 2
        return max(0, min(side_width, self.right - TEXT_INSET - date_right - TEXT_INSET))

    def show_names(self, *args):
        # The retailer and brand take room from under the note, so it's sized again to fit what's left #
        self.retailer_label.text = self.retailer_text
        self.brand_label.text = self.brand_text
        self.fit_note()

    def fit_note(self, *args):
        # The note is drawn as big as it can be, from NOTE_FONT_SIZE down to NAME_FONT_SIZE, on one line or two, #
        # in the room above the retailer and brand #
        # Scrolling moves the row every frame, so it's only sized again when the note or the room for it changes #
        width = self.note_width()
        names = bool(self.retailer_text) + bool(self.brand_text)
        height = self.height - 2 * BORDER_WIDTH - names * self.name_line_height
        if self.note_fit == (self.note_text, width, height):
            return
        self.note_fit = (self.note_text, width, height)

        font_size, lines = note_fit(self.note_text, width, height)
        self.note_line_used = line_height(font_size)
        self.note_label.font_size = font_size
        self.note_label.text_size = (width, max(1, lines) * self.note_line_used)
        self.note_label.text = self.note_text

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
