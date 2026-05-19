from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.accounts import router as accounts_router
from app.api.v1.journal_entries import router as journal_router
from app.api.v1.reports import router as reports_router
from app.api.v1.dashboard import router as dashboard_router

router = APIRouter()
router.include_router(auth_router)
router.include_router(users_router)
router.include_router(accounts_router)
router.include_router(journal_router)
router.include_router(reports_router)
router.include_router(dashboard_router)
