from datetime import datetime, date
from decimal import Decimal
from pydantic import BaseModel, model_validator


class JournalEntryLineCreate(BaseModel):
    account_id: str
    debit: Decimal = Decimal("0")
    credit: Decimal = Decimal("0")

    @model_validator(mode="after")
    def validate_nonzero(self):
        if self.debit == 0 and self.credit == 0:
            raise ValueError("A line must have a non-zero debit or credit")
        return self


class JournalEntryCreate(BaseModel):
    date: date
    description: str
    reference: str | None = None
    lines: list[JournalEntryLineCreate]

    @model_validator(mode="after")
    def validate_balance(self):
        if len(self.lines) < 2:
            raise ValueError("Journal entry must have at least 2 lines")
        total_debit = sum(l.debit for l in self.lines)
        total_credit = sum(l.credit for l in self.lines)
        if total_debit != total_credit:
            raise ValueError(f"Debits ({total_debit}) must equal credits ({total_credit})")
        return self


class JournalEntryLineOut(BaseModel):
    id: str
    account_id: str
    debit: Decimal
    credit: Decimal
    model_config = {"from_attributes": True}


class JournalEntryOut(BaseModel):
    id: str
    date: date
    description: str
    reference: str | None
    created_by: str
    created_at: datetime
    lines: list[JournalEntryLineOut]
    model_config = {"from_attributes": True}
