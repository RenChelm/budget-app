import sys
import time
from datetime import datetime
from types import ModuleType, SimpleNamespace

import pytest

from kivy.app import App
from kivy.clock import Clock

import main
import ui.importing.file_picker as file_picker
from helpers import build_app
from core.named_lists import NAME_KINDS
from core.statement_import import read_statement, row_key
from core.storage import SavedData, decode_imports, decode_transactions, read_json, write_json
from ui.importing.import_popup import ImportPopup
from ui.importing.import_review_popup import ImportReviewPopup, ImportRow

STATEMENT = (
    b"Date,Description,Amount\n2026-03-01,COFFEE,-4.50\n2026-03-01,COFFEE,-4.50\n"
    b"2026-03-02,MARKET,-30.00\n2026-03-03,AUTOPAY,-200.00\n2026-03-04,PAYROLL,900.00\n2026-03-05,BROKEN,n/a\n"
)


@pytest.fixture
def app(tmp_path, kivy_window):
    instance = build_app(tmp_path)
    App._running_app = instance
    return instance


def tick(times=8):
    for _ in range(times):
        Clock.tick()


def opened(window, kind):
    return next((w for w in window.children if isinstance(w, kind) and not getattr(w, "closing", False)), None)


def start_import(app, monkeypatch, data=STATEMENT):
    monkeypatch.setattr(main, "pick_file", lambda on_picked, on_end: on_picked(data))
    app.open_import()


def review(app, window, monkeypatch, data=STATEMENT, account="Visa"):
    start_import(app, monkeypatch, data)
    popup = opened(window, ImportPopup)
    popup.pick_account(account)
    popup.next()
    tick()
    return popup.review


## THE WHOLE IMPORT ##

def test_importing_adds_the_ticked_rows_and_remembers_the_file(app, kivy_window, monkeypatch, tmp_path):
    popup = review(app, kivy_window, monkeypatch)
    assert popup.import_btn.text == "Import 3"
    popup.save()

    saved = decode_transactions(read_json(str(tmp_path / "transactions.json")))
    assert saved == app.saved_amounts
    assert [(t["note"], t["amount"], t["payment_method"]) for t in saved] == [
        ("COFFEE", 4.5, "Visa"), ("COFFEE", 4.5, "Visa"), ("MARKET", 30.0, "Visa")
    ]
    assert decode_imports(read_json(str(tmp_path / "imports.json"))) == app.imports
    assert sum(app.imports["Visa"]["seen"].values()) == 5       # The unticked ones too #


def test_the_same_file_again_has_nothing_ticked(app, kivy_window, monkeypatch):
    review(app, kivy_window, monkeypatch).save()
    app.importing = False
    app.delete_entry(0)         # Deleting one doesn't make it look new #

    again = review(app, kivy_window, monkeypatch)

    assert again.counts_label.text == "0 new, 5 seen before, 1 couldn't be read"
    assert again.import_btn.disabled and again.chosen() == []


def test_another_accounts_identical_file_is_new(app, kivy_window, monkeypatch):
    review(app, kivy_window, monkeypatch).save()
    app.importing = False

    assert len(review(app, kivy_window, monkeypatch, account="Debit").chosen()) == 3


def test_it_goes_in_the_picked_budget(app, kivy_window, monkeypatch):
    app.create_budget("Trip", show=False)
    start_import(app, monkeypatch)
    popup = opened(kivy_window, ImportPopup)
    popup.budget_btn.set_budget("Trip")
    popup.pick_account("Visa")
    popup.next()
    popup.review.save()

    assert {t["budget"] for t in app.saved_amounts} == {"Trip"}


def test_an_account_has_to_be_picked(app, kivy_window, monkeypatch):
    errors = []
    monkeypatch.setattr(app, "show_error", errors.append)
    start_import(app, monkeypatch)
    popup = opened(kivy_window, ImportPopup)
    popup.next()

    assert len(errors) == 1 and popup.review is None


@pytest.mark.parametrize("data", [b"not a statement", b"Date,Description,Amount\nsoon,Coffee,-1\n"])
def test_a_file_that_isnt_a_statement_shows_an_error_and_ends(app, kivy_window, monkeypatch, data):
    errors = []
    monkeypatch.setattr(app, "show_error", errors.append)
    start_import(app, monkeypatch, data)

    assert len(errors) == 1 and not app.importing and opened(kivy_window, ImportPopup) is None


def test_carry_overs_arent_asked_about_until_the_import_is_over(app, kivy_window, monkeypatch):
    asked = []
    monkeypatch.setattr(main, "pending_carry_over", lambda *args: asked.append(True))
    start_import(app, monkeypatch)
    app.on_resume()
    assert asked == []

    opened(kivy_window, ImportPopup).dismiss(animation=False)
    assert asked == [True] and not app.importing


