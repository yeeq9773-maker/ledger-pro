import pytest
from decimal import Decimal
from datetime import date
from app.models.account import Account
from app.models.journal_entry import JournalEntry, JournalEntryLine


def _seed(db, admin_client):
    """Create accounts and one balanced journal entry for Jan 2026."""
    cash = Account(code="1000", name="Cash", type="ASSET", cash_flow_category="OPERATING")
    revenue = Account(code="4000", name="Sales Revenue", type="REVENUE")
    expense = Account(code="5000", name="Operating Expense", type="EXPENSE", cash_flow_category="OPERATING")
    equity = Account(code="3000", name="Owner Equity", type="EQUITY")
    for acct in (cash, revenue, expense, equity):
        db.add(acct)
    db.flush()

    from app.models.user import User
    user = db.query(User).filter(User.email == "admin@test.com").first()

    entry = JournalEntry(
        date=date(2026, 1, 15),
        description="Revenue recognition",
        created_by=user.id,
    )
    db.add(entry)
    db.flush()

    db.add(JournalEntryLine(journal_entry_id=entry.id, account_id=cash.id,
                             debit=Decimal("400.00"), credit=Decimal("0")))
    db.add(JournalEntryLine(journal_entry_id=entry.id, account_id=revenue.id,
                             debit=Decimal("0"), credit=Decimal("400.00")))
    db.commit()

    return {"cash": cash, "revenue": revenue, "expense": expense, "equity": equity}


@pytest.fixture
def seeded(db, admin_client):
    return _seed(db, admin_client)


def test_income_statement(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/income-statement",
        params={"start": "2026-01-01", "end": "2026-01-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["total_revenue"]) == Decimal("400.00")
    assert Decimal(body["net_income"]) == Decimal("400.00")


def test_balance_sheet(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/balance-sheet",
        params={"date": "2026-01-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["total_assets"]) == Decimal("400.00")


def test_trial_balance_totals_match(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/trial-balance",
        params={"start": "2026-01-01", "end": "2026-01-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["total_debit"]) == Decimal(body["total_credit"])


def test_cash_flow(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/cash-flow",
        params={"start": "2026-01-01", "end": "2026-01-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert "net_change" in body
    assert Decimal(body["operating"]["total"]) == Decimal("400.00")


def test_viewer_can_read_reports(viewer_client, admin_client, seeded):
    resp = viewer_client.get(
        "/api/v1/reports/income-statement",
        params={"start": "2026-01-01", "end": "2026-01-31"},
    )
    assert resp.status_code == 200


def test_unauthenticated_denied(client):
    resp = client.get(
        "/api/v1/reports/income-statement",
        params={"start": "2026-01-01", "end": "2026-01-31"},
    )
    assert resp.status_code in (401, 403)


def test_income_statement_empty_range(admin_client):
    resp = admin_client.get(
        "/api/v1/reports/income-statement",
        params={"start": "2025-01-01", "end": "2025-01-31"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert Decimal(body["net_income"]) == Decimal("0")


def test_balance_sheet_fields(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/balance-sheet",
        params={"date": "2026-01-31"},
    )
    body = resp.json()
    assert "assets" in body
    assert "liabilities" in body
    assert "equity" in body
    assert "total_assets" in body
    assert "total_liabilities" in body
    assert "total_equity" in body


def test_trial_balance_missing_params(admin_client):
    resp = admin_client.get("/api/v1/reports/trial-balance", params={"start": "2026-01-01"})
    assert resp.status_code == 422


# --- Export tests (Task 9) ---

def test_balance_sheet_pdf_export(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/balance-sheet/export",
        params={"date": "2026-01-31", "format": "pdf"},
    )
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "application/pdf"
    assert resp.content[:4] == b"%PDF"


def test_income_statement_excel_export(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/income-statement/export",
        params={"start": "2026-01-01", "end": "2026-01-31", "format": "excel"},
    )
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]


def test_viewer_cannot_export(viewer_client, admin_client, seeded):
    resp = viewer_client.get(
        "/api/v1/reports/balance-sheet/export",
        params={"date": "2026-01-31", "format": "pdf"},
    )
    assert resp.status_code == 403


def test_trial_balance_pdf_export(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/trial-balance/export",
        params={"start": "2026-01-01", "end": "2026-01-31", "format": "pdf"},
    )
    assert resp.status_code == 200
    assert resp.content[:4] == b"%PDF"


def test_cash_flow_excel_export(admin_client, seeded):
    resp = admin_client.get(
        "/api/v1/reports/cash-flow/export",
        params={"start": "2026-01-01", "end": "2026-01-31", "format": "excel"},
    )
    assert resp.status_code == 200
    assert "spreadsheetml" in resp.headers["content-type"]


# --- Dashboard tests (Task 10) ---

def test_dashboard(admin_client, seeded):
    resp = admin_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
    body = resp.json()
    assert "total_assets" in body
    assert "total_liabilities" in body
    assert "equity" in body
    assert "net_income_current_month" in body
    assert isinstance(body["recent_entries"], list)


def test_viewer_can_access_dashboard(viewer_client, admin_client, seeded):
    resp = viewer_client.get("/api/v1/dashboard")
    assert resp.status_code == 200
