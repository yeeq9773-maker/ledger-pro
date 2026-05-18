from datetime import date
from decimal import Decimal
from pydantic import BaseModel


class AccountBalance(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    balance: Decimal


class BalanceSheet(BaseModel):
    as_of: date
    assets: list[AccountBalance]
    liabilities: list[AccountBalance]
    equity: list[AccountBalance]
    total_assets: Decimal
    total_liabilities: Decimal
    total_equity: Decimal


class IncomeStatement(BaseModel):
    start: date
    end: date
    revenue: list[AccountBalance]
    expenses: list[AccountBalance]
    total_revenue: Decimal
    total_expenses: Decimal
    net_income: Decimal


class TrialBalanceRow(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    total_debit: Decimal
    total_credit: Decimal


class TrialBalance(BaseModel):
    start: date
    end: date
    rows: list[TrialBalanceRow]
    total_debit: Decimal
    total_credit: Decimal


class CashFlowRow(BaseModel):
    account_id: str
    account_code: str
    account_name: str
    net_amount: Decimal


class CashFlowSection(BaseModel):
    category: str
    rows: list[CashFlowRow]
    total: Decimal


class CashFlow(BaseModel):
    start: date
    end: date
    operating: CashFlowSection
    investing: CashFlowSection
    financing: CashFlowSection
    net_change: Decimal


class RecentEntry(BaseModel):
    id: str
    date: date
    description: str
    reference: str | None


class DashboardOut(BaseModel):
    total_assets: Decimal
    total_liabilities: Decimal
    equity: Decimal
    net_income_current_month: Decimal
    recent_entries: list[RecentEntry]
