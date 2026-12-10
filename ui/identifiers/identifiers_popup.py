from kivy.metrics import dp

from named_lists import NAME_KIND_PLURALS
from ui.buttons.rounded_button import RoundedButton
from ui.common.expanding_popup import ExpandingPopup, form_layout
from ui.identifiers.category_select_popup import CategorySelectPopup
from ui.identifiers.name_select_popup import NameSelectPopup
from ui.theme import BLACK

## PICKS WHICH OF THE USER'S OWN LISTS TO OPEN: CATEGORIES, RETAILERS, BRANDS OR PAYMENT METHODS ##

class IdentifiersPopup(ExpandingPopup):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app

        self.buttons = {"categories": self._make_button("Categories", lambda: CategorySelectPopup(self.app).open())}
        for kind, plural in NAME_KIND_PLURALS.items():
            self.buttons[f"{kind}s"] = self._make_button(plural, lambda k=kind: NameSelectPopup(self.app, k).open())

        self.fill("Identifiers", form_layout(*self.buttons.values()))

    def _make_button(self, text, open_menu):
        btn = RoundedButton(text=text, color=BLACK, size_hint_y=None, height=dp(50))
        btn.bind(on_release=lambda inst: self._choose(open_menu))
        return btn

    def _choose(self, open_menu):
        # Swaps this popup for the chosen list, so closing the list goes straight back to the main page #
        self.dismiss()
        open_menu()
