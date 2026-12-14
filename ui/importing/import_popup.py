from datetime import datetime

from kivy.metrics import dp, sp
from kivy.uix.label import Label

from core.named_lists import name_color
from core.statement_import import check_rows, date_choices, guess_spending_is_negative, parse_rows
from ui.budget.budget_list_popup import BudgetChoiceButton
from ui.buttons.flat_button import show_color, wide_button
from ui.buttons.rounded_button import RoundedButton
from ui.common.expanding_popup import ExpandingPopup, form_layout
from ui.common.layout import shorten_text, wrap_text
from ui.identifiers.name_select_popup import NameSelectPopup
from ui.importing.import_review_popup import ImportReviewPopup
from ui.inputs.choice_row import ChoiceRow

## HOW TO READ A PICKED STATEMENT: WHOSE IT IS, AND WHATEVER THE FILE DOESN'T SAY BY ITSELF ##
# The account is a payment method, which its transactions get. What's picked is remembered for its next file #

def _question(text):
    return wrap_text(Label(text=text, font_size=sp(14), halign="left"))

class ImportPopup(ExpandingPopup):
    def __init__(self, app, statement, **kwargs):
        # Raises ValueError, with a message to show, when the statement's dates can't be read #
        super().__init__(**kwargs)
        self.app = app
        self.statement = statement
        self.account = None
        self.imported = False
        self.review = None

        self.account_btn = shorten_text(RoundedButton(size_hint_y=None, height=dp(44)))
        self.account_btn.bind(on_release=lambda inst: self.open_accounts())
        self.budget_btn = BudgetChoiceButton(app, app.current_budget) if len(app.budgets) > 1 else None

        # Only asked when the file could be read either way #
        dates = date_choices(statement)
        self.date_format = next(iter(dates))
        self.date_row = self.sign_row = None
        questions = []
        if len(dates) > 1:
            self.date_row = ChoiceRow(
                {date_format: f"{day:%b} {day.day}, {day.year}" for date_format, day in dates.items()},
                size_hint_y=None, height=dp(40)
            )
            self.date_row.value = self.date_format
            questions += [_question(f"What day is {dates[self.date_format].strftime(self.date_format)}?"), self.date_row]

        spending_is_negative = guess_spending_is_negative(statement)
        if spending_is_negative is not None:
            self.sign_row = ChoiceRow({True: "-5.00", False: "5.00"}, size_hint_y=None, height=dp(40))
            self.sign_row.value = spending_is_negative
            questions += [_question("How does it show a $5 purchase?"), self.sign_row]

        self.set_account(None)
        self.fill("Import CSV", form_layout(self.account_btn, self.budget_btn, *questions, wide_button("Next", self.next)))

    def open_accounts(self):
        picker = NameSelectPopup(self.app, "payment_method", on_select=self.pick_account, on_rename=self._on_rename, allow_none=False)
        picker.bind(on_dismiss=lambda inst: self.set_account(self.account))      # Its color may have changed #
        picker.open()
        return picker

    def pick_account(self, name):
        # Its last file's answers, if this one has the same questions #
        self.set_account(name)
        saved = self.app.imports.get(name, {})
        if self.date_row is not None and saved.get("date_format") in self.date_row.buttons:
            self.date_row.value = saved["date_format"]
        if self.sign_row is not None and saved.get("spending_is_negative") is not None:
            self.sign_row.value = saved["spending_is_negative"]

    def _on_rename(self, old, new):
        if self.account == old:
            self.set_account(new)

    def set_account(self, name):
        self.account = name
        self.account_btn.text = f"Account: {name}" if name else "Select Account or Card"
        show_color(self.account_btn, name_color(self.app.saved_names["payment_method"], name))

    def how(self):
        return {
            "date_format": self.date_row.value if self.date_row is not None else self.date_format,
            "spending_is_negative": self.sign_row.value if self.sign_row is not None else None
        }

    def next(self):
        if self.account is None:
            self.app.show_error("Please select the account\nor card it's from.")
            return
        how = self.how()
        rows, problems = parse_rows(self.statement, now=datetime.now(), **how)
        notes = check_rows(rows, self.app.saved_amounts, self.account, self.app.imports.get(self.account, {}).get("seen", {}))

        # Closing the review comes back here, to change an answer #
        self.review = ImportReviewPopup(rows, notes, problems, on_import=lambda chosen: self.save(rows, chosen, how))
        self.review.open()

    def save(self, rows, chosen, how):
        budget = self.budget_btn.budget if self.budget_btn is not None else self.app.current_budget
        self.imported = True
        self.dismiss()
        self.app.import_rows(rows, chosen, self.account, budget, how)
