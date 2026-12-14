from datetime import datetime

from kivy.clock import Clock
from kivy.effects.scroll import ScrollEffect
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.metrics import dp, sp

from core.budget_periods import format_range, period_bounds
from core.storage import CATEGORY_OPACITY_RANGE, settings_for_all_budgets
from ui import theme
from ui.budget.budget_popup import WEEKDAY_LABELS
from ui.buttons.rounded_button import RoundedButton
from ui.common.back_screen import BackScreen
from ui.common.layout import fill_text, wrap_text
from ui.inputs.check_row import CheckRow
from ui.inputs.choice_row import ChoiceRow
from ui.inputs.themed_slider import ThemedSlider
from ui.theme import SCHEME_NAMES, WHITE, faded, named_scheme
from ui.transactions.entry_row import ROW_HEIGHT, EntryRow

LIST_BY_OPTIONS = {"week": "Week by Week", "month": "Whole Month"}
ALL_BUDGETS_START_OPTIONS = {"day": "1st of the Month", "weekday": "Weekday"}
SIDE_PADDING = dp(16)
SECTION_GAP = dp(22)
HEADER_COLOR = (1, 1, 1, 0.55)
HINT_COLOR = (1, 1, 1, 0.65)
SWATCH_COLUMNS = 3
SWATCH_HEIGHT = dp(46)
SWATCH_SPACING = dp(8)
PICKED_BORDER = dp(2.6)
SAVE_DELAY = 0.3            # Seconds after the slider stops before it's saved, so a drag isn't saved every step #

# A made-up transaction for the preview row #
PREVIEW_ROW = {
    "category_text": "Groceries",
    "amount_text": "$42.18",
    "note_text": "Weekly shop",
    "retailer_text": "from Corner Market",
    "payment_method_text": "Debit",
    "timestamp_text": datetime(2026, 1, 9, 17, 30).strftime("%b %d, %I:%M %p"),
    "category_color": [0.98, 0.75, 0.35, 1],
}

## SMALL PIECES ##

def section_header(text):
    # Small faded capitals above a group of settings, like the menus' #
    header = Label(text=text, font_size=sp(12), bold=True, color=HEADER_COLOR, halign="left", valign="bottom",
                   size_hint_y=None, height=dp(20) + SECTION_GAP)
    return fill_text(header)

def setting_label(text, halign="left"):
    label = Label(text=text, font_size=sp(15), halign=halign, valign="middle", size_hint_y=None, height=dp(30))
    return fill_text(label)

def hint(text):
    return wrap_text(Label(text=text, font_size=sp(12), color=HINT_COLOR, halign="left"))

class PreviewRow(EntryRow):
    # A transaction row showing how the category name looks; tapping it does nothing #
    def on_release(self):
        pass

class SchemeSwatch(RoundedButton):
    # A scheme's top bar color with its name in its accent; the one in use has a white outline #
    def __init__(self, name, on_pick, **kwargs):
        colors = named_scheme(name)
        super().__init__(
            text=name,
            bold=True,
            font_size=sp(14),
            fill_color=colors["bar"],
            color=colors["accent"],
            size_hint_y=None,
            height=SWATCH_HEIGHT,
            **kwargs
        )
        self.name = name
        self.bar_border = colors["bar_border"]
        self.bind(on_release=lambda inst: on_pick(self.name))
        self.set_picked(False)

    def set_picked(self, picked):
        self.picked = picked
        self.border_color = WHITE if picked else self.bar_border
        self.border_width = PICKED_BORDER if picked else dp(1.2)

## SETTINGS SCREEN (THE APP MENU'S SETTINGS; SCROLLS UP AND DOWN) ##
# Every change is saved and shown straight away (see change_app_settings in main.py) #

