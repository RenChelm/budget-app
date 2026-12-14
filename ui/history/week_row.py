from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.floatlayout import FloatLayout
from kivy.core.text import Label as CoreLabel
from kivy.uix.label import Label
from kivy.graphics import Color, RoundedRectangle, Line
from kivy.metrics import dp

from core.budget_periods import format_money, format_range
from ui.common.color_utils import contrast_color
from ui.common.stretched_text import StretchedText
from ui.history.carry_over_button import CarryOverButton
from ui.theme import BORDER_RADIUS, BORDER_WIDTH
from ui.transactions.entry_row import (
    AMOUNT_FONT_SIZE, CATEGORY_FONT, CATEGORY_TEXT_INSET, CATEGORY_TEXT_OPACITY, DATE_FONT_SIZE, NAME_FONT_SIZE,
    NOTE_FONT_SIZE, PAYMENT_METHOD_FONT_SIZE, TEXT_INSET, line_height, lines_shown, note_fit
)

UNCATEGORIZED_COLOR = (0.5, 0.5, 0.5, 1)    # Neutral gray; the main list's uncategorized green blends into the background
EMPTY_COLOR = (1, 1, 1, 0.08)               # Faint fill for weeks with nothing spent
UPCOMING_TEXT_COLOR = (1, 1, 1, 0.6)
CURRENT_BORDER_WIDTH = dp(1.5)
OVER_BORDER_WIDTH = dp(2)
BAR_HEIGHT = dp(6)
BAR_INSET = dp(12)
PILL_WIDTH = 0.55      # Share of the row; the bar shortens to make room #
PILL_GAP = dp(8)
WEEK_ROW_HEIGHT = dp(84)        # A bit taller than a transaction row, so the bar has room under the text #
BAR_BOTTOM = dp(11)             # From the row's bottom edge, where it always was, well clear of the border #
PILL_HEIGHT = dp(18)
PILL_BOTTOM = BAR_BOTTOM + (BAR_HEIGHT - PILL_HEIGHT) / 2    # Centered on the bar #
STATUS_FONT_SIZE = PAYMENT_METHOD_FONT_SIZE * 0.8   # Left/over: a bit smaller than a payment method, to fit "$147.14 over" #

## ROW COLORS FOR ONE WEEK'S SUMMARY ##

def row_colors(week):
    # (fill, text color, border color, border width) #
    # Fill shows the top category; over/under is shown by the bar, text and border instead #
    status = week["status"]
    top = week["top_category"]
    over = week["left"] is not None and week["left"] < 0

    if status == "upcoming":
        fill, text_color, border_color = (0, 0, 0, 0), UPCOMING_TEXT_COLOR, (1, 1, 1, 0.35)
    elif top is None:
        fill, text_color, border_color = EMPTY_COLOR, (1, 1, 1, 1), (0, 0, 0, 1)
    else:
        fill = top["color"] or UNCATEGORIZED_COLOR
        text_color, border_color = contrast_color(fill), (0, 0, 0, 1)

    border_width = BORDER_WIDTH
    if status == "current":
        border_color, border_width = (1, 1, 1, 1), CURRENT_BORDER_WIDTH
    if over:
        border_width = OVER_BORDER_WIDTH

    return fill, text_color, border_color, border_width

## ONE WEEK'S SUMMARY, LAID OUT LIKE A TRANSACTION ROW ##
# The week's top category stretched behind everything (as solid as Settings says, like the transaction rows), what was #
# spent large on the top left with what's left or over under it, the dates small against the top edge, and the top #
# category's share bold on the top right with the purchase count under it. The bar (spent against the week's budget) #
# and the Add/Subtract pill run along the bottom #

