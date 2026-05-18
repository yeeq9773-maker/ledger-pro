from sqlalchemy.orm import Session
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models.account import Account
from app.schemas.account import AccountCreate, AccountUpdate


class AccountNotFound(Exception):
    pass


class DuplicateAccountCode(Exception):
    pass


class AccountInUse(Exception):
    pass


def create_account(db: Session, data: AccountCreate) -> Account:
    if db.scalar(select(Account).where(Account.code == data.code)):
        raise DuplicateAccountCode(data.code)
    account = Account(**data.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def get_account(db: Session, account_id: str) -> Account:
    account = db.get(Account, account_id)
    if not account:
        raise AccountNotFound(account_id)
    return account


def list_accounts(db: Session) -> list[Account]:
    return list(db.scalars(select(Account).order_by(Account.code)))


def update_account(db: Session, account_id: str, data: AccountUpdate) -> Account:
    account = get_account(db, account_id)
    for field, value in data.model_dump(exclude_none=True).items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, account_id: str) -> None:
    account = get_account(db, account_id)
    db.delete(account)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AccountInUse(account_id)
