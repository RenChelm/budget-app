import csv
import hashlib
import io
import re
from collections import Counter
from datetime import datetime, timedelta

## READING A BANK STATEMENT'S CSV (BYTES IN, PLAIN ROWS OUT; NO FILES AND NO KIVY) ##
# A statement is {"columns": {"date": 0, ...}, "lines": [(line number, cells), ...]}, read by read_statement #
# parse_rows turns it into rows: {"timestamp", "amount", "description"}, with spending positive like the app's #

# What banks call each column, the best one first (the day of the purchase over the day it was posted) #
HEADER_NAMES = {
    "date": ("transaction date", "trans. date", "trans date", "date", "posted date", "posting date", "post date"),
    "description": ("description", "transaction description", "payee", "merchant", "name", "details", "memo"),
    "amount": ("amount", "transaction amount"),
    "debit": ("debit", "debit amount", "withdrawal", "withdrawals", "withdrawal amount", "money out", "paid out"),
    "credit": ("credit", "credit amount", "deposit", "deposits", "deposit amount", "money in", "paid in"),
    "type": ("transaction type", "debit/credit", "credit debit indicator", "type"),
}

# The month first where a date could be read either way, until the user says otherwise #
DATE_FORMATS = (
    "%Y-%m-%d", "%Y/%m/%d", "%Y%m%d", "%m/%d/%Y", "%d/%m/%Y", "%m/%d/%y", "%d/%m/%y", "%m-%d-%Y", "%d-%m-%Y",
    "%b %d, %Y", "%d %b %Y"
)

# Commas only between thousands and at most two decimals (besides zeros), so "12,50" is turned away, not read as 1250 #
AMOUNT = re.compile(r"(\d{1,3}(,\d{3})+|\d+)(\.\d{0,2}0*)?|\.\d{1,2}0*")

def _decode(data):
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        return data.decode("utf-16", errors="replace")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", errors="replace")

def _find_columns(header):
    # "Amount (USD)" counts as "Amount" #
    cells = [re.sub(r"\s*\(.*?\)", "", cell).strip().casefold() for cell in header]
    columns = {}
    for field, names in HEADER_NAMES.items():
        name = next((name for name in names if name in cells), None)
        if name is not None:
            columns[field] = cells.index(name)
    return columns

def read_statement(data):
    # Lines above the header (the account's name, a balance...) are skipped; raises ValueError with a message to show #
    text = _decode(data)
    for delimiter in (",", ";", "\t"):
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        try:
            lines = [(reader.line_num, cells) for cells in reader]
        except csv.Error:
            continue
        for i, (_, cells) in enumerate(lines):
            columns = _find_columns(cells)
            if "date" in columns and "description" in columns and columns.keys() & {"amount", "debit"}:
                rows = [line for line in lines[i + 1:] if any(cell.strip() for cell in line[1])]
                if not rows:
                    raise ValueError("There are no transactions\nin that file.")
                return {"columns": columns, "lines": rows}
    raise ValueError("Couldn't find the date,\ndescription and amount\ncolumns in that file.")

def _cell(cells, columns, field):
    index = columns.get(field)
    return cells[index].strip() if index is not None and index < len(cells) else ""

## AMOUNTS ##

def parse_amount(text):
    # "$1,234.56", "-4.50", "4.50-" and "(12.00)"; raises ValueError for anything else #
    plain = re.sub(r"[\s$]", "", text)
    negative = False
    if plain.startswith("(") and plain.endswith(")"):
        plain, negative = plain[1:-1], True
    elif plain[:1] in ("-", "+"):
        plain, negative = plain[1:], plain[0] == "-"
    elif plain.endswith("-"):
        plain, negative = plain[:-1], True
    if not AMOUNT.fullmatch(plain):
        raise ValueError(f'can\'t read the amount "{text}"' if text else "there's no amount")
    amount = round(float(plain.replace(",", "")), 2)
    return -amount if negative and amount else amount

def _signed_amounts(statement):
    amounts = []
    for _, cells in statement["lines"]:
        try:
            amounts.append(parse_amount(_cell(cells, statement["columns"], "amount")))
        except ValueError:
            pass
    return amounts

def _says_direction(statement):
    # Some banks leave every amount positive and say Debit or Credit beside it #
    columns = statement["columns"]
    if "type" not in columns or any(amount < 0 for amount in _signed_amounts(statement)):
        return False
    return {_cell(cells, columns, "type").casefold() for _, cells in statement["lines"]} <= {"debit", "credit"}

def guess_spending_is_negative(statement):
    # Most of a statement is spending, so whichever sign most of it has; None when the file says by itself #
    if "amount" not in statement["columns"] or _says_direction(statement):
        return None
    amounts = _signed_amounts(statement)
    return 2 * sum(amount < 0 for amount in amounts) >= len(amounts)

## DATES ##

def _read_date(text, date_format):
    try:
        return datetime.strptime(text, date_format)
    except ValueError:
        return None