def test_carry_overs_are_asked_about_after_the_finished_message(app, kivy_window, monkeypatch):
    messages, asked = [], []
    show_message = app.show_message
    monkeypatch.setattr(app, "show_message", lambda *args: messages.append(show_message(*args)) or messages[-1])
    monkeypatch.setattr(main, "pending_carry_over", lambda *args: asked.append(True))

    review(app, kivy_window, monkeypatch).save()
    assert asked == [] and "Added 3 transactions" in messages[0].content.text

    messages[0].dismiss(animation=False)
    assert asked == [True]


def test_the_menu_row_starts_an_import_once_the_menu_is_gone(app, kivy_window, monkeypatch):
    from ui.buttons.menu_button import MenuButton

    picks = []
    button = next(w for w in app.screen_manager.walk() if isinstance(w, MenuButton))
    monkeypatch.setattr(main, "pick_file", lambda *args: picks.append(button.menu in kivy_window.children))
    button.open_menu()
    button.menu.import_row.dispatch("on_release")
    end = time.monotonic() + 2
    while not picks and time.monotonic() < end:
        Clock.tick()

    assert picks == [False]


## HOW TO READ IT ##

def test_only_what_the_file_doesnt_say_is_asked(app):
    clear = ImportPopup(app, read_statement(b"Date,Description,Debit,Credit\n2026-03-01,A,5,\n"))
    unclear = ImportPopup(app, read_statement(b"Date,Description,Amount\n03/04/2026,A,-5\n"))

    assert clear.date_row is None and clear.sign_row is None
    assert [btn.text for btn in unclear.date_row.buttons.values()] == ["Mar 4, 2026", "Apr 3, 2026"]
    assert unclear.sign_row.value is True


def test_an_accounts_last_answers_are_picked_again(app):
    app.save_imports({"Visa": {"date_format": "%d/%m/%Y", "spending_is_negative": False, "seen": {}}})
    popup = ImportPopup(app, read_statement(b"Date,Description,Amount\n03/04/2026,A,-5\n"))
    popup.pick_account("Visa")

    assert popup.how() == {"date_format": "%d/%m/%Y", "spending_is_negative": False}


## THE REVIEW LIST ##

def test_ticks_stay_with_their_transaction_as_rows_are_reused(kivy_window):
    rows = [{"timestamp": datetime(2026, 3, 1), "amount": float(i + 1), "description": f"Shop {i}"} for i in range(80)]
    chosen = []
    popup = ImportReviewPopup(rows, [None] * 80, [], chosen.extend)
    popup.open(animation=False)
    tick()
    first = next(w for w in popup.rv.layout_manager.children if w.item["row"] is rows[0])
    first.on_release()
    assert popup.import_btn.text == "Import 79"

    for scroll in (0.5, 0, 0.7, 1):
        popup.rv.scroll_y = scroll
        tick()
        for widget in popup.rv.layout_manager.children:
            assert widget.active == widget.checkbox.active == (widget.item["row"] is not rows[0])
    popup.save()

    assert chosen == rows[1:]


def test_rows_seen_before_and_problems_are_at_the_bottom(app, kivy_window, monkeypatch):
    app.save_imports({"Visa": {"date_format": None, "spending_is_negative": True, "seen": {row_key(datetime(2026, 3, 1), 4.5, "COFFEE"): 2}}})
    popup = review(app, kivy_window, monkeypatch)

    assert [item["row"]["description"] if "row" in item else item["problem"] for item in popup.rv.data] == [
        "MARKET", "AUTOPAY", "PAYROLL", "COFFEE", "COFFEE", 'Line 7: can\'t read the amount "n/a"'
    ]
    assert any(isinstance(w, ImportRow) for w in popup.rv.layout_manager.children)


## SAVING ##

def test_damaged_imports_keep_what_can_be_used():
    damaged = []
    good = {"spending_is_negative": True, "date_format": None, "seen": {"a": 1}}

    assert decode_imports({"Visa": good, "Bad": 5, "Odd": {**good, "seen": {"a": 1, "b": "x"}}}, damaged) == {"Visa": good, "Odd": good}
    assert len(damaged) == 2
    assert decode_imports(None) == {} and decode_imports([1]) == {}


def test_nothing_about_a_skipped_purchase_can_be_read_in_the_saved_file(app, kivy_window, monkeypatch, tmp_path):
    review(app, kivy_window, monkeypatch).save()
    text = (tmp_path / "imports.json").read_text().casefold()

    assert not any(part in text for part in ("coffee", "payroll", "autopay", "900.00", "2026-03"))


