from datetime import datetime, timedelta

from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp, sp

from core.budgets import name_problem, settings_for
from core.named_lists import find_entry
from core.storage import DEFAULT_BUDGET_SETTINGS
from ui.buttons.flat_button import wide_button
from ui.common.expanding_popup import POPUP_CHROME, ExpandingPopup, form_layout
from ui.common.layout import fill_text
from ui.identifiers.category_edit_popup import ColorChooser
from ui.inputs.text_box import TextBox
from core.budget_periods import (
    format_range,
    next_period_start,
    period_bounds,
    period_start,
    period_weeks,
    week_start,
    weekly_max_for,
    with_period_changes,
)
from ui.inputs.choice_row import ChoiceRow
from ui.inputs.number_input import NumberInput

MODE_LABELS = {"monthly": "Monthly", "weekly": "Weekly"}
WEEKDAY_LABELS = {0: "Mon", 1: "Tue", 2: "Wed", 3: "Thu", 4: "Fri", 5: "Sat", 6: "Sun"}
MAX_PER_LABELS = {"week": "Week", "month": "Month"}
START_ON_LABELS = {"day": "Day of Month", "weekday": "Weekday"}
SAVE_HEIGHT = dp(44)
NOT_GIVEN = object()        # The monthly max isn't being used, so update_budget keeps it as it was #
MAX_SCREEN_SHARE = 0.9      # Past this the form scrolls, with Save staying put under it #

def amount_text(amount):
    return f"{amount:.2f}" if amount is not None else ""

## EVERYTHING ABOUT ONE BUDGET: ITS NAME, COLOR, PERIOD AND MAXES ##
# Opened from the budget list to add a budget (`new`, starting with `initial_name`) or to change one (`budget`); #
# without either, it's the budget being shown. The form scrolls when it's taller than the screen #
# `on_saved(name)` is told the name it was saved under #