class WeekRow(ButtonBehavior, FloatLayout):
    def __init__(self, week, number, on_carry_over=None, category_opacity=CATEGORY_TEXT_OPACITY, **kwargs):
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = WEEK_ROW_HEIGHT
        self.week = week
        self.carry_btn = None

        status = week["status"]
        top = week["top_category"]
        over = week["left"] is not None and week["left"] < 0

        ## STATE-DEPENDENT STYLING ##

        fill, text_color, border_color, border_width = row_colors(week)
        self.fill_color, self.text_color = fill, text_color

        with self.canvas.before:
            Color(*fill)
            self.bg_rect = RoundedRectangle(radius=[BORDER_RADIUS])
            Color(*border_color)
            self.border_line = Line(width=border_width)

        ## PROGRESS BAR (SPENT VS THIS WEEK'S BUDGET) ##

        # Subtracting an earlier overspend can leave no budget at all, which shows as a full bar #
        self.show_bar = week["budget"] is not None and status != "upcoming"
        if not self.show_bar:
            self.bar_fraction = 0
        elif week["budget"] <= 0:
            self.bar_fraction = 1
        else:
            self.bar_fraction = max(0, min(week["spent"] / week["budget"], 1))

        # Drawn over the stretched category name (a widget, so it's drawn after the row's own background), so it shows #
        # however solid Settings makes the name #
        if self.show_bar:
            with self.canvas.after:
                Color(*text_color[:3], 0.25)
                self.bar_track = RoundedRectangle(radius=[BAR_HEIGHT / 2])
                Color(*text_color[:3], 0.85)
                self.bar_fill = RoundedRectangle(radius=[BAR_HEIGHT / 2])

        ## TOP CATEGORY (STRETCHED TO FILL THE ROW EDGE TO EDGE, BEHIND THE OTHER TEXT) ##

        self.category_label = StretchedText(
            text=(top["name"] or "Uncategorized").upper() if top is not None and status != "upcoming" else "",
            pos_hint={"x": 0, "y": 0},
            font_name=CATEGORY_FONT,
            padding=CATEGORY_TEXT_INSET,
            opacity=category_opacity,
            color=text_color
        )
        self.add_widget(self.category_label)

        ## LABEL TEXT ##

        dates_text = f"Week {number} · {format_range(week['start'], week['end'])}"

        if status == "upcoming":
            spent_text, share_text, count_text, status_text = "", "Upcoming", "", ""
        else:
            spent_text = format_money(week["spent"])

            if top is None:
                share_text, count_text = "No spending", ""
            else:
                share_text = f"{top['name'] or 'Uncategorized'} {week['top_share']:.0%}"
                count_text = f"{week['count']} purchase" + ("" if week["count"] == 1 else "s")

            if week["left"] is None:
                status_text = ""
            elif over:
                status_text = f"${-week['left']:.2f} over"
            else:
                status_text = f"${week['left']:.2f} left"

        ## SPENT (TOP-LEFT, LARGE AND BOLD, LIKE A TRANSACTION'S AMOUNT) ##

        self.spent_label = self._make_label(spent_text, AMOUNT_FONT_SIZE, bold=True)

        ## LEFT / OVER (UNDER THE SPENT, LIKE THE PAYMENT METHOD) ##

        self.status_label = self._make_label(status_text, STATUS_FONT_SIZE)

        ## DATES (CENTERED, AGAINST THE ROW'S TOP EDGE, LIKE A TRANSACTION'S DATE) ##

        self.dates_label = self._make_label(dates_text, DATE_FONT_SIZE)

        ## TOP CATEGORY'S SHARE (TOP-RIGHT, BOLD) AND THE PURCHASE COUNT RIGHT UNDER ITS LAST LINE ##
        # Fitted exactly like a transaction's note (note_fit in entry_row.py): as big as it can be, from NOTE_FONT_SIZE #
        # down to NAME_FONT_SIZE, on one line or two, and cut off after the second only if it can't fit even then #
        # Kivy's max_lines doesn't stop a wrapping label, so it's cut off at two lines' height instead #

        self.share_text = share_text
        self.share_label = self._make_label("", NOTE_FONT_SIZE, halign="right", valign="top", bold=True, shorten=False)
        self.share_fit = None                                       # The (share, width, height) it was last sized for #
        self.share_line_used = line_height(NOTE_FONT_SIZE)         # Height of one of its lines at the size it's drawn #
        self.share_label.bind(texture=self.update_rect)     # A change from one line to two only shows here #
        self.count_label = self._make_label(count_text, NAME_FONT_SIZE, halign="right")
        self.count_line_height = CoreLabel(font_size=NAME_FONT_SIZE).get_extents("")[1]

        ## ADD / SUBTRACT THIS WEEK'S AMOUNT ON NEXT WEEK (BESIDE THE BAR) ##
        # In weekly mode, what was left (or overspent) this week can be added to (or subtracted from) next week #
        # The amount is this week's own left/over status, so the button only says where it goes #

        carry_over = week.get("carry_over")
        if carry_over is not None and on_carry_over is not None:
            self.carry_btn = CarryOverButton(
                carry_over,
                unit="week",
                with_amount=False,
                outline_color=text_color,
                size_hint=(PILL_WIDTH, None),
                height=PILL_HEIGHT,
                pos_hint={"right": 0.96}
            )
            self.carry_btn.bind(on_release=lambda inst: on_carry_over(week, not carry_over["carried"]))
            self.add_widget(self.carry_btn)

        self.bind(pos=self.update_rect, size=self.update_rect)

    def _make_label(self, text, font_size, halign="left", valign="bottom", bold=False, shorten=True):
        # Each label is exactly as big as its text (a long one ends in "..."), and update_rect places it in the row #
        label = Label(
            text=text,
            font_size=font_size,
            bold=bold,
            shorten=shorten,
            shorten_from="right",
            size_hint=(None, None),
            halign=halign,
            valign=valign,
            color=self.text_color
        )
        label.bind(texture_size=label.setter("size"), size=self.update_rect)
        self.add_widget(label)
        return label

    def share_width(self):
        # Like the note, it shares the top of the row with the dates, so it ends that far short of them #
        dates_right = self.center_x + self.dates_label.width / 2
        return max(0, min(self.width / 2 - 2 * TEXT_INSET, self.right - TEXT_INSET - dates_right - TEXT_INSET))

    def fit_share(self):
        # Sized like a transaction's note (see fit_note in entry_row.py), in the room above the purchase count and #
        # the bar; only sized again when the share or the room for it changes #
        width = self.share_width()
        count = self.count_line_height if self.count_label.text else 0
        bar_top = BAR_BOTTOM + BAR_HEIGHT if self.show_bar else 0
        height = max(0, self.height - 2 * BORDER_WIDTH - count - bar_top)
        if self.share_fit == (self.share_text, width, height):
            return
        self.share_fit = (self.share_text, width, height)

        font_size, lines = note_fit(self.share_text, width, height)
        self.share_line_used = line_height(font_size)
        self.share_label.font_size = font_size
        self.share_label.text_size = (width, max(1, lines) * self.share_line_used)
        self.share_label.text = self.share_text

    def update_rect(self, *args):
        self.bg_rect.pos = self.pos
        self.bg_rect.size = self.size
        self.border_line.rounded_rectangle = (self.x, self.y, self.width, self.height, BORDER_RADIUS)

        # The spent and left/over share the left half; the share and purchase count the right, short of the dates #
        half = max(0, self.width / 2 - TEXT_INSET)
        self.spent_label.text_size = self.status_label.text_size = (half, None)
        top = self.top - BORDER_WIDTH
        self.dates_label.pos = (self.center_x - self.dates_label.width / 2, top - self.dates_label.height)
        self.fit_share()
        self.count_label.text_size = (half, None)

        self.spent_label.pos = (self.x + TEXT_INSET, top - self.spent_label.height)
        self.status_label.pos = (self.x + TEXT_INSET, self.spent_label.y - self.status_label.height)
        self.share_label.pos = (self.right - TEXT_INSET - self.share_label.width, top - self.share_label.height)
        count_top = top - lines_shown(self.share_label) * self.share_line_used
        self.count_label.pos = (self.right - TEXT_INSET - self.count_label.width, count_top - self.count_label.height)

        if self.carry_btn is not None:
            self.carry_btn.y = self.y + PILL_BOTTOM

        if self.show_bar:
            bar_width = self.width - 2 * BAR_INSET
            bar_pos = (self.x + BAR_INSET, self.y + BAR_BOTTOM)

            # Lined up with the pill's middle #
            if self.carry_btn is not None:
                bar_width = self.width * (0.96 - PILL_WIDTH) - PILL_GAP - BAR_INSET
                bar_pos = (self.x + BAR_INSET, self.y + PILL_BOTTOM + (PILL_HEIGHT - BAR_HEIGHT) / 2)
            self.bar_track.pos = bar_pos
            self.bar_track.size = (bar_width, BAR_HEIGHT)
            self.bar_fill.pos = bar_pos
            self.bar_fill.size = (bar_width * self.bar_fraction, BAR_HEIGHT)
