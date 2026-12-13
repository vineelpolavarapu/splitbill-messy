import os

from fastapi.testclient import TestClient

from app.main import create_app


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def test_missing_group_returns_404_everywhere(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)

    get_response = client.get("/groups/999")
    assert get_response.status_code == 404

    settlement_response = client.get("/groups/999/settlement")
    assert settlement_response.status_code == 404

    expense_response = client.post(
        "/groups/999/expenses",
        json={"payer": "Asha", "amount": "10.00", "description": "snacks"},
    )
    assert expense_response.status_code == 404


def test_expense_payer_not_in_group_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]

    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Rhea", "amount": "10.00", "description": "snacks"},
    )
    assert response.status_code == 422


def test_bad_amounts_are_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]

    zero = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "0.00", "description": "free"},
    )
    assert zero.status_code == 422

    negative = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "-5.00", "description": "refund"},
    )
    assert negative.status_code == 422

    non_numeric = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": "abc", "description": "garbage"},
    )
    assert non_numeric.status_code == 422

    list_amount = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Asha", "amount": [1, 2], "description": "garbage"},
    )
    assert list_amount.status_code == 422


def test_blank_group_name_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "   ", "participants": ["Asha", "Dev"]},
    )
    assert response.status_code == 422


def test_blank_participant_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "  "]},
    )
    assert response.status_code == 422


def test_duplicate_participants_are_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    response = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["Asha", "Dev", "Asha"]},
    )
    assert response.status_code == 422


def test_expense_participant_not_in_group_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    created = client.post("/groups", json={"name": "Trip", "participants": ["Asha", "Dev"]})
    group_id = created.json()["id"]

    response = client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "10.00",
            "description": "snacks",
            "participants": ["Asha", "Rhea"],
        },
    )
    assert response.status_code == 422


def test_apostrophe_name_round_trips_and_settles(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    created = client.post(
        "/groups",
        json={"name": "Trip", "participants": ["O'Brien", "Dev", "Asha"]},
    )
    assert created.status_code == 201
    group_id = created.json()["id"]
    assert "O'Brien" in created.json()["participants"]

    fetched = client.get(f"/groups/{group_id}")
    assert fetched.status_code == 200
    assert "O'Brien" in fetched.json()["participants"]

    expense = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "O'Brien", "amount": "100.00", "description": "dinner"},
    )
    assert expense.status_code == 201

    settlement = client.get(f"/groups/{group_id}/settlement")
    assert settlement.status_code == 200
    transfers = settlement.json()["transfers"]
    assert all(t["to"] == "O'Brien" or t["from"] == "O'Brien" for t in transfers) or transfers == []
    names_in_transfers = {t["from"] for t in transfers} | {t["to"] for t in transfers}
    for name in names_in_transfers:
        assert name in ("O'Brien", "Dev", "Asha")
