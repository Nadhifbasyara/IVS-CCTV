from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.access import CurrentUser
from app.db import Db, commit_unique
from app.models import TelegramLink, User
from app.security import new_token
from app.telegram import LINK_LIFETIME, Bot, BotError

router = APIRouter(prefix="/api/me/telegram")


def _bot(request: Request) -> Bot | None:
    return request.app.state.bot


BotDep = Annotated[Bot | None, Depends(_bot)]


class TelegramOut(BaseModel):
    available: bool
    linked: bool
    enabled: bool


class TelegramChanges(BaseModel):
    enabled: bool


class LinkOut(BaseModel):
    url: str


def _out(user: User, bot: Bot | None) -> TelegramOut:
    return TelegramOut(
        available=bot is not None, linked=user.telegram_chat_id is not None, enabled=user.telegram_enabled
    )


def _forget_links(db: Session, user: User) -> None:
    db.execute(delete(TelegramLink).where(TelegramLink.user_id == user.id))


@router.get("")
def show(user: CurrentUser, bot: BotDep) -> TelegramOut:
    return _out(user, bot)


@router.post("/link")
def create_link(user: CurrentUser, bot: BotDep, db: Db) -> LinkOut:
    """Tautan baru membatalkan yang lama."""
    if bot is None:
        raise HTTPException(409, "Telegram belum disiapkan di server")
    db.commit()  # koneksi database tidak ditahan selama menunggu Telegram
    try:
        name = bot.username()
    except BotError:
        raise HTTPException(502, "Telegram tidak bisa dihubungi. Coba lagi nanti") from None
    code, code_hash = new_token()
    _forget_links(db, user)
    db.add(TelegramLink(code_hash=code_hash, user_id=user.id, expires_at=datetime.now(UTC) + LINK_LIFETIME))
    commit_unique(db, "Tautan sedang dibuat. Coba lagi")
    return LinkOut(url=f"https://t.me/{name}?start={code}")


@router.patch("")
def change(body: TelegramChanges, user: CurrentUser, bot: BotDep, db: Db) -> TelegramOut:
    user.telegram_enabled = body.enabled
    db.commit()
    return _out(user, bot)


@router.delete("", status_code=204)
def unlink(user: CurrentUser, db: Db) -> None:
    _forget_links(db, user)
    user.telegram_chat_id = None
    db.commit()
