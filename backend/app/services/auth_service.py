import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.user import RefreshToken
from app.core.config import settings
from app.core.security import verify_password, create_access_token
from app.services.user_service import get_user_by_email, get_user


class InvalidCredentials(Exception):
    pass


class InvalidRefreshToken(Exception):
    pass


def login(db: Session, email: str, password: str) -> tuple[str, str]:
    user = get_user_by_email(db, email)
    if not user or not verify_password(password, user.hashed_password):
        raise InvalidCredentials()
    access_token = create_access_token({"sub": user.id, "role": user.role})
    raw = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    rt = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )
    db.add(rt)
    db.commit()
    return access_token, raw


def refresh(db: Session, raw_token: str) -> str:
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    rt = db.scalar(select(RefreshToken).where(
        RefreshToken.token_hash == token_hash,
        RefreshToken.revoked == False,
        RefreshToken.expires_at > datetime.now(timezone.utc),
    ))
    if not rt:
        raise InvalidRefreshToken()
    user = get_user(db, rt.user_id)
    return create_access_token({"sub": user.id, "role": user.role})


def logout(db: Session, raw_token: str) -> None:
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    rt = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))
    if rt:
        rt.revoked = True
        db.commit()