class SettingsScreen(BackScreen):
    def __init__(self, app, **kwargs):
        super().__init__(app, title="Settings", **kwargs)

        self.content = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6),
                                 padding=[SIDE_PADDING, 0, SIDE_PADDING, dp(30)])
        self.content.bind(minimum_height=self.content.setter("height"))

        ## TRANSACTIONS ##

        self.content.add_widget(section_header("TRANSACTIONS"))
        self.content.add_widget(setting_label("Show transactions"))
        self.list_by = ChoiceRow(LIST_BY_OPTIONS, size_hint_y=None, height=dp(40))
        self.list_by.bind(value=lambda inst, value: self._change(list_by=value))
        self.content.add_widget(self.list_by)
        self.list_by_hint = hint("")
        self.content.add_widget(self.list_by_hint)

        self.category_text = CheckRow("Show category names on rows")
        self.category_text.bind(active=lambda inst, value: self._change(category_text=value))
        self.content.add_widget(self.category_text)

        opacity_row = BoxLayout(size_hint_y=None, height=dp(30))
        self.opacity_title = setting_label("Category name opacity")
        self.opacity_value = setting_label("", halign="right")
        self.opacity_value.size_hint_x = 0.3
        opacity_row.add_widget(self.opacity_title)
        opacity_row.add_widget(self.opacity_value)
        self.content.add_widget(opacity_row)

        low, high = CATEGORY_OPACITY_RANGE
        self.opacity_slider = ThemedSlider(min=low, max=high, step=0.01,
                                           size_hint_y=None, height=dp(36))
        self.opacity_slider.bind(value=self._slid)
        self.content.add_widget(self.opacity_slider)
        self._save_opacity = Clock.create_trigger(self._commit_opacity, SAVE_DELAY)

        # Filled in once it's made, since a row only shows what changes after (like a list's rows) #
        self.preview = PreviewRow(size_hint_x=1)
        for key, value in PREVIEW_ROW.items():
            setattr(self.preview, key, value)
        self.content.add_widget(BoxLayout(size_hint_y=None, height=dp(4)))
        self.content.add_widget(self.preview)

        ## ALL BUDGETS ##

        # Calendar months, or 4-week months starting on a weekday to line up with weekly budgets' weeks #
        self.content.add_widget(section_header("ALL BUDGETS"))
        self.content.add_widget(setting_label("Months start on"))
        self.all_start_on = ChoiceRow(ALL_BUDGETS_START_OPTIONS, size_hint_y=None, height=dp(40))
        self.all_start_on.bind(value=lambda inst, value: self._change(all_budgets_start_on=value))
        self.content.add_widget(self.all_start_on)

        # Put in under the row above only while it's on Weekday #
        self.all_weekday = ChoiceRow(WEEKDAY_LABELS, font_size=sp(13), size_hint_y=None, height=dp(40))
        self.all_weekday.bind(value=lambda inst, value: self._change(all_budgets_start_weekday=value))
        self.all_budgets_hint = hint("")
        self.content.add_widget(self.all_budgets_hint)

        ## COLORS ##

        self.content.add_widget(section_header("COLORS"))
        self.match_budget = CheckRow("Match the budget's color")
        self.match_budget.bind(active=lambda inst, value: self._change(match_budget=value))
        self.content.add_widget(self.match_budget)
        self.content.add_widget(hint(
            "The app takes its colors from the budget being shown. All Budgets, and budgets without a color, "
            "use the color scheme below."
        ))

        self.content.add_widget(setting_label("Color scheme"))
        rows = -(-len(SCHEME_NAMES) // SWATCH_COLUMNS)
        grid = GridLayout(cols=SWATCH_COLUMNS, spacing=SWATCH_SPACING, size_hint_y=None,
                          height=rows * SWATCH_HEIGHT + (rows - 1) * SWATCH_SPACING)
        self.swatches = [SchemeSwatch(name, on_pick=lambda name: self._change(color_scheme=name)) for name in SCHEME_NAMES]
        for swatch in self.swatches:
            grid.add_widget(swatch)
        self.content.add_widget(grid)

        # Stops at its ends instead of bouncing past them #
        self.scroll = ScrollView(do_scroll_x=False, effect_cls=ScrollEffect, bar_width=dp(3))
        self.scroll.add_widget(self.content)
        self.layout.add_widget(self.scroll)

        self.refreshing = False
        self.refresh()

    def _change(self, **changes):
        # Ignores the widgets being set to the saved settings by refresh #
        # A slider move still waiting to be saved goes in with it; otherwise the refresh after this change would set #
        # the slider back to the saved value before it's saved #
        if self.refreshing:
            return
        if self._save_opacity.is_triggered:
            self._save_opacity.cancel()
            changes = {"category_opacity": round(self.opacity_slider.value, 2), **changes}
        self.app.change_app_settings(**changes)

    def _slid(self, slider, value):
        self.opacity_value.text = f"{round(value * 100)}%"
        self.preview.category_opacity = value if self.category_text.active else 0
        if not self.refreshing:
            self._save_opacity()

    def _commit_opacity(self, *args):
        self._change(category_opacity=round(self.opacity_slider.value, 2))

    def refresh(self):
        # Shows the saved settings (and the colors in use) #
        settings = self.app.app_settings
        self.refreshing = True
        self.list_by.value = settings["list_by"]
        self.list_by.update_buttons()       # In case only the color scheme changed #
        self.list_by_hint.text = (
            "Every transaction from this month in one list." if settings["list_by"] == "month"
            else "Swipe sideways between this month's weeks."
        )
        self._show_all_budgets(settings)
        self.category_text.active = settings["category_text"]
        self.opacity_slider.value = settings["category_opacity"]
        self.opacity_slider.disabled = not settings["category_text"]
        for widget in (self.opacity_title, self.opacity_value, self.opacity_slider):
            widget.opacity = 1 if settings["category_text"] else 0.4
        self.preview.category_opacity = settings["category_opacity"] if settings["category_text"] else 0
        self.match_budget.active = settings["match_budget"]
        for swatch in self.swatches:
            swatch.set_picked(swatch.name == settings["color_scheme"])
        self.scroll.bar_color = faded(theme.color("accent"), 0.7)
        self.scroll.bar_inactive_color = faded(theme.color("accent"), 0.25)
        self._slid(self.opacity_slider, self.opacity_slider.value)
        self.refreshing = False

    def _show_all_budgets(self, settings):
        four_weeks = settings["all_budgets_start_on"] == "weekday"
        self.all_start_on.value = settings["all_budgets_start_on"]
        self.all_weekday.value = settings["all_budgets_start_weekday"]
        for row in (self.all_start_on, self.all_weekday):
            row.update_buttons()        # In case only the color scheme changed #

        if four_weeks and self.all_weekday.parent is None:
            self.content.add_widget(self.all_weekday, index=self.content.children.index(self.all_start_on))
        elif not four_weeks and self.all_weekday.parent is not None:
            self.content.remove_widget(self.all_weekday)

        start, end = period_bounds(datetime.now(), settings_for_all_budgets(settings))
        self.all_budgets_hint.text = (
            f"Every month is 4 weeks, so its weeks line up with weekly budgets'. This month: {format_range(start, end)}."
            if four_weeks else "Each month runs from the 1st to its last day."
        )

    def go_back(self):
        self.app.show_main()
