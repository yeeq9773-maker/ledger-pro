from datetime import date
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.journal_entry import JournalEntry
from app.schemas.report import DashboardOut, RecentEntry
from app.services import report_service as rs

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), _=Depends(get_current_user)):
    today = date.today()
    bs = rs.balance_sheet(db, today)
    month_start = today.replace(day=1)
    is_ = rs.income_statement(db, month_start, today)
    recent = db.scalars(
        select(JournalEntry).order_by(JournalEntry.date.desc()).limit(10)
    ).all()
    return DashboardOut(
        total_assets=bs.total_assets,
        total_liabilities=bs.total_liabilities,
        equity=bs.total_equity,
        net_income_current_month=is_.net_income,
        recent_entries=[
            RecentEntry(id=e.id, date=e.date, description=e.description, reference=e.reference)
            for e in recent
        ],
    )
