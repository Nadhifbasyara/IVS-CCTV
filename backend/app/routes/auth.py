from datetime import UTC, datetime, time, timedelta

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy import delete, func, select

from app.access import SESSION_COOKIE, CurrentSession, CurrentUser, end_sessions
from app.db import Db
from app.fields import NewPassword
from app.models import LoginAttempt, LoginSession, Role, User
from app.security import DUMMY_HASH, hash_password, new_token, verify_password
from app.viewers import ViewersDep

SESSION_LIFETIME = timedelta(days=30)
MAX_ATTEMPTS = 5
ATTEMPT_WINDOW = timedelta(minutes=15)

router = APIRouter(prefix="/api")


class LoginIn(BaseModel):
    username: str
    password: str


class PasswordIn(BaseModel):
    current: str
    new: NewPassword


class StoreRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    opens_at: time | None
    closes_at: time | None
    timezone: str


class Me(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    username: str
    role: Role
    store: StoreRef | None


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Db) -> Me:
    username = body.username.strip().lower()
    ip = request.client.host if request.client else ""
    now = datetime.now(UTC)
    mine = (LoginAttempt.username == username) & (LoginAttempt.ip == ip)

    failed = db.scalar(select(func.count()).where(mine, LoginAttempt.at > now - ATTEMPT_WINDOW))
    if failed >= MAX_ATTEMPTS:
        raise HTTPException(429, "Terlalu banyak percobaan. Coba lagi dalam 15 menit")

    user = db.scalar(select(User).where(User.username == username))
    correct = verify_password(user.password_hash if user else DUMMY_HASH, body.password)
    if not (user and correct and user.active and (user.store is None or user.store.active)):
        db.add(LoginAttempt(username=username, ip=ip, at=now))
        db.commit()
        raise HTTPException(401, "Username atau kata sandi salah")

    token, token_hash = new_token()
    db.execute(delete(LoginAttempt).where(mine | (LoginAttempt.at < now - ATTEMPT_WINDOW)))
    db.execute(delete(LoginSession).where(LoginSession.expires_at < now))
    db.add(LoginSession(token_hash=token_hash, user_id=user.id, expires_at=now + SESSION_LIFETIME))
    db.commit()
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_LIFETIME.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=request.app.state.settings.cookie_secure,
    )
    return Me.model_validate(user)


@router.post("/logout", status_code=204)
def logout(session: CurrentSession, response: Response, db: Db, viewers: ViewersDep) -> None:
    db.delete(session)
    db.commit()
    viewers.disconnect([session.token_hash])
    response.delete_cookie(SESSION_COOKIE)


@router.get("/me")
def me(user: CurrentUser) -> Me:
    return Me.model_validate(user)


@router.post("/me/password", status_code=204)
def change_password(body: PasswordIn, session: CurrentSession, db: Db, viewers: ViewersDep) -> None:
    user = session.user
    if not verify_password(user.password_hash, body.current):
        raise HTTPException(400, "Kata sandi sekarang salah")
    user.password_hash = hash_password(body.new)
    ended = end_sessions(db, user_id=user.id, except_hash=session.token_hash)
    db.commit()
    viewers.disconnect(ended)
