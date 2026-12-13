from app.currency_utils import round_rupees
from app.models import transfer_payload


def balances_for(expenses, members):
    balances = {member: 0 for member in members}
    for expense in expenses:
        total = int(round(round_rupees(expense["amount"])))
        participants = expense["participants"] or list(members)
        count = len(participants)
        base, remainder = divmod(total, count)
        balances[expense["payer"]] += total
        for index, person in enumerate(participants):
            balances[person] -= base + (1 if index < remainder else 0)
    return balances


def settle(expenses, members):
    balances = balances_for(expenses, members)
    debtors = [[name, -balances[name]] for name in members if balances[name] < 0]
    creditors = [[name, balances[name]] for name in members if balances[name] > 0]
    transfers = []
    i = j = 0
    while i < len(debtors) and j < len(creditors):
        debtor, owed = debtors[i]
        creditor, due = creditors[j]
        paid = min(owed, due)
        transfers.append(transfer_payload(debtor, creditor, f"{paid:.2f}"))
        debtors[i][1] = owed - paid
        creditors[j][1] = due - paid
        if debtors[i][1] == 0:
            i += 1
        if creditors[j][1] == 0:
            j += 1
    return transfers
