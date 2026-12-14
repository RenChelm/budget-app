from datetime import datetime

from kivy.clock import Clock
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp, sp

from core.budget_periods import format_money, format_period
from core.named_lists import name_color
from core.past_months import months_text, past_months, past_stats, trend_text
from ui.budget.budget_menu import ALL_BUDGETS, BudgetTitle, possessive
from ui.common.back_screen import BackScreen
from ui.common.layout import fill_text
from ui.common.stat_row import stat_row
from ui.history.carry_over_button import CarryOverButton
from ui.common.page_carousel import PageCarousel
from ui.history.spending_chart import CategoryChart, NameChart
from ui.history.week_row import WeekRow
from ui.transactions.entry_row import CATEGORY_TEXT_OPACITY
from ui.transactions.week_carousel import category_opacity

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

def month_summary_text(period):
    # The header's last line with a monthly max: what's left per day this month, or how the month went #
    if period["budget"] is None:
        return "Tap Budget to set a monthly max"
    if period["left"] < 0:
        return f"This month: ${-period['left']:.2f} over" if period["status"] == "current" else f"Over budget by ${-period['left']:.2f}"
    if period["status"] == "current":
        current = next(week for week in period["weeks"] if week["status"] == "current")
        days_left = (period["end"] - current["end"]).days + current["days_left"]
        days = f"{days_left} day" + ("" if days_left == 1 else "s")
        return f"This month: ${period['left'] / days_left:.2f}/day · {days} left"
    return "Under budget this month"

def with_name_colors(period, saved_names):
    # A copy of the period with each retailer, brand and payment method total in the color picked for it (None if it has none) #
    # They keep their colors in their lists, not on transactions; adding them here also #
    # makes a color change count as a change to the page, so its graphs get redrawn #
    colored = lambda kind, totals: [{**total, "color": name_color(saved_names[kind], total["name"])} for total in totals]
    return {
        **period,
        "retailers": colored("retailer", period["retailers"]),
        "brands": colored("brand", period["brands"]),
        "payment_methods": colored("payment_method", period["payment_methods"]),
    }

## ONE BUDGET PERIOD (HEADER + 4-5 WEEK ROWS + CHARTS + NEIGHBOR HINTS) ##

class PeriodPage(BoxLayout):
    # `all_budgets` is All Budgets: every budget's spending together, with no max to be under or over #
    # `category_opacity` is how solid the week rows draw their top category's name (0 hides it; set in Settings) #
    # `past` is how the months before this one went (see past_months.py), or None when there are none #
    def __init__(self, period, previous_period=None, next_period=None, on_week_tap=None, on_carry_over=None, mode="monthly",
                 all_budgets=False, category_opacity=CATEGORY_TEXT_OPACITY, past=None, **kwargs):
        super().__init__(orientation="vertical", **kwargs)
        self.period = period
        self.all_budgets = all_budgets
        self.past = past
        self.key = self.key_for(period, previous_period, next_period, mode, all_budgets, category_opacity, past)
        self.built = False
        self._build_args = (previous_period, next_period, on_week_tap, on_carry_over, mode, category_opacity)

    @staticmethod
    def key_for(period, previous_period, next_period, mode, all_budgets=False, category_opacity=CATEGORY_TEXT_OPACITY, past=None):
        # Everything the page shows; an equal key means a cached page is still right #
        # Saved data is never changed in place (each change makes a new list), so the key needs no copy of the period #
        bounds = lambda neighbor: (neighbor["start"], neighbor["end"]) if neighbor else None
        return (mode, all_budgets, period, bounds(previous_period), bounds(next_period), category_opacity, past)

    def build(self):
        # Pages are built when they're first about to be seen, since building every period's charts is slow #
        if self.built:
            return
        self.built = True
        period = self.period
        previous_period, next_period, on_week_tap, on_carry_over, mode, category_opacity = self._build_args

        # The weeks and category chart scroll when they don't all fit; the neighbor hints stay put below them #
        self.content = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(12), dp(14)], spacing=dp(10))
        self.content.bind(minimum_height=self.content.setter("height"))
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.scroll.add_widget(self.content)
        self.add_widget(self.scroll)

        weeks = period["weeks"]
        weekly_max = period["weekly_max"]
        spent = period["spent"]

        ## HEADER ##

        header = BoxLayout(orientation="vertical", size_hint_y=None, height=dp(76))

        self.title_label = self._make_header_label(format_period(period["start"], period["end"], mode, with_year=True), sp(18), bold=True)

        # A monthly max (monthly mode's other choice) replaces the weekly maxes #
        per_month = period.get("max_per") == "month"
        if per_month and period["budget"] is not None:
            self.total_label = self._make_header_label(f"{format_money(spent)} of {format_money(period['budget'])} this month", sp(14))
        elif weekly_max is None:
            self.total_label = self._make_header_label(f"{format_money(spent)} spent", sp(14))
        else:
            self.total_label = self._make_header_label(f"{format_money(spent)} of {format_money(period['budget'])} · ${weekly_max:.2f}/week", sp(14))

        # All Budgets has no max, so there's no last line (how the weeks went) to show #
        if self.all_budgets:
            summary = ""
        else:
            summary = month_summary_text(period) if per_month else summary_text(weeks, weekly_max)
        self.summary_label = self._make_header_label(summary, sp(14))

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

        if self.all_budgets:
            header.height -= dp(25)
        else:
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
            row = WeekRow(week, number, on_carry_over=on_carry_over, category_opacity=category_opacity)
            if on_week_tap is not None:
                row.bind(on_release=lambda inst, i=number - 1: on_week_tap(period, i))
            self.week_rows.append(row)
            self.content.add_widget(row)

        ## HOW THE MONTHS BEFORE THIS ONE WENT (NOTHING ON THE FIRST MONTH) ##

        self.past_section = None
        if self.past is not None:
            self.past_section = self._make_past_section(self.past)
            self.content.add_widget(self.past_section)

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

    def _make_past_section(self, past):
        # "Past 6 Months", then their average, trend and biggest category #
        section = BoxLayout(orientation="vertical", size_hint_y=None, padding=[dp(6), dp(8), dp(6), 0], spacing=dp(2))
        section.bind(minimum_height=section.setter("height"))
        months = months_text(past["months"])
        title = self._make_header_label(f"Past {months.title()}", sp(16), bold=True)
        title.size_hint_y, title.height = None, dp(28)
        section.add_widget(title)

        section.rows = [
            stat_row("Monthly average", format_money(past["average"])),
            stat_row("Trend", trend_text(past["trend"])),
        ]
        top = past["top_category"]
        if top is not None:
            section.rows.append(stat_row("Biggest category", f"{top['name'] or 'Uncategorized'} · {format_money(top['per_month'])}/mo"))
        for row in section.rows:
            section.add_widget(row)
        return section

    def _make_header_label(self, text, font_size, bold=False):
        label = Label(text=text, font_size=font_size, bold=bold, halign="center", valign="middle")
        fill_text(label)
        return label

    def _make_hint_label(self, text, halign):
        label = Label(text=text, font_size=sp(13), halign=halign, valign="middle", color=(1, 1, 1, 0.6))
        fill_text(label)
        return label

