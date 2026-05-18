from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.account import AccountCreate, AccountOut, AccountUpdate
from app.services.account_service import (
    create_account,
    get_account,
    list_accounts,
    update_account,
    delete_account,
    AccountNotFound,
    DuplicateAccountCode,
    AccountInUse,
)

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("", response_model=list[AccountOut])
def list_accounts_endpoint(
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    return list_accounts(db)


@router.post("", response_model=AccountOut, status_code=201)
def create_account_endpoint(
    data: AccountCreate,
    db: Session = Depends(get_db),
    _=Depends(require_role(["admin", "accountant"])),
):
    try:
        return create_account(db, data)
    except DuplicateAccountCode:
        raise HTTPException(status_code=409, detail="Account code already exists")


@router.get("/{account_id}", response_model=AccountOut)
def get_account_endpoint(
    account_id: str,
    db: Session = Depends(get_db),
    _=Depends(get_current_user),
):
    try:
        return get_account(db, account_id)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")


@router.put("/{account_id}", response_model=AccountOut)
def update_account_endpoint(
    account_id: str,
    data: AccountUpdate,
    db: Session = Depends(get_db),
    _=Depends(require_role(["admin", "accountant"])),
):
    try:
        return update_account(db, account_id, data)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")


@router.delete("/{account_id}", status_code=204)
def delete_account_endpoint(
    account_id: str,
    db: Session = Depends(get_db),
    _=Depends(require_role(["admin"])),
):
    try:
        delete_account(db, account_id)
    except AccountNotFound:
        raise HTTPException(status_code=404, detail="Account not found")
    except AccountInUse:
        raise HTTPException(status_code=409, detail="Account has associated journal entries")
