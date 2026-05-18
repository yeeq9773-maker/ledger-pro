from datetime import datetime
from typing import Literal
from pydantic import BaseModel

AccountType = Literal["ASSET", "LIABILITY", "EQUITY", "REVENUE", "EXPENSE"]
CashFlowCat = Literal["OPERATING", "INVESTING", "FINANCING"]


class AccountCreate(BaseModel):
    code: str
    name: str
    type: AccountType
    cash_flow_category: CashFlowCat | None = None
    description: str | None = None


class AccountUpdate(BaseModel):
    name: str | None = None
    cash_flow_category: CashFlowCat | None = None
    description: str | None = None
    is_active: bool | None = None


class AccountOut(BaseModel):
    id: str
    code: str
    name: str
    type: str
    cash_flow_category: str | None
    description: str | None
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}
