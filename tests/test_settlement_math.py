import os

from fastapi.testclient import TestClient

from app.main import create_app


def make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def create_group(client, name, participants):
    response = client.post("/groups", json={"name": name, "participants": participants})
    assert response.status_code == 201
    return response.json()["id"]


def add_expense(client, group_id, payer, amount, description, participants=None):
    body = {"payer": payer, "amount": amount, "description": description}
    if participants is not None:
        body["participants"] = participants
    response = client.post(f"/groups/{group_id}/expenses", json=body)
    assert response.status_code == 201
    return response


def get_settlement(client, group_id):
    response = client.get(f"/groups/{group_id}/settlement")
    assert response.status_code == 200
    return response.json()["transfers"]


def test_canonical_example_dev_rhea_asha(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Trip", ["Dev", "Rhea", "Asha"])
    add_expense(client, group_id, "Asha", "100.00", "dinner", ["Dev", "Rhea", "Asha"])

    transfers = get_settlement(client, group_id)

    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_remainder_goes_to_earliest_name(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Trio", ["A", "B", "C"])
    add_expense(client, group_id, "A", "10.00", "snacks", ["A", "B", "C"])

    transfers = get_settlement(client, group_id)

    # 10.00 split across 3 => base 3, remainder 1, earliest (A) absorbs the extra rupee.
    # A is the payer, so B and C each owe exactly 3.00, nothing lands on them as extra.
    assert transfers == [
        {"from": "B", "to": "A", "amount": "3.00"},
        {"from": "C", "to": "A", "amount": "3.00"},
    ]


def test_even_split_two_people(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Pair", ["X", "Y"])
    add_expense(client, group_id, "X", "50.00", "lunch", ["X", "Y"])

    transfers = get_settlement(client, group_id)

    assert len(transfers) == 1
    assert transfers == [{"from": "Y", "to": "X", "amount": "25.00"}]


def test_paying_only_for_yourself_creates_no_transfer(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Solo", ["X", "Y"])
    add_expense(client, group_id, "X", "20.00", "coffee", ["X"])

    transfers = get_settlement(client, group_id)

    assert transfers == []


def test_omitted_participants_defaults_to_whole_group_in_order(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Trip", ["Dev", "Rhea", "Asha"])
    add_expense(client, group_id, "Asha", "100.00", "dinner")

    transfers = get_settlement(client, group_id)

    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "34.00"},
        {"from": "Rhea", "to": "Asha", "amount": "33.00"},
    ]


def test_multiple_expenses_accumulate_into_net_settlement(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)
    group_id = create_group(client, "Trip", ["Dev", "Rhea", "Asha"])

    # Asha pays 100.00 for all three: Dev -34, Rhea -33, Asha +67 (balance before own share: +100-33).
    add_expense(client, group_id, "Asha", "100.00", "dinner", ["Dev", "Rhea", "Asha"])
    # Dev pays 30.00 only for Dev and Rhea (15 each): Dev +15, Rhea -15.
    add_expense(client, group_id, "Dev", "30.00", "snacks", ["Dev", "Rhea"])

    # Net balances: Dev = -34 + 15 = -19; Rhea = -33 - 15 = -48; Asha = +67.
    # Debtors (in group order Dev, Rhea), creditor Asha (67).
    transfers = get_settlement(client, group_id)

    assert transfers == [
        {"from": "Dev", "to": "Asha", "amount": "19.00"},
        {"from": "Rhea", "to": "Asha", "amount": "48.00"},
    ]


def test_settlement_on_missing_group_is_404(tmp_path, monkeypatch):
    client = make_client(tmp_path, monkeypatch)

    response = client.get("/groups/999999/settlement")

    assert response.status_code == 404
