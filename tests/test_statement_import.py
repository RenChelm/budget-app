from datetime import datetime

import pytest

from core.statement_import import (
    MONEY_IN, SEEN, TRANSFER, TYPED_IN, check_rows, date_choices, guess_spending_is_negative, mark_seen, parse_amount,
    parse_rows, read_statement, to_transaction
)

NOW = datetime(2026, 12, 11, 12, 0)

CARD = b"""Example Card,,,
Transaction Date,Post Date,Description,Amount
12/01/2026,12/02/2026,"COFFEE,  INC",-4.50
12/01/2026,12/02/2026,"COFFEE,  INC",-4.50
11/23/2026,11/24/2026,CORNER MARKET,"-$1,042.18"
12/03/2026,12/04/2026,REFUND,20.00
12/05/2026,12/05/2026,BROKEN,n/a

12/25/2026,12/25/2026,LATER,-1.00
"""


def rows_of(data, spending_is_negative=None, date_format=None):
    statement = read_statement(data if isinstance(data, bytes) else data.encode())
    date_format = date_format or next(iter(date_choices(statement)))
    if spending_is_negative is None:
        spending_is_negative = guess_spending_is_negative(statement)
    return parse_rows(statement, date_format, spending_is_negative, NOW)


def make_row(amount=4.5, day=1, description="Coffee"):
    return {"timestamp": datetime(2026, 12, day), "amount": amount, "description": description}


## AMOUNTS ##

@pytest.mark.parametrize("text, amount", [
    ("$1,234.56", 1234.56), ("-4.50", -4.5), ("(12.00)", -12.0), ("4.50-", -4.5), ("-$5", -5.0), ("$-5", -5.0),
    ("+5.00", 5.0), (".75", 0.75), ("12.5000", 12.5), ("1,234,567", 1234567.0), ("0.00", 0.0),
])
def test_amounts_are_read_however_banks_write_them(text, amount):
    assert parse_amount(text) == amount


@pytest.mark.parametrize("text", ["", "abc", "nan", "inf", "1e5", "12,50", "1.234,56", "1.234", "--5", "-"])
def test_anything_unclear_is_turned_away_instead_of_guessed(text):
    with pytest.raises(ValueError):
        parse_amount(text)


## WHOLE FILES ##

def test_a_statement_is_read_into_rows_with_spending_positive():
    rows, _ = rows_of(CARD)

    assert rows == [
        make_row(4.5, 1, "COFFEE, INC"),
        make_row(4.5, 1, "COFFEE, INC"),
        {"timestamp": datetime(2026, 11, 23), "amount": 1042.18, "description": "CORNER MARKET"},
        make_row(-20.0, 3, "REFUND"),
    ]


def test_lines_that_cant_be_read_are_named_without_stopping_the_rest():
    _, problems = rows_of(CARD)

    assert problems == ['Line 7: can\'t read the amount "n/a"', "Line 9: it's dated in the future"]


def test_a_short_line_is_a_problem_not_a_crash():
    rows, problems = rows_of("Date,Description,Amount\n2026-12-01,Coffee,-4.50\n2026-12-02\n")

    assert len(rows) == 1 and problems == ["Line 3: there's no amount"]


def test_separate_debit_and_credit_columns():
    data = "Date,Description,Debit,Credit\n2026-12-01,Shoes,50.00,\n2026-12-02,Pay,0.00,900.00\n2026-12-03,Odd,,\n"
    statement = read_statement(data.encode())
    rows, problems = rows_of(data)

    assert guess_spending_is_negative(statement) is None        # Nothing to ask #
    assert [row["amount"] for row in rows] == [50.0, -900.0]
    assert problems == ["Line 4: there's no amount"]


def test_a_debit_or_credit_column_beside_positive_amounts():
    data = "Date,Description,Transaction Type,Amount\n2026-12-01,Shoes,Debit,50.00\n2026-12-02,Pay,Credit,900.00\n"

    assert guess_spending_is_negative(read_statement(data.encode())) is None
    assert [row["amount"] for row in rows_of(data)[0]] == [50.0, -900.0]


