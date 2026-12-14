"""Shared by the test files: the real app on a temporary folder, a stand-in for it, and made-up transactions."""

from core.storage import SavedData


def build_app(tmp_path):
    from main import BudgetApp

    app = BudgetApp()
    app._user_data_dir = str(tmp_path)
    app.build()
    return app


def make_entry(amount, timestamp, category=None, note=None):
    return {"amount": amount, "timestamp": timestamp, "category": category, "note": note}


class FakeFormApp(SavedData):
    """What the add, edit and refund popups need from the app, recording what they ask it to do."""

    def __init__(self, tmp_path):
        self.saved_amounts = []
        self.saved_names = {"retailer": [], "brand": [], "payment_method": []}
        self.budgets = [{"name": "Budget", "settings": {}}]
        self.current_budget = "Budget"
        self.transactions_file = str(tmp_path / "transactions.json")
        self.selected_category = None
        self.errors = []
        self.update_display_calls = 0
        self.deleted = []
        self.shown_weeks = []

    def show_error(self, message):
        self.errors.append(message)

    def update_display(self):
        self.update_display_calls += 1

    def delete_entry(self, index):
        self.deleted.append(index)

    def show_week_of(self, moment):
        self.shown_weeks.append(moment)


def listed(popup):
    """Every name in a searchable list, top to bottom, on screen or not."""
    return [row["entry"]["name"] for row in popup.rv.data if "entry" in row]


def list_hints(popup):
    return [row["text"] for row in popup.rv.data if "entry" not in row]


def rows_on_screen(popup):
    """A searchable list's row widgets, top to bottom. Only the ones that fit are made, once it's laid out."""
    from kivy.clock import Clock

    if popup.parent is None:
        popup.size = (300, 700)
    for _ in range(5):
        Clock.tick()
    return sorted(popup.rv.layout_manager.children, key=lambda row: -row.y)


def row_button(popup, name, text):
    row = next(row for row in rows_on_screen(popup) if row.entry["name"] == name)
    return next(btn for btn in row.children if btn.text == text)
