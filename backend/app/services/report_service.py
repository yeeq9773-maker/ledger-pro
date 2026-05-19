from datetime import date
from decimal import Decimal
from sqlalchemy.orm import Session
from sqlalchemy import select, func
from app.models.account import Account
from app.models.journal_entry import JournalEntry, JournalEntryLine
from app.schemas.report import (
    AccountBalance, BalanceSheet, IncomeStatement,
    TrialBalanceRow, TrialBalance, CashFlowRow, CashFlowSection, CashFlow,
)


def _balances(
    db: Session,
    types: list[str],
    as_of: date | None = None,
    start: date | None = None,
    end: date | None = None,
) -> list[AccountBalance]:
    q = (
        select(
            Account.id, Account.code, Account.name, Account.type,
            func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
            func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"),
        )
        .outerjoin(JournalEntryLine, JournalEntryLine.account_id == Account.id)
        .outerjoin(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
        .where(Account.type.in_(types))
        .group_by(Account.id, Account.code, Account.name, Account.type)
    )
    if as_of is not None:
        q = q.where((JournalEntry.date <= as_of) | (JournalEntry.id == None))  # noqa: E711
    if start is not None:
        q = q.where((JournalEntry.date >= start) | (JournalEntry.id == None))  # noqa: E711
    if end is not None:
        q = q.where((JournalEntry.date <= end) | (JournalEntry.id == None))  # noqa: E711

    result = []
    for r in db.execute(q).all():
        td, tc = Decimal(str(r.td)), Decimal(str(r.tc))
        balance = (td - tc) if r.type in ("ASSET", "EXPENSE") else (tc - td)
        result.append(AccountBalance(
            account_id=r.id, account_code=r.code, account_name=r.name, balance=balance
        ))
    return result


def balance_sheet(db: Session, as_of: date) -> BalanceSheet:
    assets = _balances(db, ["ASSET"], as_of=as_of)
    liabilities = _balances(db, ["LIABILITY"], as_of=as_of)
    equity_accts = _balances(db, ["EQUITY"], as_of=as_of)
    revenue = _balances(db, ["REVENUE"], as_of=as_of)
    expenses = _balances(db, ["EXPENSE"], as_of=as_of)
    retained = sum(r.balance for r in revenue) - sum(r.balance for r in expenses)
    total_assets = sum(r.balance for r in assets)
    total_liabilities = sum(r.balance for r in liabilities)
    total_equity = sum(r.balance for r in equity_accts) + retained
    return BalanceSheet(
        as_of=as_of,
        assets=assets,
        liabilities=liabilities,
        equity=equity_accts,
        total_assets=total_assets,
        total_liabilities=total_liabilities,
        total_equity=total_equity,
    )


def income_statement(db: Session, start: date, end: date) -> IncomeStatement:
    revenue = _balances(db, ["REVENUE"], start=start, end=end)
    expenses = _balances(db, ["EXPENSE"], start=start, end=end)
    total_r = sum(r.balance for r in revenue)
    total_e = sum(r.balance for r in expenses)
    return IncomeStatement(
        start=start, end=end,
        revenue=revenue, expenses=expenses,
        total_revenue=total_r, total_expenses=total_e,
        net_income=total_r - total_e,
    )


def trial_balance(db: Session, start: date, end: date) -> TrialBalance:
    q = (
        select(
            Account.id, Account.code, Account.name,
            func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
            func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"),
        )
        .outerjoin(JournalEntryLine, JournalEntryLine.account_id == Account.id)
        .outerjoin(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
        .where((JournalEntry.date >= start) | (JournalEntry.id == None))  # noqa: E711
        .where((JournalEntry.date <= end) | (JournalEntry.id == None))  # noqa: E711
        .group_by(Account.id, Account.code, Account.name)
    )
    rows = db.execute(q).all()
    tb_rows = [
        TrialBalanceRow(
            account_id=r.id, account_code=r.code, account_name=r.name,
            total_debit=Decimal(str(r.td)), total_credit=Decimal(str(r.tc)),
        )
        for r in rows
    ]
    return TrialBalance(
        start=start, end=end, rows=tb_rows,
        total_debit=sum(r.total_debit for r in tb_rows),
        total_credit=sum(r.total_credit for r in tb_rows),
    )


def cash_flow(db: Session, start: date, end: date) -> CashFlow:
    sections = {}
    for cat in ("OPERATING", "INVESTING", "FINANCING"):
        q = (
            select(
                Account.id, Account.code, Account.name,
                func.coalesce(func.sum(JournalEntryLine.debit), 0).label("td"),
                func.coalesce(func.sum(JournalEntryLine.credit), 0).label("tc"),
            )
            .join(JournalEntryLine, JournalEntryLine.account_id == Account.id)
            .join(JournalEntry, JournalEntry.id == JournalEntryLine.journal_entry_id)
            .where(Account.cash_flow_category == cat)
            .where(JournalEntry.date >= start, JournalEntry.date <= end)
            .group_by(Account.id, Account.code, Account.name)
        )
        rows = db.execute(q).all()
        cf_rows = [
            CashFlowRow(
                account_id=r.id, account_code=r.code, account_name=r.name,
                net_amount=Decimal(str(r.td)) - Decimal(str(r.tc)),
            )
            for r in rows
        ]
        sections[cat.lower()] = CashFlowSection(
            category=cat, rows=cf_rows, total=sum(r.net_amount for r in cf_rows)
        )
    net = sections["operating"].total + sections["investing"].total + sections["financing"].total
    return CashFlow(start=start, end=end, **sections, net_change=net)
