from datetime import datetime

from kivy.clock import Clock
from kivy.factory import Factory
from kivy.graphics import Color, Line
from kivy.properties import NumericProperty, ObjectProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.metrics import dp, sp

from core.budget_periods import format_range, period_weeks
from core.transactions import sorted_transactions
from ui.buttons.chevron_button import ChevronButton
from ui.transactions.entry_row import CATEGORY_TEXT_OPACITY, ROW_HEIGHT, EntryRow, row_data
from ui.common.page_carousel import PageCarousel

def category_opacity(app):
    # How solid rows draw their category's name, from Settings; 0 when it's turned off #
    settings = getattr(app, "app_settings", None)
    if settings is None:
        return CATEGORY_TEXT_OPACITY
    return settings["category_opacity"] if settings["category_text"] else 0

## THE WHOLE MONTH IN ONE LIST: EACH WEEK'S TRANSACTIONS UNDER A DIVIDER NAMING ITS START ##

DIVIDER_HEIGHT = dp(28)
DIVIDER_COLOR = (1, 1, 1, 0.3)
DIVIDER_TEXT_COLOR = (1, 1, 1, 0.75)
DIVIDER_GAP = dp(8)         # Between the text and the lines either side of it #

def divider_text(start, end, now, count):
    # The week's first and last days: "This Week · Dec 8 – 14" for the week holding `now`, "Dec 1 – 7" for the rest #
    days = format_range(start, end)
    text = f"This Week · {days}" if start <= now < end else days
    return text if count else f"{text} · No transactions"

def month_sections(pairs, weeks, now):
    # The whole month's (index, transaction) `pairs`, already sorted, split into its `weeks` (each (start, end)): #
    # [(start, end, pairs in that week)], keeping the sort within each week #
    # It's the week pages one above the other, newest at the top, whatever the sort; weeks that haven't started #
    # (`now` is before them) are left out, so the current week is at the top, unless something's already dated in #
    # one (a wrong clock, or imported data), which would otherwise have nowhere to show #
    sections = [(start, end, [pair for pair in pairs if start <= pair[1]["timestamp"] < end]) for start, end in reversed(weeks)]
    return [section for section in sections if section[0] <= now or section[2]]

def scroll_y_for(spans, start, view_height, bottom_space=0):
    # The list's scroll_y that puts the divider of the week starting `start` at the top (as near as the list allows) #
    # `bottom_space` is the empty room the list ends with #
    content = spans[-1][2] + bottom_space if spans else 0
    if content <= view_height:
        return 1
    top = next((top for week_start, top, _ in spans if week_start == start), 0)
    return 1 - min(top, content - view_height) / (content - view_height)

def majority_week(spans, view_top, view_height):
    # The start of the week whose part of the list ((start, top, bottom), measured down from the list's top) #
    # takes up the most of what's on screen (from `view_top` down `view_height`); the first wins a tie #
    best, most = None, 0
    for start, top, bottom in spans:
        shown = min(bottom, view_top + view_height) - max(top, view_top)
        if best is None or shown > most:
            best, most = start, shown
    return best

class WeekDivider(FloatLayout):
    # A faint line either side of the week's name #
    text = StringProperty("")

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.label = Label(font_size=sp(13), bold=True, color=DIVIDER_TEXT_COLOR, size_hint=(None, None))
        self.label.bind(texture_size=self.label.setter("size"), size=self._draw)
        self.add_widget(self.label)
        with self.canvas.before:
            Color(*DIVIDER_COLOR)
            self.lines = [Line(width=dp(1)), Line(width=dp(1))]
        self.bind(text=self.label.setter("text"), pos=self._draw, size=self._draw)

    def _draw(self, *args):
        self.label.center = self.center
        y = self.center_y
        inset = dp(10)
        self.lines[0].points = [self.x + inset, y, self.label.x - DIVIDER_GAP, y]
        self.lines[1].points = [self.label.right + DIVIDER_GAP, y, self.right - inset, y]

Factory.register("WeekDivider", cls=WeekDivider)

## ONE WEEK OF TRANSACTIONS (HEADER STRIP + LIST) ##
# `whole_period` makes it the whole month's (or weekly mode's month of weeks') transactions in one list instead #

