from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User
from app.schemas.auth import LoginRequest, TokenResponse, UserOut
from app.utils.security import create_access_token, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


def _user_out(user: User) -> UserOut:
    return UserOut(id=user.id, username=user.username, email=user.email, roles=user.role_list())


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    ident = payload.username.strip()
    user = db.query(User).filter(
        or_(User.username == ident, User.email == ident.lower())
    ).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        # Same message for unknown user and wrong password — no user enumeration
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid username/email or password")
    token = create_access_token(user.id, user.username, user.role_list())
    return TokenResponse(access_token=token, user=_user_out(user))


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return _user_out(user)
