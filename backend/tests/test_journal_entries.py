import pytest
from decimal import Decimal


def _seed_accounts(admin_client):
    cash = admin_client.post("/api/v1/accounts",
        json={"code": "1000", "name": "Cash", "type": "ASSET"}).json()
    revenue = admin_client.post("/api/v1/accounts",
        json={"code": "4000", "name": "Sales Revenue", "type": "REVENUE"}).json()
    return cash["id"], revenue["id"]


def _balanced_entry(cash_id, revenue_id, amount="100.00"):
    return {
        "date": "2026-01-15",
        "description": "Cash sale",
        "lines": [
            {"account_id": cash_id, "debit": amount, "credit": "0"},
            {"account_id": revenue_id, "debit": "0", "credit": amount},
        ],
    }


def test_create_journal_entry(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    resp = admin_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["lines"]) == 2


def test_imbalanced_entry_rejected(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    bad = _balanced_entry(cash_id, rev_id)
    bad["lines"][0]["debit"] = "150.00"
    resp = admin_client.post("/api/v1/journal-entries", json=bad)
    assert resp.status_code == 422


def test_single_line_entry_rejected(admin_client):
    cash_id, _ = _seed_accounts(admin_client)
    resp = admin_client.post("/api/v1/journal-entries", json={
        "date": "2026-01-15",
        "description": "Bad",
        "lines": [{"account_id": cash_id, "debit": "100", "credit": "0"}],
    })
    assert resp.status_code == 422


def test_viewer_cannot_create_entry(viewer_client, admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    resp = viewer_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    assert resp.status_code == 403


def test_list_journal_entries(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    admin_client.post("/api/v1/journal-entries", json=_balanced_entry(cash_id, rev_id))
    resp = admin_client.get("/api/v1/journal-entries")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_viewer_can_list_entries(viewer_client):
    resp = viewer_client.get("/api/v1/journal-entries")
    assert resp.status_code == 200


def test_only_admin_can_delete_entry(accountant_client, admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    entry = admin_client.post("/api/v1/journal-entries",
        json=_balanced_entry(cash_id, rev_id)).json()
    resp = accountant_client.delete(f"/api/v1/journal-entries/{entry['id']}")
    assert resp.status_code == 403


def test_get_nonexistent_entry(admin_client):
    resp = admin_client.get("/api/v1/journal-entries/bad-id")
    assert resp.status_code == 404


def test_admin_can_delete_entry(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    entry = admin_client.post("/api/v1/journal-entries",
        json=_balanced_entry(cash_id, rev_id)).json()
    resp = admin_client.delete(f"/api/v1/journal-entries/{entry['id']}")
    assert resp.status_code == 204


def test_zero_zero_line_rejected(admin_client):
    cash_id, rev_id = _seed_accounts(admin_client)
    resp = admin_client.post("/api/v1/journal-entries", json={
        "date": "2026-01-15",
        "description": "Bad",
        "lines": [
            {"account_id": cash_id, "debit": "0", "credit": "0"},
            {"account_id": rev_id, "debit": "0", "credit": "0"},
        ],
    })
    assert resp.status_code == 422
