import json
from datetime import date, datetime, timedelta

import pytest

from ui.transactions.add_transaction_popup import AddTransactionPopup
from ui.transactions.edit_transaction_popup import EditTransactionPopup
from helpers import FakeFormApp


## ADD TRANSACTION ##

def test_save_text_appends_valid_entry(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "42.50"
    popup.note_input_box.text = "  groceries  "
    fake_app.selected_category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}

    popup.save()

    assert len(fake_app.saved_amounts) == 1
    entry = fake_app.saved_amounts[0]
    assert entry["amount"] == 42.50
    assert entry["note"] == "groceries"
    assert entry["category"] == fake_app.selected_category
    assert fake_app.update_display_calls == 1

    with open(fake_app.transactions_file) as f:
        saved = json.load(f)
    assert len(saved) == 1


def test_save_text_rejects_invalid_amount(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "not-a-number"

    popup.save()

    assert fake_app.saved_amounts == []
    assert fake_app.errors == ["Please enter a valid number."]
    assert fake_app.update_display_calls == 0


def test_save_text_blank_note_becomes_none(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    popup.note_input_box.text = "   "

    popup.save()

    assert fake_app.saved_amounts[0]["note"] is None


def test_constructing_popup_clears_previously_selected_category(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.selected_category = {"name": "Stale", "color": [0, 0, 0, 1]}

    AddTransactionPopup(fake_app)

    assert fake_app.selected_category is None


def test_blank_date_saves_the_current_time(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"

    before = datetime.now()
    popup.save()

    timestamp = fake_app.saved_amounts[0]["timestamp"]
    assert before <= timestamp <= datetime.now()
    assert fake_app.shown_weeks == [timestamp]


def test_picked_date_keeps_the_current_time_of_day(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    picked = date.today() - timedelta(days=9)
    popup.date_input_box.set_day(picked)

    before = datetime.now()
    popup.save()

    timestamp = fake_app.saved_amounts[0]["timestamp"]
    assert timestamp.date() == picked
    assert before.time() <= timestamp.time()
    assert fake_app.shown_weeks == [timestamp]


def test_picked_date_and_time_are_saved_together(tmp_path, kivy_window):
    from datetime import time

    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    popup.date_input_box.set_day(date(2026, 9, 3))
    popup.time_input_box.set_time(time(7, 15))

    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == datetime(2026, 9, 3, 7, 15)


def test_picked_time_alone_is_today(tmp_path, kivy_window):
    from datetime import time

    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    popup.time_input_box.set_time(time(0, 0))     # Midnight, so it's never later than now #

    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == datetime.combine(date.today(), time(0, 0))


def test_later_today_is_rejected(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    later = datetime.now() + timedelta(minutes=2)
    if later.date() != date.today():
        pytest.skip("Too close to midnight for a later time today")
    popup.time_input_box.set_time(later.time())

    popup.save()

    assert fake_app.saved_amounts == []
    assert fake_app.errors == ["Time can't be in the future."]


def test_save_text_rejects_a_bad_time(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    popup.time_input_box.text = "teatime"

    popup.save()

    assert fake_app.saved_amounts == []
    assert fake_app.errors == ["Please enter a valid time."]


def test_add_popup_prefills_the_given_day(tmp_path, kivy_window):
    popup = AddTransactionPopup(FakeFormApp(tmp_path), day=date(2026, 10, 1))

    assert popup.date_input_box.parse_day() == date(2026, 10, 1)


@pytest.mark.parametrize("text, error", [
    ("not-a-date", "Please enter a valid date."),
    ((date.today() + timedelta(days=1)).isoformat(), "Date can't be in the future."),
])
def test_save_text_rejects_bad_dates(tmp_path, kivy_window, text, error):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"
    popup.date_input_box.text = text

    popup.save()

    assert fake_app.saved_amounts == []
    assert fake_app.errors == [error]


## EDIT TRANSACTION ##

def test_save_edit_updates_amount_note_and_category(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
    fake_app.saved_amounts = [
        {"amount": 10.0, "timestamp": datetime.now(), "category": category, "note": "old note"}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    popup.amount_input_box.text = "25.75"
    popup.note_input_box.text = "  new note  "
    popup.save()

    entry = fake_app.saved_amounts[0]
    assert entry["amount"] == 25.75
    assert entry["note"] == "new note"
    assert fake_app.update_display_calls == 1

    with open(fake_app.transactions_file) as f:
        saved = json.load(f)
    assert saved[0]["amount"] == 25.75


def test_save_edit_rejects_invalid_amount(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
    fake_app.saved_amounts = [
        {"amount": 10.0, "timestamp": datetime.now(), "category": category, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    popup.amount_input_box.text = "abc"
    popup.note_input_box.text = "note"
    popup.save()

    assert fake_app.errors == ["Please enter a valid number."]
    assert fake_app.saved_amounts[0]["amount"] == 10.0
    assert fake_app.update_display_calls == 0


def test_save_edit_blank_note_becomes_none(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    category = {"name": "Food", "color": [1, 0.6, 0.2, 1]}
    fake_app.saved_amounts = [
        {"amount": 10.0, "timestamp": datetime.now(), "category": category, "note": "old"}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    popup.amount_input_box.text = "10"
    popup.note_input_box.text = "   "
    popup.save()

    assert fake_app.saved_amounts[0]["note"] is None


def test_edit_popup_shows_the_entry_date(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime(2026, 9, 3, 18, 45), "category": None, "note": None}
    ]

    popup = EditTransactionPopup(fake_app, 0)

    assert popup.date_input_box.parse_day() == date(2026, 9, 3)


def test_save_edit_changes_date_and_keeps_time_of_day(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime(2026, 9, 3, 18, 45), "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)
    popup.date_input_box.set_day(date(2026, 8, 30))

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == datetime(2026, 8, 30, 18, 45)
    with open(fake_app.transactions_file) as f:
        assert json.load(f)[0]["timestamp"] == "2026-08-30 18:45:00"


def test_edit_popup_shows_the_entry_time(tmp_path, kivy_window):
    from datetime import time

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime(2026, 9, 3, 18, 45), "category": None, "note": None}
    ]

    popup = EditTransactionPopup(fake_app, 0)

    assert popup.time_input_box.text == "06:45 PM"
    assert popup.time_input_box.parse_time() == time(18, 45)


def test_save_edit_changes_time_and_keeps_the_date(tmp_path, kivy_window):
    from datetime import time

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime(2026, 9, 3, 18, 45), "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)
    popup.time_input_box.set_time(time(8, 5))

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == datetime(2026, 9, 3, 8, 5)


def test_save_edit_of_other_fields_keeps_the_exact_timestamp(tmp_path, kivy_window):
    # The time field shows minutes only; saving shouldn't drop the seconds #
    fake_app = FakeFormApp(tmp_path)
    original = datetime(2026, 9, 3, 18, 45, 20, 123456)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": original, "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    popup.amount_input_box.text = "6"
    popup.note_input_box.text = "lunch"
    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == original


def test_save_edit_rejects_a_time_later_today(tmp_path, kivy_window):
    earlier = datetime.now() - timedelta(minutes=5)
    later = datetime.now() + timedelta(minutes=5)
    if earlier.date() != later.date():
        pytest.skip("Too close to midnight")
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": earlier, "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)
    popup.time_input_box.set_time(later.time())

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == earlier
    assert fake_app.errors == ["Time can't be in the future."]


def test_save_edit_blank_date_keeps_original_timestamp(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    original = datetime(2026, 9, 3, 18, 45)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": original, "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)
    popup.date_input_box.text = ""

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0]["timestamp"] == original


def test_save_edit_rejects_invalid_date(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    original = datetime(2026, 9, 3, 18, 45)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": original, "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)
    popup.date_input_box.text = "someday"

    popup.amount_input_box.text = "7"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0] == {"amount": 5.0, "timestamp": original, "category": None, "note": None}
    assert fake_app.errors == ["Please enter a valid date."]
    assert fake_app.update_display_calls == 0


def test_edit_popup_says_so_when_theres_no_category(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}
    ]

    assert EditTransactionPopup(fake_app, 0).category_btn.text == "Uncategorized"


def test_edit_popup_delete_button_deletes_entry(tmp_path, kivy_window):
    from kivy.uix.button import Button

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    delete_btn = next(w for w in popup.content.walk() if isinstance(w, Button) and w.text == "Delete")
    delete_btn.dispatch("on_release")

    assert fake_app.deleted == [0]


def test_edit_popup_has_delete_on_the_left_and_a_green_save_on_the_right(tmp_path, kivy_window):
    from kivy.uix.button import Button
    from ui.theme import GREEN

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}
    ]
    popup = EditTransactionPopup(fake_app, 0)

    save_btn = next(w for w in popup.content.walk() if isinstance(w, Button) and w.text == "Save")
    delete_btn = next(w for w in popup.content.walk() if isinstance(w, Button) and w.text == "Delete")

    assert save_btn.parent is delete_btn.parent
    assert save_btn.parent.children[0] is save_btn      # Kivy lists children right to left #
    assert save_btn.parent.children[-1] is delete_btn   # Refund sits between them on purchases #
    assert tuple(save_btn.background_color) == GREEN


## INCLUDE IN BUDGET ##

def test_add_popup_includes_new_transactions_in_the_budget(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "5"

    assert popup.in_budget_row.checkbox.active is True
    popup.save()

    assert fake_app.saved_amounts[0]["in_budget"] is True


def test_add_popup_can_leave_a_transaction_out_of_the_budget(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    popup = AddTransactionPopup(fake_app)
    popup.amount_input_box.text = "500"
    popup.in_budget_row.checkbox.active = False

    popup.save()

    assert fake_app.saved_amounts[0]["in_budget"] is False
    with open(fake_app.transactions_file) as f:
        assert json.load(f)[0]["in_budget"] is False


@pytest.mark.parametrize("details, ticked", [({}, True), ({"in_budget": True}, True), ({"in_budget": False}, False)])
def test_edit_popup_shows_whether_the_transaction_is_in_the_budget(tmp_path, kivy_window, details, ticked):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [{"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None, **details}]

    popup = EditTransactionPopup(fake_app, 0)

    assert popup.in_budget_row.checkbox.active is ticked


def test_save_edit_can_put_a_transaction_back_in_the_budget(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [{"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None, "in_budget": False}]
    popup = EditTransactionPopup(fake_app, 0)
    popup.in_budget_row.checkbox.active = True

    popup.amount_input_box.text = "5"
    popup.note_input_box.text = ""
    popup.save()

    assert fake_app.saved_amounts[0]["in_budget"] is True


def test_include_in_budget_sits_under_the_note_in_both_popups(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [{"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}]

    for popup in (AddTransactionPopup(fake_app), EditTransactionPopup(fake_app, 0)):
        layout = popup.in_budget_row.parent
        above = layout.children[layout.children.index(popup.in_budget_row) + 1]     # Kivy lists children bottom to top #
        assert above.hint_text == "Enter Note (Optional)"
        assert popup.in_budget_row.label.text == "Include in budget"


## REFUND ##

PURCHASE = {
    "amount": 70.0,
    "timestamp": datetime(2026, 9, 3, 18, 45),
    "category": {"name": "Games", "color": [0.3, 0.6, 0.9, 1]},
    "note": None,
    "retailer": "Steam",
    "brand": None
}


def test_edit_popup_has_a_refund_button_between_delete_and_save(tmp_path, kivy_window):
    from kivy.uix.button import Button

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    popup = EditTransactionPopup(fake_app, 0)

    save_btn = next(w for w in popup.content.walk() if isinstance(w, Button) and w.text == "Save")
    delete_btn = next(w for w in popup.content.walk() if isinstance(w, Button) and w.text == "Delete")

    assert popup.refund_btn.text == "Refund"
    assert save_btn.parent.children == [save_btn, popup.refund_btn, delete_btn]     # Kivy lists children right to left #


@pytest.mark.parametrize("amount", [-70.0, 0.0])
def test_edit_popup_has_no_refund_button_for_money_coming_in(tmp_path, kivy_window, amount):
    from kivy.uix.button import Button

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [{**PURCHASE, "amount": amount}]
    popup = EditTransactionPopup(fake_app, 0)

    assert popup.refund_btn is None
    assert not any(isinstance(w, Button) and w.text == "Refund" for w in popup.content.walk())


def test_refund_button_opens_the_refund_popup_for_that_purchase(tmp_path, kivy_window, monkeypatch):
    from ui.transactions.refund_popup import RefundPopup

    opened = []
    monkeypatch.setattr(RefundPopup, "open", lambda self, *args, **kwargs: opened.append(self))
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    popup = EditTransactionPopup(fake_app, 0)

    popup.refund_btn.dispatch("on_release")

    assert len(opened) == 1
    assert opened[0].index == 0


def test_refund_popup_starts_with_the_full_purchase_amount_and_says_where_it_counts(tmp_path, kivy_window):
    from ui.transactions.refund_popup import RefundPopup

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    popup = RefundPopup(fake_app, 0)

    assert popup.amount_input_box.text == "70.00"
    assert popup.amount_input_box.input_filter == "float"
    assert "(Sep 3)" in popup.message_label.text


def test_adding_a_refund_saves_a_negative_copy_at_the_purchases_time(tmp_path, kivy_window):
    from ui.transactions.refund_popup import RefundPopup

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    closed = []
    popup = RefundPopup(fake_app, 0, on_added=lambda: closed.append(True))
    popup.amount_input_box.text = "25"

    popup.add_refund()

    assert fake_app.saved_amounts == [PURCHASE, {**PURCHASE, "amount": -25.0, "note": "Refund"}]
    assert fake_app.update_display_calls == 1
    assert closed == [True]
    with open(fake_app.transactions_file) as f:
        saved = json.load(f)
    assert saved[1]["amount"] == -25.0
    assert saved[1]["timestamp"] == "2026-09-03 18:45:00"


@pytest.mark.parametrize("text, error", [
    ("abc", "Please enter a valid number."),
    ("0", "A refund has to be more than $0."),
    ("-5", "A refund has to be more than $0."),
    ("70.01", "A refund can't be more than the purchase ($70.00)."),
])
def test_refund_popup_rejects_bad_amounts(tmp_path, kivy_window, text, error):
    from ui.transactions.refund_popup import RefundPopup

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    closed = []
    popup = RefundPopup(fake_app, 0, on_added=lambda: closed.append(True))
    popup.amount_input_box.text = text

    popup.add_refund()

    assert fake_app.saved_amounts == [PURCHASE]
    assert fake_app.errors == [error]
    assert fake_app.update_display_calls == 0
    assert closed == []


def test_refund_popup_says_a_refund_of_a_purchase_not_in_the_budget_isnt_either(tmp_path, kivy_window):
    from ui.transactions.refund_popup import RefundPopup

    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [{**PURCHASE, "in_budget": False}]

    popup = RefundPopup(fake_app, 0)

    assert popup.message_label.text == "The refund is dated on the day of the purchase (Sep 3). Like the purchase, it isn't in the budget."


def test_adding_a_refund_closes_the_edit_popup_too(tmp_path, kivy_window, monkeypatch):
    from ui.transactions.refund_popup import RefundPopup

    opened = []
    monkeypatch.setattr(RefundPopup, "open", lambda self, *args, **kwargs: opened.append(self))
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [PURCHASE]
    popup = EditTransactionPopup(fake_app, 0)
    dismissed = []
    popup.dismiss = lambda *args: dismissed.append(True)

    popup.open_refund()
    opened[0].add_refund()

    assert dismissed == [True]


## NUMBER PAD ##

def test_amount_inputs_use_number_keyboard(tmp_path, kivy_window):
    fake_app = FakeFormApp(tmp_path)
    fake_app.saved_amounts = [
        {"amount": 5.0, "timestamp": datetime.now(), "category": None, "note": None}
    ]

    for box in (AddTransactionPopup(fake_app).amount_input_box, EditTransactionPopup(fake_app, 0).amount_input_box):
        assert box.input_type == "number"
        assert box.input_filter == "float"
