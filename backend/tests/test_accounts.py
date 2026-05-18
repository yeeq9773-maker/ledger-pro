import pytest

ASSET_ACCOUNT = {"code": "1000", "name": "Cash", "type": "ASSET"}


def test_create_account(admin_client):
    resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 201
    assert resp.json()["code"] == "1000"


def test_accountant_can_create_account(accountant_client):
    resp = accountant_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 201


def test_viewer_cannot_create_account(viewer_client):
    resp = viewer_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 403


def test_duplicate_code_returns_409(admin_client):
    admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    assert resp.status_code == 409


def test_list_accounts(admin_client):
    admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    resp = admin_client.get("/api/v1/accounts")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_viewer_can_list_accounts(viewer_client):
    resp = viewer_client.get("/api/v1/accounts")
    assert resp.status_code == 200


def test_update_account(admin_client):
    create_resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    acct_id = create_resp.json()["id"]
    resp = admin_client.put(f"/api/v1/accounts/{acct_id}", json={"name": "Bank Account"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Bank Account"


def test_only_admin_can_delete_account(accountant_client):
    resp = accountant_client.delete("/api/v1/accounts/some-id")
    assert resp.status_code == 403


def test_get_nonexistent_account(admin_client):
    resp = admin_client.get("/api/v1/accounts/bad-id")
    assert resp.status_code == 404


def test_delete_account(admin_client):
    create_resp = admin_client.post("/api/v1/accounts", json=ASSET_ACCOUNT)
    acct_id = create_resp.json()["id"]
    resp = admin_client.delete(f"/api/v1/accounts/{acct_id}")
    assert resp.status_code == 204


def test_delete_nonexistent_account(admin_client):
    resp = admin_client.delete("/api/v1/accounts/bad-id")
    assert resp.status_code == 404


def test_cannot_delete_account_with_journal_entries(admin_client, db):
    import uuid
    import datetime
    from decimal import Decimal
    from sqlalchemy import select
    from app.models.journal_entry import JournalEntry, JournalEntryLine
    from app.models.user import User

    # Create account via API
    resp = admin_client.post("/api/v1/accounts", json={"code": "9000", "name": "Test Account", "type": "ASSET"})
    assert resp.status_code == 201
    acct_id = resp.json()["id"]

    # Get the admin user from DB
    admin_user = db.scalar(select(User).where(User.email == "admin@test.com"))

    # Create a journal entry with a line referencing this account directly in DB
    entry = JournalEntry(
        id=str(uuid.uuid4()),
        date=datetime.date(2026, 1, 1),
        description="Test entry",
        created_by=admin_user.id,
    )
    db.add(entry)
    db.flush()
    line = JournalEntryLine(
        id=str(uuid.uuid4()),
        journal_entry_id=entry.id,
        account_id=acct_id,
        debit=Decimal("100"),
        credit=Decimal("0"),
    )
    db.add(line)
    db.commit()

    # Now try to delete the account — should get 409
    resp = admin_client.delete(f"/api/v1/accounts/{acct_id}")
    assert resp.status_code == 409
