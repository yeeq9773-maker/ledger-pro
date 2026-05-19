from datetime import date
from typing import Literal
from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.schemas.report import BalanceSheet, IncomeStatement, TrialBalance, CashFlow
from app.services import report_service as rs
from app.services.export_service import REPORT_EXPORTERS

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


_export_roles = Depends(require_role(["admin", "accountant"]))

MEDIA_TYPES = {
    "pdf": ("application/pdf", ".pdf"),
    "excel": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
}


def _export_response(data: bytes, fmt: str, name: str) -> Response:
    media_type, ext = MEDIA_TYPES[fmt]
    return Response(
        content=data,
        media_type=media_type,
        headers={"Content-Disposition": f"attachment; filename={name}{ext}"},
    )


@router.get("/balance-sheet/export")
def balance_sheet_export(
    date: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.balance_sheet(db, date)
    fn = REPORT_EXPORTERS[("balance-sheet", format)]
    return _export_response(fn(report), format, f"balance-sheet-{date}")


@router.get("/income-statement/export")
def income_statement_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.income_statement(db, start, end)
    fn = REPORT_EXPORTERS[("income-statement", format)]
    return _export_response(fn(report), format, f"income-statement-{start}-{end}")


@router.get("/trial-balance/export")
def trial_balance_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.trial_balance(db, start, end)
    fn = REPORT_EXPORTERS[("trial-balance", format)]
    return _export_response(fn(report), format, f"trial-balance-{start}-{end}")


@router.get("/cash-flow/export")
def cash_flow_export(
    start: date = Query(...), end: date = Query(...),
    format: Literal["pdf", "excel"] = Query("pdf"),
    db: Session = Depends(get_db),
    _=_export_roles,
):
    report = rs.cash_flow(db, start, end)
    fn = REPORT_EXPORTERS[("cash-flow", format)]
    return _export_response(fn(report), format, f"cash-flow-{start}-{end}")
