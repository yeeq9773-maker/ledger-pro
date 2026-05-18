from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.journal_entry import JournalEntryCreate, JournalEntryOut
from app.services.journal_service import (
    create_entry, get_entry, list_entries, delete_entry,
    JournalEntryNotFound,
)

router = APIRouter(prefix="/journal-entries", tags=["journal-entries"])

@router.get("", response_model=list[JournalEntryOut])
def list_entries_endpoint(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    return list_entries(db, skip=skip, limit=limit)

@router.post("", response_model=JournalEntryOut, status_code=201)
def create_entry_endpoint(
    data: JournalEntryCreate,
    db: Session = Depends(get_db),
    current=Depends(require_role(["admin", "accountant"])),
):
    try:
        return create_entry(db, data, current.id)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail="Invalid account reference or data conflict")

@router.get("/{entry_id}", response_model=JournalEntryOut)
def get_entry_endpoint(entry_id: str, db: Session = Depends(get_db), _=Depends(get_current_user)):
    try:
        return get_entry(db, entry_id)
    except JournalEntryNotFound:
        raise HTTPException(status_code=404, detail="Journal entry not found")

@router.delete("/{entry_id}", status_code=204)
def delete_entry_endpoint(entry_id: str, db: Session = Depends(get_db),
                           _=Depends(require_role(["admin"]))):
    try:
        delete_entry(db, entry_id)
    except JournalEntryNotFound:
        raise HTTPException(status_code=404, detail="Journal entry not found")
