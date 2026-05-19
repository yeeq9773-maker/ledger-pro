from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.deps import get_current_user, require_role
from app.models.user import User
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services.user_service import (
    create_user,
    get_user,
    list_users,
    update_user,
    delete_user,
    EmailAlreadyExists,
    UserNotFound,
)

router = APIRouter(prefix="/users", tags=["users"])
_admin = Depends(require_role(["admin"]))


@router.get("", response_model=list[UserOut])
def list_users_endpoint(db: Session = Depends(get_db), _=_admin):
    return list_users(db)


@router.post("", response_model=UserOut, status_code=201)
def create_user_endpoint(data: UserCreate, db: Session = Depends(get_db), _=_admin):
    try:
        return create_user(db, data)
    except EmailAlreadyExists:
        raise HTTPException(status_code=409, detail="Email already in use")


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    return current_user


@router.get("/{user_id}", response_model=UserOut)
def get_user_endpoint(
    user_id: str,
    db: Session = Depends(get_db),
    current=Depends(get_current_user),
):
    if current.role != "admin" and current.id != user_id:
        raise HTTPException(status_code=403, detail="Insufficient permissions")
    try:
        return get_user(db, user_id)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")


@router.put("/{user_id}", response_model=UserOut)
def update_user_endpoint(
    user_id: str,
    data: UserUpdate,
    db: Session = Depends(get_db),
    _=_admin,
):
    try:
        return update_user(db, user_id, data)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")
    except EmailAlreadyExists:
        raise HTTPException(status_code=409, detail="Email already in use")


@router.delete("/{user_id}", status_code=204)
def delete_user_endpoint(
    user_id: str,
    db: Session = Depends(get_db),
    _=_admin,
):
    try:
        delete_user(db, user_id)
    except UserNotFound:
        raise HTTPException(status_code=404, detail="User not found")