## HISTORY SCREEN (SWIPE RIGHT FOR OLDER PERIODS) ##

HISTORY_TITLE_MAX_WIDTH = dp(196)       # What's left beside "History" between the back button and the screen's edge #

class HistoryScreen(BackScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, title="", **kwargs)

        ## TITLE: "[BUDGET]'S HISTORY", WHERE "[BUDGET]'S" IS THE BUDGET MENU'S BUTTON ##
        # Picking a budget (or All Budgets) there switches to it here and on the main page #

        self.budget_btn = BudgetTitle(app, max_width=HISTORY_TITLE_MAX_WIDTH, size_hint=(None, None), height=dp(40))
        self.history_label = Label(text="History", font_size=sp(20), size_hint=(None, 1))
        self.history_label.bind(texture_size=lambda inst, val: setattr(inst, "width", val[0]))

        # Button and "History" centered together, whatever the budget's name #
        self.title_row = BoxLayout(
            orientation="horizontal",
            spacing=dp(6),
            size_hint=(None, None),
            height=dp(40),
            pos_hint={"center_x": 0.5, "center_y": 0.5}
        )
        button_box = BoxLayout(orientation="vertical", size_hint_x=None)
        button_box.add_widget(self.budget_btn)
        self.budget_btn.bind(width=button_box.setter("width"))
        button_box.width = self.budget_btn.width
        self.title_row.add_widget(button_box)
        self.title_row.add_widget(self.history_label)
        for widget in (self.budget_btn, self.history_label):
            widget.bind(width=self._fit_title_row)
        self.title_label.parent.add_widget(self.title_row)
        self._fit_title_row()
        self.update_title()

        ## PERIOD PAGES ##

        self.carousel = PageCarousel()
        self.layout.add_widget(self.carousel)

        # A swipe builds the page past the one it landed on, a frame later so the landing isn't held up #
        self._trigger_build_near = Clock.create_trigger(lambda dt: self.build_near(self.carousel.index))
        self.carousel.bind(index=lambda inst, index: self._trigger_build_near())

    def _fit_title_row(self, *args):
        self.title_row.width = self.budget_btn.width + self.title_row.spacing + self.history_label.width

    def update_title(self):
        showing_all = self.app.showing_all
        self.budget_btn.text = possessive(ALL_BUDGETS if showing_all else self.app.current_budget)

    def refresh(self, now=None, open_start=None):
        self.update_title()
        mode = self.app.budget_settings["mode"]
        all_budgets = self.app.showing_all
        saved_names = self.app.saved_names
        opacity = category_opacity(self.app)
        periods = [
            with_name_colors(period, saved_names)
            for period in self.app.history_periods(now or datetime.now())
        ]

        # Pages are kept between visits; only a period whose numbers changed (or whose neighbors did) gets a new page #
        cached = {page.period["start"]: page for page in self.carousel.slides}
        pages = []
        for i, period in enumerate(periods):
            previous_period = periods[i - 1] if i > 0 else None
            next_period = periods[i + 1] if i + 1 < len(periods) else None

            past = past_stats(past_months(periods, i))
            page = cached.get(period["start"])
            if page is None or page.key != PeriodPage.key_for(period, previous_period, next_period, mode, all_budgets, opacity, past):
                page = PeriodPage(
                    period,
                    previous_period=previous_period,
                    next_period=next_period,
                    on_week_tap=lambda tapped, week_index: self.app.open_week(tapped["start"], tapped["end"], week_index),
                    on_carry_over=self.app.set_carry_over,
                    mode=mode,
                    all_budgets=all_budgets,
                    category_opacity=opacity,
                    past=past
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
