import pytest
from decimal import Decimal
from datetime import date
from app.schemas.journal_entry import JournalEntryCreate, JournalEntryLineCreate


def _make_entry(lines):
    return JournalEntryCreate(date=date(2026, 1, 1), description="Test", lines=lines)


def test_balanced_entry_is_valid():
    entry = _make_entry([
        JournalEntryLineCreate(account_id="a1", debit=Decimal("100")),
        JournalEntryLineCreate(account_id="a2", credit=Decimal("100")),
    ])
    assert entry.lines[0].debit == Decimal("100")


def test_imbalanced_entry_raises():
    with pytest.raises(Exception, match="must equal"):
        _make_entry([
            JournalEntryLineCreate(account_id="a1", debit=Decimal("100")),
            JournalEntryLineCreate(account_id="a2", credit=Decimal("50")),
        ])


def test_single_line_raises():
    with pytest.raises(Exception, match="at least 2"):
        _make_entry([JournalEntryLineCreate(account_id="a1", debit=Decimal("100"))])
