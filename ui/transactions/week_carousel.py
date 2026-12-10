from datetime import datetime

from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.metrics import dp, sp

from budget_periods import format_range, period_weeks
from transactions import sorted_transactions
from ui.buttons.chevron_button import ChevronButton
from ui.transactions.entry_row import ROW_HEIGHT, EntryRow, row_data
from ui.common.page_carousel import PageCarousel

## ONE WEEK OF TRANSACTIONS (HEADER STRIP + LIST) ##

class WeekTransactionsPage(BoxLayout):
    def __init__(self, carousel, number, count, start, end, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.number = number
        self.start = start
        self.end = end

        ## HEADER STRIP (ARROWS ALSO CHANGE WEEK) ##

        header = BoxLayout(size_hint_y=None, height=dp(34))

        self.prev_btn = self._make_arrow("left", carousel.load_previous, visible=number > 1)
        self.title_label = Label(font_size=sp(15), bold=True, color=(1, 1, 1, 1))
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

        self.rv.add_widget(layout)
        self.rv.layout_manager = layout
        self.rv.viewclass = EntryRow
        self.rv.data = []

        # Empty-week message sits straight on the background, not in a row #
        self.empty_label = Label(
            size_hint=(1, None),
            height=dp(70),
            pos_hint={"x": 0, "top": 1},
            color=(1, 1, 1, 1)
        )

        body.add_widget(self.rv)
        body.add_widget(self.empty_label)
        self.add_widget(body)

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
        name = "This Week" if self.start <= now < self.end else f"Week {self.number}"
        self.title_label.text = f"{name} · {format_range(self.start, self.end)}"
        # Only the budget being shown's transactions #
        pairs = sorted_transactions(
            app.saved_amounts, self.start, self.end, app.sort_by, app.sort_descending, keep=app.in_current_budget
        )
        self.rv.data = [row_data(index, entry) for index, entry in pairs]

        if self.rv.data:
            self.empty_label.text = ""
        else:
            self.empty_label.text = "Week hasn't started." if now < self.start else "No transactions yet."

## THE 4-5 WEEKS OF ONE BUDGET PERIOD (SWIPE BETWEEN WEEKS) ##

class WeekCarousel(PageCarousel):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.period = None

    def show_period(self, start, end, week_index=None, now=None):
        now = now or datetime.now()
        self.period = (start, end)

        weeks = period_weeks(start, end)
        self.clear_widgets()
        for number, (week_start, week_end) in enumerate(weeks, start=1):
            self.add_widget(WeekTransactionsPage(self, number, len(weeks), week_start, week_end))

        self.refresh(now)
        self.index = week_index if week_index is not None else self.week_index_for(now)

    def refresh(self, now=None):
        now = now or datetime.now()
        for page in self.slides:
            page.refresh(self.app, now)

    def week_index_for(self, moment):
        for i, page in enumerate(self.slides):
            if page.start <= moment < page.end:
                return i
        return len(self.slides) - 1 if moment >= self.period[1] else 0