def test_readable_entries_saved_earlier_are_hashed_on_opening_and_still_match(app, kivy_window, monkeypatch, tmp_path):
    path = str(tmp_path / "imports.json")
    how = {"spending_is_negative": True, "date_format": "%Y-%m-%d"}
    write_json(path, {"Visa": {**how, "seen": {"2026-03-01|4.50|coffee": 2, "2026-03-02|30.00|market": 1}}})

    app.load_saved_data(str(tmp_path), NAME_KINDS)
    saved = read_json(path)

    assert saved == app.imports and not list(tmp_path.glob("imports.json.*"))       # No readable copy left beside it #
    assert all("|" not in key for key in saved["Visa"]["seen"])
    app.load_saved_data(str(tmp_path), NAME_KINDS)
    assert app.imports == saved         # Not hashed again #
    assert review(app, kivy_window, monkeypatch).counts_label.text == "2 new, 3 seen before, 1 couldn't be read"


def test_renaming_a_payment_method_keeps_what_was_imported_for_it(app):
    from ui.identifiers.name_select_popup import NameSelectPopup

    how = {"spending_is_negative": True, "date_format": None}
    app.save_names("payment_method", [{"name": "Visa", "color": None}, {"name": "Card", "color": None}])
    app.save_imports({"Visa": {**how, "seen": {"a": 1, "b": 2}}, "Card": {**how, "seen": {"a": 3}}})

    NameSelectPopup(app, "payment_method")._on_edit_save("Visa", "Card")

    assert app.imports == {"Card": {**how, "seen": {"a": 3, "b": 2}}}
    assert isinstance(app, SavedData) and read_json(app.imports_file) == app.imports


## PICKING THE FILE ##

def picker_calls():
    picked, ended = [], []
    return picked, ended, lambda problem=None: ended.append(problem)


def test_the_desktop_picker_gives_the_files_bytes(kivy_window, tmp_path):
    path = tmp_path / "statement.csv"
    path.write_bytes(STATEMENT)
    picked, ended, on_end = picker_calls()
    popup = file_picker.FilePopup(picked.append, on_end, folder=str(tmp_path))
    popup.open(animation=False)
    popup.choose()
    assert picked == []         # Nothing selected yet #

    popup.chooser.selection = [str(path)]
    popup.choose()
    assert picked == [STATEMENT] and ended == []


def test_backing_out_of_the_desktop_picker_ends_the_import(kivy_window, tmp_path):
    picked, ended, on_end = picker_calls()
    popup = file_picker.FilePopup(picked.append, on_end, folder=str(tmp_path))
    popup.open(animation=False)
    popup.dismiss(animation=False)

    assert picked == [] and ended == [None]


def test_missing_and_huge_files_end_with_a_message(tmp_path, monkeypatch):
    path = tmp_path / "big.csv"
    path.write_bytes(b"x" * 11)
    monkeypatch.setattr(file_picker, "MAX_SIZE", 10)
    picked, ended, on_end = picker_calls()

    file_picker.read_file(lambda: open(path, "rb"), picked.append, on_end)
    file_picker.read_file(lambda: open(tmp_path / "gone.csv", "rb"), picked.append, on_end)

    assert picked == [] and "too big" in ended[0] and ended[1] == file_picker.CANT_OPEN


@pytest.mark.parametrize("result", ["picked", "cancelled"])
def test_androids_picker_answers_once_and_stops_listening(monkeypatch, tmp_path, result):
    # A stand-in for Android's side; the real one is only on a phone or the emulator #
    path = tmp_path / "statement.csv"
    path.write_bytes(STATEMENT)
    listeners, started = [], []

    class Intent:
        ACTION_OPEN_DOCUMENT, CATEGORY_OPENABLE = "open", "openable"

        def __init__(self, *args):
            pass

        addCategory = setType = __init__

        def getData(self):
            return "content://statement"

    descriptor = SimpleNamespace(detachFd=lambda: file_picker.os.open(path, file_picker.os.O_RDONLY))
    android = ModuleType("android")
    android.activity = SimpleNamespace(
        bind=lambda on_activity_result: listeners.append(on_activity_result),
        unbind=lambda on_activity_result: listeners.remove(on_activity_result)
    )
    android.mActivity = SimpleNamespace(
        startActivityForResult=lambda intent, code: started.append(code),
        getContentResolver=lambda: SimpleNamespace(openFileDescriptor=lambda uri, mode: descriptor)
    )
    jnius = ModuleType("jnius")
    jnius.autoclass = {"android.app.Activity": SimpleNamespace(RESULT_OK=-1), "android.content.Intent": Intent}.get
    monkeypatch.setitem(sys.modules, "android", android)
    monkeypatch.setitem(sys.modules, "jnius", jnius)
    monkeypatch.setattr(file_picker, "platform", "android")

    picked, ended, on_end = picker_calls()
    file_picker.pick_file(picked.append, on_end)
    listeners[0](1, -1, Intent())           # Something else's answer #
    listeners[0](started[0], -1 if result == "picked" else 0, Intent() if result == "picked" else None)
    tick()

    assert listeners == []
    assert (picked, ended) == (([STATEMENT], []) if result == "picked" else ([], [None]))