class WeekTransactionsPage(BoxLayout):
    # With the whole month listed, the start of the week taking up most of the list on screen #
    visible_week = ObjectProperty(None, allownone=True)

    def __init__(self, carousel, number, count, start, end, whole_period=False, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.number = number
        self.start = start
        self.end = end
        self.whole_period = whole_period
        self.spans = []         # The whole month's weeks' parts of the list: (start, top, bottom), down from its top #
        self.scroll_target = None   # The week to scroll to once the list is laid out (see scroll_to_week) #
        self.bottom_space = 0

        ## HEADER STRIP (ARROWS ALSO CHANGE WEEK) ##

        header = BoxLayout(size_hint_y=None, height=dp(34))

        self.prev_btn = self._make_arrow("left", carousel.load_previous, visible=number > 1)
        self.title_label = Label(font_size=sp(15), bold=True)
        self.next_btn = self._make_arrow("right", carousel.load_next, visible=number < count)

        header.add_widget(self.prev_btn)
        header.add_widget(self.title_label)
        header.add_widget(self.next_btn)
        self.add_widget(header)

        ## TRANSACTION LIST ##

        body = FloatLayout()
        self.rv = RecycleView(do_scroll_x=False, pos_hint={"x": 0, "y": 0})

        # Every row is the same height; telling the list up front keeps it from measuring rows as they scroll #
        # into view, which changed its total height (and re-laid out every row) on almost every frame #
        layout = RecycleBoxLayout(
            default_size=(None, ROW_HEIGHT),
            default_size_hint=(1, None),
            size_hint=(1, None),
            orientation='vertical'
        )
        layout.bind(minimum_height=layout.setter('height'))

        # Ends with as much empty room as what floats over the bottom of the list (the main page's buttons and stats), #
        # so the last transactions can scroll up clear of it #
        self.layout = layout
        carousel.bind(bottom_space=self._set_bottom_space)
        self._set_bottom_space(carousel, carousel.bottom_space)

        self.rv.add_widget(layout)
        self.rv.layout_manager = layout
        self.rv.viewclass = EntryRow
        self.rv.key_viewclass = "viewclass"     # The whole month's week dividers name their own (see month_sections) #
        self.rv.data = []
        self.rv.bind(scroll_y=self.find_visible_week, height=self.find_visible_week)
        layout.bind(height=self.find_visible_week)

        # Empty-week message sits straight on the background, not in a row #
        self.empty_label = Label(
            size_hint=(1, None),
            height=dp(70),
            pos_hint={"x": 0, "top": 1}
        )

        body.add_widget(self.rv)
        body.add_widget(self.empty_label)
        self.add_widget(body)

    def _month_data(self, pairs, app, now, opacity):
        # Each week that's started gets a divider, then its transactions (none, if it has none yet) #
        data, self.spans, top = [], [], 0
        for start, end, week_pairs in month_sections(pairs, period_weeks(self.start, self.end), now):
            data.append({"viewclass": "WeekDivider", "height": DIVIDER_HEIGHT, "text": divider_text(start, end, now, len(week_pairs))})
            data += [row_data(index, entry, opacity) for index, entry in week_pairs]
            bottom = top + DIVIDER_HEIGHT + len(week_pairs) * ROW_HEIGHT
            self.spans.append((start, top, bottom))
            top = bottom
        return data

    def scroll_to_week(self, moment):
        # Like turning to a week's page: its divider goes to the top of the list #
        # Waits a frame, so the list knows how tall it is first #
        self.scroll_target = max((start for start, _, _ in self.spans if start <= moment), default=None)
        Clock.schedule_once(self._scroll_to_target, 0)

    def _scroll_to_target(self, *args):
        if self.scroll_target is not None:
            self.rv.scroll_y = scroll_y_for(self.spans, self.scroll_target, self.rv.height, self.bottom_space)
            self.scroll_target = None
            self.find_visible_week()

    def find_visible_week(self, *args):
        # Scrolling (or the list changing) can bring a different week to the middle of the screen #
        if not self.whole_period or not self.spans:
            self.visible_week = None
            return
        # Only the part of the list above what floats over its bottom counts as on screen #
        # At either end the week there wins, however short it is, so a week that's just started (at the top) or the #
        # month's first week (at the bottom) can always be shown #
        content = self.spans[-1][2] + self.bottom_space
        view = self.rv.height
        if content <= view or self.rv.scroll_y >= 1:
            self.visible_week = self.spans[0][0]
        elif self.rv.scroll_y <= 0:
            self.visible_week = self.spans[-1][0]
        else:
            view_top = (1 - self.rv.scroll_y) * (content - view)
            self.visible_week = majority_week(self.spans, view_top, max(view - self.bottom_space, 0))

    def _set_bottom_space(self, carousel, space):
        self.bottom_space = space
        self.layout.padding = [0, 0, 0, space]
        self.find_visible_week()

    def _make_arrow(self, pointing, action, visible):
        # Hidden (not removed) on the first/last week so the title stays centered #
        arrow = ChevronButton(
            pointing=pointing,
            size_hint_x=None,
            width=dp(44),
            disabled=not visible,
            opacity=1 if visible else 0
        )
        arrow.bind(on_release=lambda x: action())
        return arrow

    def refresh(self, app, now):
        current = self.start <= now < self.end
        if self.whole_period:
            name = "This Month" if current else "Month"
        else:
            name = "This Week" if current else f"Week {self.number}"
        self.title_label.text = f"{name} · {format_range(self.start, self.end)}"
        # Only the budget being shown's transactions #
        pairs = sorted_transactions(
            app.saved_amounts, self.start, self.end, app.sort_by, app.sort_descending, keep=app.in_current_budget
        )
        opacity = category_opacity(app)
        if self.whole_period:
            self.rv.data = self._month_data(pairs, app, now, opacity)
        else:
            self.rv.data = [row_data(index, entry, opacity) for index, entry in pairs]
        self.find_visible_week()

        if self.rv.data:
            self.empty_label.text = ""
        else:
            unit = "Month" if self.whole_period else "Week"
            self.empty_label.text = f"{unit} hasn't started." if now < self.start else "No transactions yet."

## THE 4-5 WEEKS OF ONE BUDGET PERIOD (SWIPE BETWEEN WEEKS) ##
# With `follow_list_by` (the main page), Settings can make it one page holding the whole period instead; All Budgets #
# is always the whole period #

class WeekCarousel(PageCarousel):
    # With the whole month on one page, the start of the week taking up most of the screen (see main.py's info panel) #
    visible_week = ObjectProperty(None, allownone=True)
    bottom_space = NumericProperty(0)       # Empty room each list ends with (see WeekTransactionsPage) #

    def __init__(self, app, follow_list_by=False, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.period = None
        self.follow_list_by = follow_list_by
        self.whole_period = False

    def lists_whole_period(self):
        if not self.follow_list_by:
            return False
        if getattr(self.app, "showing_all", False):
            return True
        settings = getattr(self.app, "app_settings", None)
        return settings is not None and settings["list_by"] == "month"

    def show_period(self, start, end, week_index=None, now=None):
        now = now or datetime.now()
        self.period = (start, end)

        self.whole_period = self.lists_whole_period()
        weeks = [(start, end)] if self.whole_period else period_weeks(start, end)
        self.clear_widgets()
        for number, (week_start, week_end) in enumerate(weeks, start=1):
            page = WeekTransactionsPage(self, number, len(weeks), week_start, week_end, self.whole_period)
            page.bind(visible_week=self.setter("visible_week"))
            self.add_widget(page)

        self.visible_week = None
        self.refresh(now)
        if week_index is not None and not self.whole_period:
            self.index = week_index
        else:
            self.show_week_of(now)

    def show_week_of(self, moment):
        # Turns to the page of the week holding `moment`, or with the whole period listed, scrolls to it #
        if self.whole_period:
            self.index = 0
            if self.slides:
                self.slides[0].scroll_to_week(moment)
        else:
            self.index = self.week_index_for(moment)

    def refresh(self, now=None):
        now = now or datetime.now()
        for page in self.slides:
            page.refresh(self.app, now)

    def current_week_start(self, now):
        # The start of the period's week holding `now` (or its last week, once it's over) #
        weeks = period_weeks(*self.period)
        return next((start for start, end in weeks if start <= now < end), weeks[-1][0] if now >= self.period[1] else weeks[0][0])

    def week_index_for(self, moment):
        for i, page in enumerate(self.slides):
            if page.start <= moment < page.end:
                return i
        return len(self.slides) - 1 if moment >= self.period[1] else 0
