from datetime import date
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow
from app.services import report_service as rs

router = APIRouter(prefix="/reports", tags=["reports"])
_auth = Depends(get_current_user)


@router.get("/balance-sheet", response_model=BalanceSheet)
def balance_sheet_endpoint(
    date: date = Query(...), db: Session = Depends(get_db), _=_auth
):
    return rs.balance_sheet(db, date)


@router.get("/income-statement", response_model=IncomeStatement)
def income_statement_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.income_statement(db, start, end)


@router.get("/trial-balance", response_model=TrialBalance)
def trial_balance_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.trial_balance(db, start, end)


@router.get("/cash-flow", response_model=CashFlow)
def cash_flow_endpoint(
    start: date = Query(...), end: date = Query(...),
    db: Session = Depends(get_db), _=_auth,
):
    return rs.cash_flow(db, start, end)
