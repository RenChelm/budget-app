from datetime import datetime

from kivy.clock import Clock
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp, sp

from budget_periods import format_money, format_period, history_periods
from ui.common.back_screen import BackScreen
from ui.history.carry_over_button import CarryOverButton
from ui.common.page_carousel import PageCarousel
from ui.identifiers.name_select_popup import name_color
from ui.history.spending_chart import CategoryChart, NameChart
from ui.history.week_row import WeekRow

## PERIOD TEXT AND COLORS ##

def summary_text(weeks, weekly_max):
    # The header's last line: this week's daily allowance, or how the finished weeks went #
    if weekly_max is None:
        return "Tap Budget to set a weekly max"

    current = next((week for week in weeks if week["status"] == "current"), None)
    if current is not None:
        if current["left"] < 0:
            return f"This week: ${-current['left']:.2f} over"
        per_day = current["left"] / current["days_left"]
        days = f"{current['days_left']} day" + ("" if current["days_left"] == 1 else "s")
        return f"This week: ${per_day:.2f}/day · {days} left"

    weeks_over = sum(1 for week in weeks if week["left"] < 0)
    if weeks_over == 0:
        return "Under budget every week"
    return f"Over budget in {weeks_over} of {len(weeks)} weeks"

def with_name_colors(period, saved_names):
    # A copy of the period with each retailer, brand and payment method total in the color picked for it (None if it has none) #
    # They keep their colors in their lists, not on transactions; adding them here also #
    # makes a color change count as a change to the page, so its graphs get redrawn #
    colored = lambda kind, totals: [{**total, "color": name_color(saved_names.get(kind, []), total["name"])} for total in totals]
    return {
        **period,
        "retailers": colored("retailer", period["retailers"]),
        "brands": colored("brand", period["brands"]),
        "payment_methods": colored("payment_method", period["payment_methods"]),
    }

## ONE BUDGET PERIOD (HEADER + 4-5 WEEK ROWS + CHARTS + NEIGHBOR HINTS) ##

class PeriodPage(BoxLayout):
    def __init__(self, period, previous_period=None, next_period=None, on_week_tap=None, on_carry_over=None, mode="monthly", **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.period = period
        self.key = self.key_for(period, previous_period, next_period, mode)
        self.built = False
        self._build_args = (previous_period, next_period, on_week_tap, on_carry_over, mode)

    @staticmethod
    def key_for(period, previous_period, next_period, mode):
        # Everything the page shows; an equal key means a cached page is still right #
        # Saved data is never changed in place (each change makes a new list), so the key needs no copy of the period #
        bounds = lambda neighbor: (neighbor["start"], neighbor["end"]) if neighbor else None
        return (mode, period, bounds(previous_period), bounds(next_period))

    def build(self):
        # Pages are built when they're first about to be seen, since building every period's charts is slow #
        if self.built:
            return
        self.built = True
        period = self.period
        previous_period, next_period, on_week_tap, on_carry_over, mode = self._build_args

        # The weeks and category chart scroll when they don't all fit; the neighbor hints stay put below them #
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(12), dp(14)], spacing=dp(10))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.scroll.add_widget(self.content)
        self.add_widget(self.scroll)

        weeks = period["weeks"]
        weekly_max = period["weekly_max"]
        spent = sum(week["spent"] for week in weeks)

        ## HEADER ##

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(76))

        self.title_label = self._make_header_label(format_period(period["start"], period["end"], mode, with_year=True), sp(18), bold=True)

        if weekly_max is None:
            self.total_label = self._make_header_label(f"${spent:.2f} spent", sp(14))
        else:
            self.total_label = self._make_header_label(f"${spent:.2f} of {format_money(period['budget'])} · ${weekly_max:.2f}/week", sp(14))

        self.summary_label = self._make_header_label(summary_text(weeks, weekly_max), sp(14))

        header.add_widget(self.title_label)
        header.add_widget(self.total_label)

        # Monthly mode: explains a total raised or lowered by last month's amount, since its button is on last month's page #
        self.last_month_label = None
        carried_in = round(period["carried_in"], 2)
        if carried_in != 0:
            text = f"Last month's ${carried_in:.2f} leftover added" if carried_in > 0 else f"Last month's ${-carried_in:.2f} overspend subtracted"
            self.last_month_label = self._make_header_label(text, sp(13))
            header.add_widget(self.last_month_label)
            header.height += dp(25)

        header.add_widget(self.summary_label)

        # In monthly mode, what was left (or overspent) this month can be added to (or subtracted from) next month #
        carry_over = period["carry_over"]
        self.carry_btn = None
        if carry_over is not None and on_carry_over is not None:
            self.carry_btn = CarryOverButton(carry_over, unit="month", size_hint=(0.9, None), height=dp(28))
            self.carry_btn.bind(on_release=lambda inst: on_carry_over(period, not carry_over["carried"]))

            carry_row = AnchorLayout(size_hint_y=None, height=dp(38))
            carry_row.add_widget(self.carry_btn)
            header.add_widget(carry_row)
            header.height += carry_row.height

        self.content.add_widget(header)

        ## WEEK ROWS ##

        # Tapping a week opens its transactions #
        self.week_rows = []
        for number, week in enumerate(weeks, start=1):
            row = WeekRow(week, number, on_carry_over=on_carry_over)
            if on_week_tap is not None:
                row.bind(on_release=lambda inst, i=number - 1: on_week_tap(period, i))
            self.week_rows.append(row)
            self.content.add_widget(row)

        ## SPENDING BY CATEGORY, RETAILER, BRAND AND PAYMENT METHOD ##

        self.category_chart = CategoryChart(period["categories"])
        self.retailer_chart = NameChart("retailer", period["retailers"], period["spent"])
        self.brand_chart = NameChart("brand", period["brands"], period["spent"])
        self.payment_chart = NameChart("payment_method", period["payment_methods"], period["spent"])
        for chart in (self.category_chart, self.retailer_chart, self.brand_chart, self.payment_chart):
            self.content.add_widget(chart)

        ## NEIGHBOR HINTS ##

        hints = BoxLayout(size_hint_y=None, height=dp(36), padding=[dp(12), dp(4), dp(12), dp(8)])
        self.older_label = self._make_hint_label(
            f"‹ {format_period(previous_period['start'], previous_period['end'], mode)}" if previous_period else "", "left"
        )
        self.newer_label = self._make_hint_label(
            f"{format_period(next_period['start'], next_period['end'], mode)} ›" if next_period else "", "right"
        )
        hints.add_widget(self.older_label)
        hints.add_widget(self.newer_label)
        self.add_widget(hints)

    def _make_header_label(self, text, font_size, bold=False):
        label = Label(text=text, font_size=font_size, bold=bold, halign="center", valign="middle", color=(1, 1, 1, 1))
        label.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
        return label

    def _make_hint_label(self, text, halign):
        label = Label(text=text, font_size=sp(13), halign=halign, valign="middle", color=(1, 1, 1, 0.6))
        label.bind(size=lambda inst, val: setattr(inst, "text_size", inst.size))
        return label

