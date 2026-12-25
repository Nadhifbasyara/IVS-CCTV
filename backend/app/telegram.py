"""Bot Telegram: menghubungkan akun dan mengirim antrean pesan alert.

URL Telegram memuat token, jadi yang dicatat hanya jenis kesalahannya.
"""

import logging
import threading
from collections.abc import Callable
from datetime import datetime, timedelta
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx2
from sqlalchemy import Engine, exists, select, update
from sqlalchemy.orm import Session

from app.db import open_session
from app.models import (
    Alert,
    AlertKind,
    AlertMessage,
    EndReason,
    MessageEvent,
    MessageStatus,
    Role,
    TelegramLink,
    User,
)
from app.security import hash_token

LINK_LIFETIME = timedelta(minutes=10)
GIVE_UP_AFTER = timedelta(minutes=15)
FIRST_RETRY_SECONDS, MAX_RETRY_SECONDS = 5, 60
SEND_SECONDS = 2
POLL_SECONDS = 25
BATCH = 50

LINK_EXPIRED = "Tautan ini tidak berlaku lagi. Buat tautan baru di halaman Akun."

log = logging.getLogger("uvicorn.error")
# Pada tingkat INFO, httpx2 mencatat URL lengkap setiap permintaan.
for _name in ("httpx2", "httpcore2"):
    logging.getLogger(_name).setLevel(logging.WARNING)


class BotError(Exception):
    """`permanent`: percuma dicoba lagi. `blocked`: pengguna memblokir bot."""

    def __init__(
        self, reason: str, *, retry_after: float | None = None, permanent: bool = False, blocked: bool = False
    ) -> None:
        super().__init__(reason)
        self.retry_after = retry_after
        self.permanent = permanent
        self.blocked = blocked


class Bot(Protocol):
    def username(self) -> str: ...
    def updates(self, offset: int | None) -> list[dict]: ...
    def send(self, chat_id: int, text: str) -> None: ...


class TelegramBot:
    def __init__(
        self, token: str, url: str = "https://api.telegram.org", transport: httpx2.BaseTransport | None = None
    ) -> None:
        self._http = httpx2.Client(base_url=f"{url}/bot{token}", timeout=10, transport=transport)
        self._username: str | None = None

    def _call(self, method: str, body: dict, wait: float = 10):
        try:
            response = self._http.post(f"/{method}", json=body, timeout=wait)
        except httpx2.HTTPError as error:
            raise BotError(type(error).__name__) from None
        try:
            answer = response.json()
        except ValueError:
            answer = {}
        if response.is_success and answer.get("ok"):
            return answer["result"]
        status = response.status_code
        raise BotError(
            f"status {status}",
            retry_after=answer.get("parameters", {}).get("retry_after"),
            permanent=status in (400, 403),
            blocked=status == 403,
        )

    def username(self) -> str:
        if self._username is None:
            self._username = self._call("getMe", {})["username"]
        return self._username

    def updates(self, offset: int | None) -> list[dict]:
        """Menunggu sampai ada pesan, paling lama POLL_SECONDS."""
        body = {"timeout": POLL_SECONDS, "allowed_updates": ["message"]}
        if offset is not None:
            body["offset"] = offset
        return self._call("getUpdates", body, wait=POLL_SECONDS + 10)

    def send(self, chat_id: int, text: str) -> None:
        self._call("sendMessage", {"chat_id": chat_id, "text": text})


def handle_update(db: Session, bot: Bot, update: dict, now: datetime) -> None:
    """Hanya mengenali /start dengan kode, di chat pribadi."""
    message = update.get("message", {})
    chat = message.get("chat", {})
    command, _, code = message.get("text", "").partition(" ")
    if chat.get("type") != "private" or command != "/start":
        return
    link = db.get(TelegramLink, hash_token(code.strip()))
    if link is None or link.expires_at < now or not link.user.active:
        db.rollback()
        bot.send(chat["id"], LINK_EXPIRED)
        return
    user = link.user
    user.telegram_chat_id = chat["id"]
    db.delete(link)
    db.commit()
    then = (
        "Alert toko akan dikirim ke sini."
        if user.telegram_enabled
        else "Nyalakan notifikasi di halaman Akun untuk menerima alert."
    )
    bot.send(chat["id"], f"Telegram terhubung dengan akun {user.name}. {then}")


def _may_receive(user: User, alert: Alert) -> bool:
    return (
        user.active
        and user.telegram_enabled
        and user.telegram_chat_id is not None
        and (user.role is Role.superadmin or user.store_id == alert.store_id)
    )


def queue_messages(db: Session, alert: Alert, event: MessageEvent, now: datetime) -> None:
    """Pemanggil yang melakukan commit."""
    if event is MessageEvent.opened:
        linked = select(User).where(User.active, User.telegram_enabled, User.telegram_chat_id.is_not(None))
        users = [user.id for user in db.scalars(linked) if _may_receive(user, alert)]
    elif alert.end_reason in (EndReason.filled, EndReason.online, EndReason.normal):
        # Yang masih menunggu ikut diantrekan. Pesannya baru dikirim setelah pesan pembukanya sampai.
        users = db.scalars(
            select(AlertMessage.user_id).where(
                AlertMessage.alert_id == alert.id,
                AlertMessage.event == MessageEvent.opened,
                AlertMessage.status != MessageStatus.failed,
            )
        )
    else:
        return
    db.add_all(
        AlertMessage(alert_id=alert.id, user_id=user_id, event=event, created_at=now, next_try_at=now)
        for user_id in users
    )