class BudgetPopup(ExpandingPopup):
    def __init__(self, app, budget=None, new=False, initial_name="", on_saved=None, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.new = new
        self.on_saved = on_saved
        self.budget = None if new else (budget or self.app.current_budget)

        existing = None if new else find_entry(self.app.budgets, self.budget)
        self.saved_color = existing.get("color") if existing else None
        settings = dict(DEFAULT_BUDGET_SETTINGS) if new else settings_for(self.app.budgets, self.budget)
        self.settings = settings
        current_start = period_bounds(datetime.now(), settings)[0]
        self.saved_weekly_max = weekly_max_for(current_start, settings["weekly_max_history"])
        self.saved_long_week_max = weekly_max_for(current_start, settings["long_week_max_history"])
        saved_monthly_max = weekly_max_for(current_start, settings["monthly_max_history"])

        ## NAME AND COLOR (THE SAME CHOICES AS A RETAILER'S OR BRAND'S, WITH THE COLOR OPTIONAL) ##

        self.name_input = TextBox(
            text=initial_name if new else self.budget,
            hint_text="Budget name",
            multiline=False,
            size_hint_y=None,
            height=dp(40)
        )
        self.colors = ColorChooser(app, color=self.saved_color, color_optional=True)

        # Monthly splits each month (from the start day) into 4 weeks; weekly keeps every week 7 days #
        self.mode_choice = ChoiceRow(MODE_LABELS, value=settings["mode"], size_hint_y=None, height=dp(40))

        self.max_input_box = NumberInput(
            text=amount_text(self.saved_weekly_max),
            hint_text="Weekly Max (blank = no limit)",
            size_hint_y=None,
            height=dp(40)
        )

        self.start_day_input_box = NumberInput(
            decimal=False,
            text=str(settings["start_day"]),
            hint_text="Budget Start Day (1-31)",
            size_hint_y=None,
            height=dp(40)
        )

        # Monthly mode's last week runs 7-10 days, so it can have a bigger max #
        self.long_week_input_box = NumberInput(
            text=amount_text(self.saved_long_week_max),
            hint_text="Long Week Max (blank = weekly max)",
            size_hint_y=None,
            height=dp(40)
        )

        # Monthly mode can instead have one max for the whole month, in place of the weekly maxes #
        self.max_per_choice = ChoiceRow(MAX_PER_LABELS, value=settings["max_per"])
        self.max_per_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self.max_per_row.add_widget(Label(text="Max per", size_hint_x=None, width=dp(64)))
        self.max_per_row.add_widget(self.max_per_choice)

        self.monthly_max_input_box = NumberInput(
            text=amount_text(saved_monthly_max),
            hint_text="Monthly Max (blank = no limit)",
            size_hint_y=None,
            height=dp(40)
        )

        self.weekday_choice = ChoiceRow(WEEKDAY_LABELS, value=settings["start_weekday"], font_size=sp(13), size_hint_y=None, height=dp(40))

        # Monthly mode can start on a weekday instead of a day of the month, to line its weeks up with weekly budgets'; #
        # every month is then 4 weeks #
        self.start_on_choice = ChoiceRow(START_ON_LABELS, value=settings["start_on"])
        self.start_on_row = BoxLayout(size_hint_y=None, height=dp(40), spacing=dp(6))
        self.start_on_row.add_widget(Label(text="Starts on", size_hint_x=None, width=dp(64)))
        self.start_on_row.add_widget(self.start_on_choice)

        # Only the settings for the chosen mode are shown #
        self.start_label = self._make_label("")
        self.weekly_max_label = self._make_label("Weekly Max ($)")
        self.monthly_max_label = self._make_label("Monthly Max ($)")
        self.long_week_label = self._make_label("Long Week Max ($)")
        self.mode_section = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None)

        # Live preview of the period the start day produces; the end date is derived, not entered #
        self.period_label = fill_text(Label(halign="center", valign="middle", size_hint_y=None, height=dp(44)))
        self.start_day_input_box.bind(text=lambda inst, val: self.update_period_preview())
        self.weekday_choice.bind(value=lambda inst, val: self.update_period_preview())
        self.mode_choice.bind(value=lambda inst, val: self.show_mode())
        self.max_per_choice.bind(value=lambda inst, val: self.show_mode())
        self.start_on_choice.bind(value=lambda inst, val: self.show_mode())

        self.save_btn = wide_button("Save", self.save_budget, height=SAVE_HEIGHT)

        # Everything but Save scrolls #
        self.form = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None)
        self.form.bind(minimum_height=self.form.setter("height"))
        for widget in (self.name_input, self.colors, self._make_label("Budget Period"), self.mode_choice,
                       self.mode_section, self.period_label):
            self.form.add_widget(widget)
        self.scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.scroll.add_widget(self.form)

        self.layout = form_layout(self.scroll, self.save_btn)
        self.title = "New Budget" if new else "Edit Budget"
        self.content = self.layout
        self.size_hint_x = 0.85
        self.form.bind(height=self._fit)
        Window.bind(height=self._fit)
        self.bind(on_dismiss=lambda inst: Window.unbind(height=self._fit))
        self.show_mode()

    def _make_label(self, text):
        return Label(text=text, size_hint_y=None, height=dp(20))

    def show_mode(self):
        if self.mode_choice.value == "weekly":
            self.start_label.text = "Weeks Start On"
            widgets = [self.weekly_max_label, self.max_input_box, self.start_label, self.weekday_choice]
        else:
            # 4-week months have no long week #
            if self.four_weeks:
                self.start_label.text = "Weeks Start On"
                start = [self.start_on_row, self.start_label, self.weekday_choice]
            else:
                self.start_label.text = "Budget Starts On Day"
                start = [self.start_on_row, self.start_label, self.start_day_input_box]
            if self.per_month:
                widgets = [self.max_per_row, self.monthly_max_label, self.monthly_max_input_box, *start]
            else:
                widgets = [self.max_per_row, self.weekly_max_label, self.max_input_box, *start]
                if not self.four_weeks:
                    widgets += [self.long_week_label, self.long_week_input_box]

        self.mode_section.clear_widgets()
        for widget in widgets:
            self.mode_section.add_widget(widget)

        self.mode_section.height = sum(widget.height for widget in widgets) + self.mode_section.spacing * (len(widgets) - 1)
        self.form.do_layout()
        self._fit()
        self.update_period_preview()

    def _fit(self, *args):
        # As tall as the form needs, up to most of the screen; past that the form scrolls #
        title_label = self._container.parent.children[-1]
        chrome = 2 * dp(10) + self.layout.spacing + SAVE_HEIGHT + title_label.height + POPUP_CHROME
        self.height = min(self.form.height + chrome, Window.height * MAX_SCREEN_SHARE)

    @property
    def per_month(self):
        return self.mode_choice.value == "monthly" and self.max_per_choice.value == "month"

    @property
    def four_weeks(self):
        return self.mode_choice.value == "monthly" and self.start_on_choice.value == "weekday"

    def _parse_start_day(self):
        try:
            start_day = int(self.start_day_input_box.text.strip())
        except ValueError:
            return None
        return start_day if 1 <= start_day <= 31 else None

    def _parse_amount(self, box):
        # Blank means none; returns False when the text isn't an amount above $0 #
        text = box.text.strip()
        if not text:
            return None
        try:
            amount = float(text)
        except ValueError:
            return False
        return amount if amount > 0 else False

    def update_period_preview(self):
        now = datetime.now()
        if self.mode_choice.value == "weekly":
            start = week_start(now, self.weekday_choice.value)
            self.period_label.text = f"This week:\n{format_range(start, start + timedelta(weeks=1))}"
            return

        # The months saving would give (see with_period_changes) #
        if self.four_weeks:
            changes = {"mode": "monthly", "start_on": "weekday", "start_weekday": self.weekday_choice.value}
            start, end = period_bounds(now, with_period_changes(self.settings, changes, now))
            self.period_label.text = f"Current period: {format_range(start, end)}\n4 weeks, 28 days"
            return

        start_day = self._parse_start_day()
        if start_day is None:
            self.period_label.text = "Start day must be 1-31"
            return

        start = period_start(now, start_day)
        end = next_period_start(start, start_day)
        long_start, long_end = period_weeks(start, end)[-1]
        days = (long_end - long_start).days
        long_text = f"Long week: {format_range(long_start, long_end)} ({days} days)" if days > 7 else "No long week this period"
        if self.per_month:
            # There's no long week max to set, so how many weeks the month has is shown instead #
            long_text = f"{len(period_weeks(start, end))} weeks, {(end - start).days} days"
        self.period_label.text = f"Current period: {format_range(start, end)}\n{long_text}"

    ## SAVING ##

    def save_budget(self):
        # Checks everything first, so nothing is saved if any of it can't be #
        name = self.name_input.text.strip()
        problem = name_problem(self.app.budgets, name) if self.new else ("Please enter a budget name." if not name else None)
        if problem:
            self.app.show_error(problem)
            return

        parsed = self._parse_settings()
        if parsed is None:
            return
        changes, weekly_max, long_week_max, monthly_max = parsed
        everything = {"changes": changes, "weekly_max": weekly_max, "long_week_max": long_week_max}
        if monthly_max is not NOT_GIVEN:
            everything["monthly_max"] = monthly_max

        # Everything is saved in one go. A budget being changed gets its settings first, then its new name or color; #
        # renaming onto another budget's name merges the two as in the other lists, and the budget renamed onto keeps #
        # its own settings #
        color = self.colors.picked
        if self.new:
            self.app.create_budget(name, color, show=False, changes=everything)
        elif name != self.budget or color != self.saved_color:
            name = self.app.edit_budget(self.budget, name, color, changes=everything)
        else:
            self.app.update_budget(budget=self.budget, **everything)

        self.dismiss()
        if self.on_saved is not None:
            self.on_saved(name)

    def _parse_settings(self):
        # (changes, weekly max, long week max, monthly max) for update_budget, or None after showing what's wrong #
        # The start day and long week max are only shown for monthly mode starting on a day of the month #
        by_day = self.mode_choice.value == "monthly" and not self.four_weeks

        # Settings hidden for the other mode keep their saved value if they don't parse #
        start_day = self._parse_start_day()
        if start_day is None:
            if by_day:
                self.app.show_error("Start day must be\nbetween 1 and 31.")
                return None
            start_day = self.settings["start_day"]

        changes = {
            "mode": self.mode_choice.value,
            "start_day": start_day,
            "start_weekday": self.weekday_choice.value,
            "start_on": self.start_on_choice.value,
            "max_per": self.max_per_choice.value
        }

        # With a monthly max the weekly maxes are hidden, and kept as they were for switching back #
        if self.per_month:
            monthly_max = self._parse_amount(self.monthly_max_input_box)  # Blank means no limit #
            if monthly_max is False:
                self.app.show_error("Please enter a monthly\nmax above $0.")
                return None
            return changes, self.saved_weekly_max, self.saved_long_week_max, monthly_max

        weekly_max = self._parse_amount(self.max_input_box)  # Blank means no limit #
        if weekly_max is False:
            self.app.show_error("Please enter a weekly\nmax above $0.")
            return None

        long_week_max = self._parse_amount(self.long_week_input_box)  # Blank means the weekly max #
        if long_week_max is False:
            if by_day:
                self.app.show_error("Please enter a long week\nmax above $0.")
                return None
            long_week_max = self.saved_long_week_max

        return changes, weekly_max, long_week_max, NOT_GIVEN