def test_the_sign_most_amounts_have_is_taken_as_spending():
    header = "Date,Description,Amount\n"
    positive = read_statement((header + "2026-12-01,A,5\n2026-12-01,B,6\n2026-12-01,Payment,-11\n").encode())

    assert guess_spending_is_negative(positive) is False
    assert guess_spending_is_negative(read_statement(CARD)) is True


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "cp1252", "utf-16"])
@pytest.mark.parametrize("delimiter", [",", ";", "\t"])
def test_other_encodings_and_delimiters(encoding, delimiter):
    text = "Date,Description,Amount (USD)\r\n2026-12-01,Café,-4.50\r\n".replace(",", delimiter)

    assert rows_of(text.encode(encoding))[0] == [make_row(4.5, 1, "Café")]


@pytest.mark.parametrize("data, message", [
    (b"", "Couldn't find"), (b"\x89PNG\x00\x01\xff", "Couldn't find"), (b"a,b\n1,2\n", "Couldn't find"),
    (b"Date,Description,Amount\n\n", "no transactions"),
])
def test_files_that_arent_statements_say_so(data, message):
    with pytest.raises(ValueError, match=message):
        read_statement(data)


## DATES ##

def dates_of(*dates):
    lines = "".join(f"{date},Coffee,-1\n" for date in dates)
    return date_choices(read_statement(f"Date,Description,Amount\n{lines}".encode()))


def test_dates_that_could_be_read_two_ways_give_both_with_an_example():
    assert dates_of("05/05/2026", "03/04/2026") == {
        "%m/%d/%Y": datetime(2026, 3, 4), "%d/%m/%Y": datetime(2026, 4, 3)
    }


def test_one_clear_date_or_dates_the_same_both_ways_leave_nothing_to_ask():
    assert list(dates_of("03/04/2026", "25/04/2026")) == ["%d/%m/%Y"]
    assert len(dates_of("05/05/2026")) == 1


def test_one_bad_date_doesnt_rule_out_the_right_format():
    assert list(dates_of("12/25/26", "pending", "12/26/26")) == ["%m/%d/%y"]


def test_unreadable_dates_say_so():
    with pytest.raises(ValueError, match="dates"):
        dates_of("soon", "later")


## ROWS THAT MIGHT NOT BE WANTED ##

def test_identical_purchases_are_both_kept_once_and_neither_again():
    rows = [make_row(), make_row()]
    assert check_rows(rows, [], "Visa", {}) == [None, None]

    seen = mark_seen(rows, {})
    assert check_rows(rows, [], "Visa", seen) == [SEEN, SEEN]
    assert mark_seen(rows[:1], seen) == seen        # A file with fewer of them doesn't forget any #


def test_only_the_extra_one_is_new_when_a_later_file_has_more_of_them():
    assert check_rows([make_row(), make_row()], [], "Visa", mark_seen([make_row()], {})) == [SEEN, None]


def test_a_purchase_added_by_hand_stands_for_one_row_within_a_few_days():
    by_hand = [{"amount": 4.5, "timestamp": datetime(2026, 12, 2, 18), "category": None, "note": None}]

    assert check_rows([make_row(day=4), make_row(day=4)], by_hand, "Visa", {}) == [TYPED_IN, None]
    assert check_rows([make_row(day=6)], by_hand, "Visa", {}) == [None]
    assert check_rows([make_row(amount=4.51)], by_hand, "Visa", {}) == [None]


def test_one_paid_another_way_or_imported_itself_isnt_taken_as_added_by_hand():
    cash = {**to_transaction(make_row(), "Cash", "Budget"), "note": None}
    imported = to_transaction(make_row(), "Visa", "Budget")
    seen = mark_seen([make_row()], {})

    assert check_rows([make_row(day=2)], [cash, imported], "Visa", seen) == [None]


def test_payments_transfers_and_money_in_are_pointed_out():
    rows = [make_row(500, description="VISA AUTOPAY"), make_row(-500, description="Payment Thank You"), make_row(-900, description="PAYROLL")]

    assert check_rows(rows, [], "Visa", {}) == [TRANSFER, TRANSFER, MONEY_IN]


def test_a_row_becomes_a_transaction():
    assert to_transaction(make_row(), "Visa", "Trip") == {
        "amount": 4.5, "timestamp": datetime(2026, 12, 1), "category": None, "note": "Coffee", "retailer": None,
        "brand": None, "payment_method": "Visa", "in_budget": True, "budget": "Trip"
    }