def date_choices(statement):
    # {format: an example date it reads differently from the others}; more than one means only the user can say #
    # (03/04/2026). The formats that read the most dates, so one bad line doesn't rule out the right one #
    dates = [_cell(cells, statement["columns"], "date") for _, cells in statement["lines"]]
    read = {date_format: [_read_date(date, date_format) for date in dates] for date_format in DATE_FORMATS}
    counts = {date_format: sum(day is not None for day in days) for date_format, days in read.items()}
    most = max(counts.values())
    if most == 0:
        raise ValueError("Couldn't read the dates\nin that file.")

    choices = []
    for date_format in DATE_FORMATS:
        if counts[date_format] == most and all(read[date_format] != read[other] for other in choices):
            choices.append(date_format)
    different = next((i for i in range(len(dates)) if len({read[choice][i] for choice in choices}) == len(choices)
                      and all(read[choice][i] for choice in choices)), None)
    if different is None:
        choices = choices[:1]
        different = next(i for i, day in enumerate(read[choices[0]]) if day)
    return {choice: read[choice][different] for choice in choices}

## ROWS ##

def parse_rows(statement, date_format, spending_is_negative, now):
    # (rows, problems): a line that can't be read is described in `problems` and doesn't stop the rest #
    columns, rows, problems = statement["columns"], [], []
    says_direction = _says_direction(statement)

    def amount_of(cells):
        if "amount" in columns:
            amount = parse_amount(_cell(cells, columns, "amount"))
            if says_direction:
                return amount if _cell(cells, columns, "type").casefold() == "debit" else -amount
            return -amount if spending_is_negative else amount
        debit, credit = _cell(cells, columns, "debit"), _cell(cells, columns, "credit")
        if not debit and not credit:
            raise ValueError("there's no amount")
        return (abs(parse_amount(debit)) if debit else 0) - (abs(parse_amount(credit)) if credit else 0)

    for number, cells in statement["lines"]:
        try:
            date = _cell(cells, columns, "date")
            timestamp = _read_date(date, date_format)       # Midnight, since statements don't say when #
            if timestamp is None:
                raise ValueError(f'can\'t read the date "{date}"' if date else "there's no date")
            if timestamp > now:
                raise ValueError("it's dated in the future")
            rows.append({
                "timestamp": timestamp,
                "amount": amount_of(cells) + 0.0,       # Never -0.0 #
                "description": " ".join(_cell(cells, columns, "description").split())
            })
        except ValueError as error:
            problems.append(f"Line {number}: {error}")
    return rows, problems

## ROWS THAT MIGHT NOT BE WANTED ##
# `seen` is {row_key: how many of them were in a file imported before}, kept for each account (see storage.py) #
# It's kept apart from the transactions, so editing, refunding or deleting one doesn't make its row look new again #
# Keys only have to match, so they're hashed: a purchase that was skipped or deleted can't be read in the saved file #

def _hash(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def row_key(timestamp, amount, description):
    return _hash(f"{timestamp:%Y-%m-%d}|{amount:.2f}|{(description or '').casefold()}")

def hash_readable_keys(imports):
    # Keys were first saved as the text itself, which hashes to the same key; a hash never has a "|" in it #
    return {
        account: {**saved, "seen": {_hash(key) if "|" in key else key: count for key, count in saved["seen"].items()}}
        for account, saved in imports.items()
    }

def _key_of(row):
    return row_key(row["timestamp"], row["amount"], row["description"])

def mark_seen(rows, seen):
    # Given every row of the file. The most there's been in one file, so overlapping files aren't counted twice #
    counts = Counter(_key_of(row) for row in rows)
    return {**seen, **{key: max(count, seen.get(key, 0)) for key, count in counts.items()}}

MAYBE_TRANSFER = re.compile(
    r"\b(transfer|xfer|auto ?pay|e-?payment|epay|payment thank you|payment received|credit card|card payment|crd pmt)\b",
    re.IGNORECASE
)
MATCH_DAYS = timedelta(days=3)      # A purchase can take a few days to be posted #

SEEN, TYPED_IN, TRANSFER, MONEY_IN = "Seen before", "Already added?", "Payment or transfer?", "Money in"

def check_rows(rows, transactions, account, seen):
    # Why each row might not be wanted (one of the above), or None. Two identical coffees in a day are told apart from #
    # one imported twice by counting them, and each transaction added by hand stands for one row at most #
    by_hand = {}        # {amount: transactions}, so a long history isn't gone through for every row #
    for entry in transactions:
        same_account = entry.get("payment_method") in (None, account)
        if same_account and row_key(entry["timestamp"], entry["amount"], entry.get("note")) not in seen:
            by_hand.setdefault(round(entry["amount"], 2), []).append(entry)
    counted, notes = Counter(), []

    def take_match(row):
        entries = by_hand.get(row["amount"], [])
        days_apart = [abs(entry["timestamp"].date() - row["timestamp"].date()) for entry in entries]
        if not entries or min(days_apart) > MATCH_DAYS:
            return False
        entries.pop(days_apart.index(min(days_apart)))
        return True

    for row in rows:
        key = _key_of(row)
        counted[key] += 1
        if counted[key] <= seen.get(key, 0):
            notes.append(SEEN)
        elif take_match(row):
            notes.append(TYPED_IN)
        elif MAYBE_TRANSFER.search(row["description"]):
            notes.append(TRANSFER)
        else:
            notes.append(MONEY_IN if row["amount"] <= 0 else None)
    return notes

## INTO THE APP'S TRANSACTIONS ##

def to_transaction(row, account, budget):
    return {
        "amount": row["amount"],
        "timestamp": row["timestamp"],
        "category": None,
        "note": row["description"] or None,
        "retailer": None,
        "brand": None,
        "payment_method": account,
        "in_budget": True,
        "budget": budget
    }
