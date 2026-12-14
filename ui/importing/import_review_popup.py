from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, ObjectProperty, StringProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.recycleboxlayout import RecycleBoxLayout
from kivy.uix.recycleview import RecycleView
from kivy.uix.recycleview.views import RecycleDataViewBehavior

from core.budget_periods import format_money
from core.statement_import import SEEN
from ui.inputs.check_box import ThemedCheckBox
from ui.buttons.flat_button import wide_button
from ui.common.card_popup import CardPopup
from ui.common.expanding_popup import form_layout
from ui.common.layout import fill_text, wrap_text

ROW_HEIGHT = dp(50)
FADED = (1, 1, 1, 0.6)

## THE LIST'S ROWS ##
# Only the ones on screen are made, and they're filled in again as the list scrolls, so ticks are kept in its data #

def _line(**kwargs):
    return fill_text(Label(valign="middle", shorten=True, shorten_from="right", **kwargs))

class ImportRow(RecycleDataViewBehavior, ButtonBehavior, BoxLayout):
    # A tick, then the description over why it might not be wanted (if anything) and the date, and the amount #
    active = BooleanProperty(False)
    item = ObjectProperty(None, allownone=True)

    def __init__(self, **kwargs):
        super().__init__(spacing=dp(6), **kwargs)
        self.checkbox = ThemedCheckBox(size_hint_x=None, width=dp(32))
        self.description_label = _line(font_size=sp(14), halign="left")
        self.details_label = _line(font_size=sp(12), halign="left", color=FADED)
        self.amount_label = _line(font_size=sp(14), halign="right", size_hint_x=None, width=dp(82))

        lines = BoxLayout(orientation="vertical")
        lines.add_widget(self.description_label)
        lines.add_widget(self.details_label)
        for widget in (self.checkbox, lines, self.amount_label):
            self.add_widget(widget)

        self.checkbox.bind(active=self.setter("active"))
        self.bind(active=self.checkbox.setter("active"))

    def refresh_view_attrs(self, rv, index, data):
        # Let go of the last transaction first, or it would be given this one's tick #
        self.item = None
        row, note = data["row"], data["note"]
        day = f"{row['timestamp']:%b %d, %Y}"
        self.description_label.text = row["description"] or "No description"
        self.details_label.text = f"{note}  {day}" if note else day
        self.amount_label.text = format_money(row["amount"])
        self.active = data["active"]
        self.item = data

    def on_active(self, instance, active):
        if self.item is not None and self.item["active"] != active:
            self.item["active"] = active
            self.parent.recycleview.popup.show_count()

    def on_release(self):
        # A tap on the box itself is the checkbox's own; this is a tap anywhere else on the row #
        self.active = not self.active

class ProblemRow(Label):
    # A line of the file that couldn't be read #
    problem = StringProperty("")

    def __init__(self, **kwargs):
        super().__init__(font_size=sp(12), color=FADED, halign="left", valign="middle", **kwargs)
        fill_text(self)
        self.bind(problem=self.setter("text"))

## CHOOSING WHICH OF A STATEMENT'S TRANSACTIONS TO ADD ##
# Anything that might not be wanted (see check_rows) starts unticked and says why. Ones in an earlier file are at the #
# bottom, above the lines that couldn't be read, so one left out by mistake can still be added later #

class ImportReviewPopup(CardPopup):
    def __init__(self, rows, notes, problems, on_import, **kwargs):
        super().__init__(title="Review Import", size_hint=(0.94, 0.84), **kwargs)
        self.on_import = on_import

        items = [
            {"row_class": ImportRow.__name__, "row": row, "note": note, "active": note is None}
            for row, note in zip(rows, notes)
        ]
        self.items = sorted(items, key=lambda item: item["note"] == SEEN)

        before = notes.count(SEEN)
        counts = [f"{len(rows) - before} new"]
        counts += [f"{before} seen before"] if before else []
        counts += [f"{len(problems)} couldn't be read"] if problems else []
        self.counts_label = wrap_text(Label(text=", ".join(counts), font_size=sp(13), color=FADED, halign="center"))

        layout = RecycleBoxLayout(
            orientation="vertical", default_size=(None, ROW_HEIGHT), default_size_hint=(1, None), size_hint=(1, None)
        )
        layout.bind(minimum_height=layout.setter("height"))
        self.rv = RecycleView()
        self.rv.popup = self
        self.rv.add_widget(layout)
        self.rv.layout_manager = layout
        self.rv.key_viewclass = "row_class"
        self.rv.data = self.items + [{"row_class": ProblemRow.__name__, "problem": problem} for problem in problems]

        self.import_btn = wide_button("", self.save)
        self.import_btn.disabled_color = self.import_btn.color      # Kivy's own is too pale to read on the accent #
        self.show_count()
        self.content = form_layout(self.counts_label, self.rv, self.import_btn)

    def chosen(self):
        return [item["row"] for item in self.items if item["active"]]

    def show_count(self):
        count = len(self.chosen())
        self.import_btn.text = f"Import {count}"
        self.import_btn.disabled = count == 0
        self.import_btn.opacity = 1 if count else 0.5

    def save(self):
        self.dismiss()
        self.on_import(self.chosen())
