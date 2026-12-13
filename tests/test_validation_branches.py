import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes_expenses import _check_expense
from app.routes_groups import _require_name


def _client(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    return TestClient(create_app())


def _make_group(client, participants=("Dev", "Rhea", "Asha")):
    created = client.post("/groups", json={"name": "Trip", "participants": list(participants)})
    return created.json()["id"]


def test_check_expense_rejects_non_dict_body():
    with pytest.raises(ValueError):
        _check_expense("not a dict", ["Dev"])


def test_require_name_rejects_non_dict_body():
    with pytest.raises(ValueError):
        _require_name(["not", "a", "dict"])


def test_blank_payer_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _make_group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "   ", "amount": "30.00", "description": "x"},
    )
    assert response.status_code == 422


def test_non_string_description_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _make_group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Dev", "amount": "30.00", "description": 123, "participants": ["Dev"]},
    )
    assert response.status_code == 422


def test_empty_expense_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _make_group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Dev", "amount": "30.00", "description": "x", "participants": []},
    )
    assert response.status_code == 422


def test_non_list_expense_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _make_group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Dev", "amount": "30.00", "description": "x", "participants": "Dev"},
    )
    assert response.status_code == 422


def test_duplicate_expense_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    group_id = _make_group(client)
    response = client.post(
        f"/groups/{group_id}/expenses",
        json={"payer": "Dev", "amount": "30.00", "description": "x", "participants": ["Dev", "Dev"]},
    )
    assert response.status_code == 422


def test_summary_on_missing_group_is_404(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.get("/groups/9999/summary").status_code == 404


def test_group_missing_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.post("/groups", json={"name": "Trip"}).status_code == 422


def test_group_empty_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.post("/groups", json={"name": "Trip", "participants": []}).status_code == 422


def test_group_non_list_participants_is_rejected(tmp_path, monkeypatch):
    client = _client(tmp_path, monkeypatch)
    assert client.post("/groups", json={"name": "Trip", "participants": "Dev"}).status_code == 422
