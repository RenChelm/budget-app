from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.metrics import dp
from kivy.properties import ObjectProperty

from ui.buttons.flat_button import flat_button, show_color, wide_button
from ui.buttons.rounded_button import RoundedButton
from ui.common.card_popup import CardPopup
from ui.common.expanding_popup import form_layout
from ui.common.layout import fill_text, shorten_text
from ui.inputs.text_box import TextBox
from ui.theme import BLUE, RED

ROW_HEIGHT = dp(40)

## THE LIST'S ROWS ##
# Only the rows on screen are made. They're filled in again as the list scrolls or changes, and Kivy keeps spare ones #
# for the next list, so a row only knows its entry and looks up the popup it's in when it's tapped #

def _popup_of(row):
    return row.parent.recycleview.popup

class PlainRow(RoundedButton):
    # Just the name on its color, for entries that can't be changed #
    entry = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        shorten_text(self)

    def on_entry(self, instance, entry):
        self.text = entry["name"]
        show_color(self, entry["color"])

    def on_release(self):
        _popup_of(self).tap(self.entry)

class EditableRow(BoxLayout):
    # The name on its color, then X and Edit #
    entry = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(spacing=dp(4), **kwargs)
        self.name_btn = shorten_text(flat_button("", None, lambda: _popup_of(self).tap(self.entry)))
        self.delete_btn = flat_button("X", RED, lambda: _popup_of(self).delete(self.entry), size_hint_x=None, width=dp(36))
        self.edit_btn = flat_button("Edit", BLUE, lambda: _popup_of(self).edit(self.entry), size_hint_x=None, width=dp(50))
        for btn in (self.name_btn, self.delete_btn, self.edit_btn):
            self.add_widget(btn)

    def on_entry(self, instance, entry):
        self.name_btn.text = entry["name"]
        show_color(self.name_btn, entry["color"])

class HintRow(Label):
    # Dimmed note in place of the list when there's nothing to show #
    def __init__(self, **kwargs):
        super().__init__(halign="center", valign="middle", color=(1, 1, 1, 0.6), **kwargs)
        fill_text(self)

## SEARCHABLE LIST TO PICK FROM, ADD TO, EDIT OR REMOVE FROM ##
# Shared by categories, retailers, brands, payment methods and budgets: a search bar at the top (so the keyboard never #
# covers it or the closest matches), and New at the bottom, in the same spot in every list #
# Subclasses have rows(query), giving a (row class, entry) for each row, and what tapping does: tap(entry), #
# delete(entry), edit(entry) and _open_add_popup() #

class SearchListPopup(CardPopup):
    def __init__(self, app, label, plural, picking, can_clear=False, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.label = label
        self.picking = picking          # Otherwise it only manages the list #

        # Only filters the list; new entries are added with the New button #
        self.search_input = TextBox(
            hint_text=f"Search {plural.lower()}", multiline=False, size_hint_y=None, height=ROW_HEIGHT
        )
        self.search_input.bind(text=lambda inst, val: self._search())

        # Every row is the same height, so the list never has to measure them #
        rows_layout = RecycleBoxLayout(
            orientation="vertical",
            padding=dp(10),
            spacing=dp(10),
            default_size=(None, ROW_HEIGHT),
            default_size_hint=(1, None),
            size_hint=(1, None)
        )
        rows_layout.bind(minimum_height=rows_layout.setter("height"))
        self.rv = RecycleView()
        self.rv.popup = self
        self.rv.add_widget(rows_layout)
        self.rv.layout_manager = rows_layout
        self.rv.key_viewclass = "row_class"

        self.clear_btn = None
        if picking and can_clear:
            self.clear_btn = wide_button(f"No {label}", lambda: self._select(None), color=None, height=ROW_HEIGHT)
        self.new_btn = wide_button(f"New {label}", lambda: self._open_add_popup(), height=ROW_HEIGHT)

        self._populate_list()

        self.title = f"Select {label}" if picking else f"Manage {plural}"
        self.content = form_layout(self.search_input, self.rv, self.clear_btn, self.new_btn)
        self.size_hint = (0.8, 0.84)

    def _search(self):
        # From the top, so the first matches show even if the list was scrolled down #
        self._populate_list()
        self.rv.scroll_y = 1

    def _populate_list(self):
        query = self.search_input.text.strip()
        # Kivy looks each row's class up by its name #
        rows = [{"row_class": row_class.__name__, "entry": entry} for row_class, entry in self.rows(query)]
        if not rows and query:
            rows = [{"row_class": HintRow.__name__, "text": "No matches"}]
        self.rv.data = rows

    def _show_whole_list(self):
        # Clearing a search fills the list by itself #
        if self.search_input.text:
            self.search_input.text = ""
        else:
            self._populate_list()