## HISTORY SCREEN (SWIPE RIGHT FOR OLDER PERIODS) ##

class HistoryScreen(BackScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, title="History", **kwargs)

        ## PERIOD PAGES ##

        self.carousel = PageCarousel()
        self.layout.add_widget(self.carousel)

        # A swipe builds the page past the one it landed on, a frame later so the landing isn't held up #
        self._trigger_build_near = Clock.create_trigger(lambda dt: self.build_near(self.carousel.index))
        self.carousel.bind(index=lambda inst, index: self._trigger_build_near())

    def refresh(self, now=None, open_start=None):
        settings = self.app.budget_settings
        mode = settings["mode"]
        saved_names = getattr(self.app, "saved_names", {})
        periods = [
            with_name_colors(period, saved_names)
            for period in history_periods(self.app.saved_amounts, settings, now or datetime.now())
        ]

        # Pages are kept between visits; only a period whose numbers changed (or whose neighbors did) gets a new page #
        cached = {page.period["start"]: page for page in self.carousel.slides}
        pages = []
        for i, period in enumerate(periods):
            previous_period = periods[i - 1] if i > 0 else None
            next_period = periods[i + 1] if i + 1 < len(periods) else None

            page = cached.get(period["start"])
            if page is None or page.key != PeriodPage.key_for(period, previous_period, next_period, mode):
                page = PeriodPage(
                    period,
                    previous_period=previous_period,
                    next_period=next_period,
                    on_week_tap=lambda tapped, week_index: self.app.open_week(tapped["start"], tapped["end"], week_index),
                    on_carry_over=self.app.set_carry_over,
                    mode=mode
                )
            pages.append(page)

        if len(pages) != len(self.carousel.slides) or any(new is not old for new, old in zip(pages, self.carousel.slides)):
            self.carousel.clear_widgets()
            for page in pages:
                self.carousel.add_widget(page)

        # Opens on the current period unless asked for another (e.g. coming back from one of its weeks) #
        starts = [period["start"] for period in periods]
        self.carousel.index = starts.index(open_start) if open_start in starts else len(periods) - 1
        self.build_near(self.carousel.index)

    def build_near(self, index):
        # The page showing and the ones either side, which slide into view during a swipe #
        slides = self.carousel.slides
        for page in slides[max(index - 1, 0):index + 2]:
            page.build()

    def go_back(self):
        self.app.show_main()
