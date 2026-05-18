from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.journal_entry import JournalEntry, JournalEntryLine
from app.schemas.journal_entry import JournalEntryCreate


class JournalEntryNotFound(Exception):
    pass


def create_entry(db: Session, data: JournalEntryCreate, user_id: str) -> JournalEntry:
    entry = JournalEntry(
        date=data.date,
        description=data.description,
        reference=data.reference,
        created_by=user_id,
    )
    db.add(entry)
    db.flush()
    for line in data.lines:
        db.add(JournalEntryLine(
            journal_entry_id=entry.id,
            account_id=line.account_id,
            debit=line.debit,
            credit=line.credit,
        ))
    db.commit()
    db.refresh(entry)
    return entry


def get_entry(db: Session, entry_id: str) -> JournalEntry:
    entry = db.get(JournalEntry, entry_id)
    if not entry:
        raise JournalEntryNotFound(entry_id)
    return entry


def list_entries(db: Session, skip: int = 0, limit: int = 50) -> list[JournalEntry]:
    return list(db.scalars(
        select(JournalEntry).order_by(JournalEntry.date.desc()).offset(skip).limit(limit)
    ))


def delete_entry(db: Session, entry_id: str) -> None:
    entry = get_entry(db, entry_id)
    db.delete(entry)
    db.commit()
