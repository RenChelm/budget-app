from kivy.metrics import dp

from ui.buttons.flat_button import wide_button
from ui.common.expanding_popup import ExpandingPopup, form_layout

## THE STATISTICS BUTTON'S POPUP: SPENDING HISTORY OR PREDICTED SPENDING ##
# Picking one closes the popup, and the screen opens once it's gone #

class SpendingPopup(ExpandingPopup):
    def __init__(self, app, **kwargs):
        super().__init__(**kwargs)
        self.app = app
        self.history_btn = wide_button("Spending History", lambda: self.pick(app.open_history))
        self.predictions_btn = wide_button("Predicted Spending", lambda: self.pick(app.open_predictions))
        self.fill("Statistics", form_layout(self.history_btn, self.predictions_btn), width=0.7)

    def pick(self, open_screen):
        self.bind(on_dismiss=lambda inst: open_screen())
        self.dismiss()
