## TRANSACTION LISTS (EACH CHANGE RETURNS A NEW LIST AND LEAVES THE OLD ONE AS IT WAS) ##
# A transaction is {"amount", "timestamp", "category", "note", "retailer", "brand", "payment_method", "in_budget", "budget"}; #
# older ones may lack the last five ("budget" is the name of the budget it belongs to, see budgets.py) #
# Transactions are told apart by their place in the saved list #

def in_budget(entry):
    # A transaction left out of the budget counts toward nothing (spent, left, graphs or counts) but stays in its week's list #
    # Ones saved before this could be changed are in the budget #
    return entry.get("in_budget", True)

def add_transaction(transactions, entry):
    return transactions + [entry]

def update_transaction(transactions, index, changes):
    # `changes` holds just the fields being changed #
    return [{**entry, **changes} if i == index else entry for i, entry in enumerate(transactions)]

def delete_transaction(transactions, index):
    return [entry for i, entry in enumerate(transactions) if i != index]

def rename_in_transactions(transactions, key, old, new):
    # A retailer, brand, payment method or budget (`key`) renamed in every transaction that used it #
    return [{**entry, key: new} if entry.get(key) == old else entry for entry in transactions]

def replace_category(transactions, old_name, category):
    # An edited category swapped into every transaction that used it, or that already used its new name (a merge) #
    names = (old_name, category["name"])
    return [
        {**entry, "category": category} if entry.get("category") and entry["category"]["name"] in names else entry
        for entry in transactions
    ]

## REFUNDS ##

def refund_for(entry, amount):
    # A refund of `amount` (more than 0) for the purchase `entry`: a negative copy of it, at the purchase's own time, #
    # so it comes off the spending of the week the purchase was in (and anything that week added to or subtracted #
    # from the next one) instead of the week it was refunded in #
    note = entry.get("note")
    return {**entry, "amount": -amount, "note": f"Refund: {note}" if note else "Refund"}

## SORTING ##

def sorted_transactions(transactions, start, end, sort_by, descending, keep=None):
    # The (index, transaction) pairs from `start` up to `end`, by date or by amount (equal amounts by date) #
    # The index is the transaction's place in the full list, so a row can open the right one to edit #
    # `keep`, if given, picks which transactions to list (the budget being shown's) #
    def key(pair):
        entry = pair[1]
        return (entry["amount"], entry["timestamp"]) if sort_by == "amount" else entry["timestamp"]

    in_range = (
        (i, entry) for i, entry in enumerate(transactions)
        if start <= entry["timestamp"] < end and (keep is None or keep(entry))
    )
    return sorted(in_range, key=key, reverse=descending)
