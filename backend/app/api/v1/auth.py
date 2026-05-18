from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user
from app.schemas.token import LoginRequest, TokenPair, RefreshRequest, AccessToken
from app.services.auth_service import login, refresh, logout, InvalidCredentials, InvalidRefreshToken

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenPair)
def login_endpoint(data: LoginRequest, db: Session = Depends(get_db)):
    try:
        access_token, raw_refresh = login(db, data.email, data.password)
    except InvalidCredentials:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    return TokenPair(access_token=access_token, refresh_token=raw_refresh)


@router.post("/refresh", response_model=AccessToken)
def refresh_endpoint(data: RefreshRequest, db: Session = Depends(get_db)):
    try:
        access_token = refresh(db, data.refresh_token)
    except InvalidRefreshToken:
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")
    return AccessToken(access_token=access_token)


@router.post("/logout", status_code=204)
def logout_endpoint(data: RefreshRequest, db: Session = Depends(get_db), _=Depends(get_current_user)):
    logout(db, data.refresh_token)