def message_text(alert: Alert, event: str) -> str:
    since = f"{alert.started_at.astimezone(ZoneInfo(alert.store.timezone)):%H.%M}"

    def minutes(until: datetime | None) -> int:
        return int(((until or alert.opened_at) - alert.started_at).total_seconds() // 60)

    if alert.kind is AlertKind.area_empty:
        if event == MessageEvent.opened:
            text = f"{alert.subject} kosong {minutes(alert.opened_at)} menit, sejak {since}"
        else:
            text = f"{alert.subject} terisi kembali, kosong selama {minutes(alert.ended_at)} menit"
    elif alert.kind is AlertKind.queue_long:
        name = alert.subject if alert.subject.lower().startswith("antrean") else f"Antrean {alert.subject}"
        if event == MessageEvent.opened:
            text = f"{name} {alert.people} orang, sejak {since}"
        else:
            text = f"{name} kembali normal setelah {minutes(alert.ended_at)} menit"
    else:
        name = alert.subject if alert.subject.lower().startswith("kamera") else f"Kamera {alert.subject}"
        if event == MessageEvent.opened:
            text = f"{name} terputus sejak {since}"
        else:
            text = f"{name} tersambung lagi, terputus selama {minutes(alert.ended_at)} menit"
    return f"{'[Data contoh] ' if alert.sample else ''}[{alert.store.name}] {text}"


def _opening_status(db: Session, message: AlertMessage) -> MessageStatus | None:
    return db.scalar(
        select(AlertMessage.status).where(
            AlertMessage.alert_id == message.alert_id,
            AlertMessage.user_id == message.user_id,
            AlertMessage.event == MessageEvent.opened,
        )
    )


def _chat_already_got(db: Session, message: AlertMessage, chat_id: int) -> bool:
    same = select(AlertMessage.id).join(User).where(
        AlertMessage.alert_id == message.alert_id,
        AlertMessage.event == message.event,
        AlertMessage.status == MessageStatus.sent,
        User.telegram_chat_id == chat_id,
    )
    return bool(db.scalar(select(exists(same))))


def send_pending(db: Session, bot: Bot, now: datetime) -> None:
    query = select(AlertMessage).where(AlertMessage.status == MessageStatus.pending, AlertMessage.next_try_at <= now)
    for message in list(db.scalars(query.order_by(AlertMessage.id).limit(BATCH))):
        user, alert = message.user, message.alert
        # Haknya bisa dicabut setelah pesan diantrekan.
        db.refresh(user)
        chat_id = user.telegram_chat_id
        if now - message.created_at > GIVE_UP_AFTER or chat_id is None or not _may_receive(user, alert):
            message.status = MessageStatus.failed
            db.commit()
            continue
        if message.event is MessageEvent.ended:
            opening = _opening_status(db, message)
            if opening is MessageStatus.pending:
                continue
            if opening is not MessageStatus.sent:
                message.status = MessageStatus.failed
                db.commit()
                continue
        if _chat_already_got(db, message, chat_id):
            message.status, message.sent_at = MessageStatus.sent, now
            db.commit()
            continue
        text = message_text(alert, message.event)
        db.commit()  # koneksi database tidak ditahan selama menunggu Telegram
        try:
            bot.send(chat_id, text)
        except BotError as error:
            log.warning("pesan Telegram %d gagal: %s", message.id, error)
            message.attempts += 1
            if error.blocked:
                db.execute(update(User).where(User.telegram_chat_id == chat_id).values(telegram_chat_id=None))
            if error.permanent:
                message.status = MessageStatus.failed
                db.commit()
                continue
            delay = min(FIRST_RETRY_SECONDS * 2 ** min(message.attempts - 1, 10), MAX_RETRY_SECONDS)
            message.next_try_at = now + timedelta(seconds=error.retry_after or delay)
            db.commit()
            # Biasanya internet putus, jadi sisanya dicoba di putaran berikutnya.
            return
        message.status, message.sent_at = MessageStatus.sent, now
        message.attempts += 1
        db.commit()


def receive_forever(bot: Bot, engine: Engine, stop: threading.Event, clock: Callable[[], datetime]) -> None:
    """Dijalankan di thread sendiri, karena setiap permintaan menunggu sampai POLL_SECONDS."""
    offset: int | None = None
    while not stop.is_set():
        try:
            for item in bot.updates(offset):
                offset = item["update_id"] + 1
                with open_session(engine) as db:
                    handle_update(db, bot, item, clock())
        except Exception as error:
            reason = str(error) if isinstance(error, BotError) else type(error).__name__
            log.warning("pesan Telegram tidak bisa diterima: %s", reason)
            stop.wait(FIRST_RETRY_SECONDS)
