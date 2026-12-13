import os

from fastapi.testclient import TestClient

from app.config import currency_label, database_path
from app.currency_utils import as_money, round_rupees, to_float
from app.main import create_app
from app.models import expense_payload, group_payload, transfer_payload
from app.notifications import format_summary


def test_to_float_handles_currency_prefixes_and_numbers():
    assert to_float("Rs 100.00") == 100.0
    assert to_float("100.00") == 100.0
    assert to_float(50) == 50.0


def test_round_rupees_rounds_to_two_decimal_places():
    assert round_rupees("33.335") == 33.34


def test_as_money_always_returns_two_decimal_string():
    assert as_money(34) == "34.00"
    assert as_money("33.0") == "33.00"


def test_transfer_payload_shape():
    assert transfer_payload("A", "B", "1.00") == {"from": "A", "to": "B", "amount": "1.00"}


def test_group_payload_shape():
    payload = group_payload(7, "Trip", ["Asha", "Dev"])
    assert payload == {"id": 7, "name": "Trip", "participants": ["Asha", "Dev"]}


def test_expense_payload_shape():
    payload = expense_payload(3, "Asha", "50.00", "cab", ["Asha", "Dev"])
    assert payload == {
        "id": 3,
        "payer": "Asha",
        "amount": "50.00",
        "description": "cab",
        "participants": ["Asha", "Dev"],
    }


def test_format_summary_with_transfers_mentions_pays():
    transfers = [transfer_payload("Dev", "Asha", "34.00")]
    summary = format_summary("Trip", transfers)
    assert "pays" in summary


def test_format_summary_without_transfers_is_settled():
    summary = format_summary("Trip", [])
    assert summary.endswith("is settled")


def test_currency_label_default_is_rs(monkeypatch):
    monkeypatch.delenv("SPLITBILL_CURRENCY", raising=False)
    assert currency_label() == "Rs"


def test_currency_label_reads_env_override(monkeypatch):
    monkeypatch.setenv("SPLITBILL_CURRENCY", "INR")
    assert currency_label() == "INR"


def test_database_path_reads_env(monkeypatch, tmp_path):
    db_file = os.path.join(tmp_path, "test.db")
    monkeypatch.setenv("SPLITBILL_DB", db_file)
    assert database_path() == db_file


def test_summary_endpoint_reports_transfers(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups", json={"name": "Friday dinner", "participants": ["Dev", "Rhea", "Asha"]}
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "100.00",
            "description": "dinner",
            "participants": ["Dev", "Rhea", "Asha"],
        },
    )
    response = client.get(f"/groups/{group_id}/summary")
    assert response.status_code == 200
    assert "pays" in response.json()["summary"]


def test_summary_endpoint_reports_settled_when_paying_only_for_self(tmp_path, monkeypatch):
    monkeypatch.setenv("SPLITBILL_DB", os.path.join(tmp_path, "test.db"))
    client = TestClient(create_app())
    created = client.post(
        "/groups", json={"name": "Solo trip", "participants": ["Asha", "Dev"]}
    )
    group_id = created.json()["id"]
    client.post(
        f"/groups/{group_id}/expenses",
        json={
            "payer": "Asha",
            "amount": "20.00",
            "description": "snack",
            "participants": ["Asha"],
        },
    )
    response = client.get(f"/groups/{group_id}/summary")
    assert response.status_code == 200
    assert response.json()["summary"].endswith("is settled")


def test_demo_main_prints_settlement(capsys, monkeypatch):
    import app.demo as demo

    saved_db = os.environ.get("SPLITBILL_DB")
    try:
        demo.main()
        captured = capsys.readouterr()
        assert "pays Asha" in captured.out
    finally:
        if saved_db is None:
            monkeypatch.delenv("SPLITBILL_DB", raising=False)
        else:
            monkeypatch.setenv("SPLITBILL_DB", saved_db)
