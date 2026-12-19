from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import admin_only, current_user
from ..models import User
from ..schemas import LoginIn, UserIn
from ..security import create_token, hash_password, verify_password

router = APIRouter(prefix="/api", tags=["auth"])


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "role": u.role}


@router.get("/auth/status")
def status(db: Session = Depends(get_db)):
    return {"needs_bootstrap": db.scalar(select(func.count(User.id))) == 0}


@router.post("/auth/bootstrap")
def bootstrap(body: UserIn, db: Session = Depends(get_db)):
    """Creates the very first admin. Disabled once any user exists."""
    if db.scalar(select(func.count(User.id))) > 0:
        raise HTTPException(403, "Setup already done. Ask an admin to create your account.")
    u = User(email=body.email.lower(), name=body.name, role="admin",
             password_hash=hash_password(body.password))
    db.add(u)
    db.commit()
    return {"token": create_token(u.id, u.role), "user": user_out(u)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    u = db.scalar(select(User).where(User.email == body.email.lower()))
    if not u or not verify_password(body.password, u.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(u.id, u.role), "user": user_out(u)}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return user_out(user)


@router.post("/users")
def create_user(body: UserIn, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    if db.scalar(select(User).where(User.email == body.email.lower())):
        raise HTTPException(409, "That email is already registered")
    u = User(email=body.email.lower(), name=body.name, role=body.role,
             password_hash=hash_password(body.password))
    db.add(u)
    db.commit()
    return user_out(u)


@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    return [user_out(u) for u in db.scalars(select(User).order_by(User.id))]
