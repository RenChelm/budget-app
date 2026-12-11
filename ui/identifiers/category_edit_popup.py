from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.metrics import dp

from ui.buttons.rounded_button import RoundedButton
from ui.buttons.flat_button import show_color, wide_button
from ui.identifiers.color_wheel_popup import ColorWheelPopup
from ui.common.expanding_popup import ExpandingPopup, form_layout
from ui.inputs.text_box import TextBox

PALETTE = [
    (0.9, 0.3, 0.3, 1),   # Red
    (1.0, 0.6, 0.2, 1),   # Orange
    (0.9, 0.8, 0.2, 1),   # Yellow
    (0.3, 0.8, 0.4, 1),   # Green
    (0.3, 0.7, 0.5, 1),   # Teal
    (0.3, 0.6, 0.9, 1),   # Sky Blue
    (0.3, 0.5, 0.8, 1),   # Blue
    (0.6, 0.4, 0.9, 1),   # Purple
    (0.9, 0.4, 0.7, 1),   # Pink
    (0.7, 0.5, 0.3, 1),   # Brown
    (0.6, 0.6, 0.6, 1),   # Gray
    (0.4, 0.6, 0.45, 1),  # Muted Green
]

SWATCH_COLUMNS = 4
SWATCH_HEIGHT = dp(50)
SWATCH_SPACING = dp(4)
MAX_SAVED_ROWS = 2          # Past this, the saved colors scroll so the popup stays on screen

def _normalize(color):
    return tuple(round(c, 2) for c in color[:4])

def _grid_height(count):
    rows = (count + SWATCH_COLUMNS - 1) // SWATCH_COLUMNS
    return SWATCH_HEIGHT * rows + SWATCH_SPACING * max(rows - 1, 0)

## COLOR CHOICES: THE DEFAULTS, COLORS SAVED FROM THE WHEEL, AND CUSTOM COLOR ##
# Shared by the category/retailer/brand/payment method popup below and the budget popup #

class ColorChooser(BoxLayout):
    def __init__(self, app, color=None, color_optional=False, **kwargs):
        super().__init__(orientation="vertical", spacing=dp(8), size_hint_y=None, **kwargs)
        self.bind(minimum_height=self.setter("height"))
        self.app = app

        # A color picked from the wheel isn't in the palette, so it's kept as is rather than swapped for a default #
        # Retailers, brands, payment methods and budgets don't need a color, so nothing starts picked for them #
        if color:
            self.selected_color = self.known_color(color) or tuple(color)
        else:
            self.selected_color = None if color_optional else PALETTE[5]

        self.add_widget(Label(text="Select Color:", size_hint_y=None, height=dp(24)))

        self.swatch_buttons = {}
        color_grid = GridLayout(cols=SWATCH_COLUMNS, size_hint_y=None, height=_grid_height(len(PALETTE)), spacing=SWATCH_SPACING)
        for c in PALETTE:
            color_grid.add_widget(self._swatch(c))
        self.add_widget(color_grid)

        # Colors saved from the wheel, newest first, beneath the defaults; only added once there's one #
        self.saved_grid = GridLayout(cols=SWATCH_COLUMNS, size_hint_y=None, spacing=SWATCH_SPACING)
        self.saved_scroll = ScrollView(size_hint_y=None, do_scroll_x=False)
        self.saved_scroll.add_widget(self.saved_grid)

        self.custom_color_btn = wide_button("Custom Color", self.open_color_wheel, color=None, height=dp(40))
        self.add_widget(self.custom_color_btn)

        self.show_saved_colors()
        self.update_swatch_indicator()

    @property
    def saved_colors(self):
        return self.app.saved_colors

    def known_color(self, color):
        # The palette or saved color matching `color`, or None #
        key = _normalize(color)
        return next((c for c in PALETTE + [tuple(c) for c in self.saved_colors] if _normalize(c) == key), None)

    def _swatch(self, color):
        btn = show_color(RoundedButton(size_hint_y=None, height=SWATCH_HEIGHT, font_size=dp(18)), color)
        btn.bind(on_release=lambda inst, c=color: self.select_color(c))
        self.swatch_buttons[color] = btn
        return btn

    def show_saved_colors(self):
        self.swatch_buttons = {c: b for c, b in self.swatch_buttons.items() if b.parent is not self.saved_grid}
        self.saved_grid.clear_widgets()

        colors = [tuple(c) for c in self.saved_colors]
        for color in colors:
            self.saved_grid.add_widget(self._swatch(color))

        # Empty spots fill out the last row; with fewer swatches than columns the grid would stretch them wide #
        for _ in range(-len(colors) % SWATCH_COLUMNS):
            self.saved_grid.add_widget(Widget(size_hint_y=None, height=SWATCH_HEIGHT))
        self.saved_grid.height = _grid_height(len(colors))
        self.saved_scroll.height = min(self.saved_grid.height, _grid_height(MAX_SAVED_ROWS * SWATCH_COLUMNS))

        # Sits right under the defaults, above Custom Color #
        if colors and self.saved_scroll.parent is None:
            self.add_widget(self.saved_scroll, index=1)

    def open_color_wheel(self):
        ColorWheelPopup(self.selected_color or PALETTE[5], on_save=self.on_color_wheel_save).open()

    def on_color_wheel_save(self, color):
        # A color that's already a swatch is just picked; a new one is saved for everything to use #
        known = self.known_color(color)
        if known is None:
            self.app.save_colors([list(color)] + self.saved_colors)
            self.show_saved_colors()
            known = tuple(color)
        self.select_color(known)

    def select_color(self, color):
        self.selected_color = color
        self.update_swatch_indicator()

    def update_swatch_indicator(self):
        sel = _normalize(self.selected_color) if self.selected_color else None
        for color, btn in self.swatch_buttons.items():
            btn.text = "X" if _normalize(color) == sel else ""

    @property
    def picked(self):
        # The color to save: a plain list, or None when none was picked #
        return list(self.selected_color) if self.selected_color else None

## NAME AND COLOR FOR A CATEGORY, OR A RETAILER/PLATFORM, BRAND/CREATOR OR PAYMENT METHOD (`label`) ##

class CategoryEditPopup(ExpandingPopup):
    def __init__(self, app, on_save, existing_category=None, initial_name="", label="Category", color_optional=False, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.on_save_callback = on_save
        self.existing_category = existing_category

        self.name_input = TextBox(
            text=existing_category["name"] if existing_category else initial_name,
            multiline=False,
            size_hint_y=None,
            height=dp(40),
            hint_text=f"{label} name"
        )
        self.colors = ColorChooser(
            app, color=existing_category["color"] if existing_category else None, color_optional=color_optional
        )

        self.fill(
            f"Edit {label}" if existing_category else f"Add {label}",
            form_layout(self.name_input, self.colors, wide_button("Save", self._save), spacing=dp(8)),
            width=0.85
        )

    def _save(self):
        name = self.name_input.text.strip()
        if not name:
            return

        self.on_save_callback({"name": name, "color": self.colors.picked}, self.existing_category)
        self.dismiss()
