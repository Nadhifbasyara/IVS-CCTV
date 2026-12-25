from datetime import UTC, datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, update

from app.access import CurrentUser, get_store
from app.db import Db
from app.models import Alert, AlertKind, AlertMessage, EndReason, MessageEvent, MessageStatus

PAGE = 50

router = APIRouter(prefix="/api/stores/{store_id}/alerts")


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: AlertKind
    subject: str
    camera_id: int | None
    sample: bool
    people: int | None
    started_at: datetime
    opened_at: datetime
    ended_at: datetime | None
    end_reason: EndReason | None
    read_at: datetime | None
    # Ada penerima yang pesannya sudah dicoba tetapi tidak sampai.
    telegram_failed: bool = False


class ReadUpTo(BaseModel):
    up_to: int = Field(ge=0, le=2**31 - 1)


@router.get("")
def list_alerts(
    store_id: int, user: CurrentUser, db: Db, open: bool = False, before: int | None = None
) -> list[AlertOut]:
    store = get_store(db, user, store_id, manage=False)
    query = select(Alert).where(Alert.store_id == store.id)
    if open:
        query = query.where(Alert.ended_at.is_(None))
    if before is not None:
        query = query.where(Alert.id < before)
    rows = [AlertOut.model_validate(alert) for alert in db.scalars(query.order_by(Alert.id.desc()).limit(PAGE))]
    failed = set(
        db.scalars(
            select(AlertMessage.alert_id).where(
                AlertMessage.alert_id.in_([row.id for row in rows]),
                AlertMessage.event == MessageEvent.opened,
                AlertMessage.status == MessageStatus.failed,
                # Yang belum pernah dicoba dibatalkan karena haknya dicabut.
                AlertMessage.attempts > 0,
            )
        )
    )
    for row in rows:
        row.telegram_failed = row.id in failed
    return rows


@router.get("/unread")
def count_unread(store_id: int, user: CurrentUser, db: Db) -> dict[str, int]:
    store = get_store(db, user, store_id, manage=False)
    query = select(func.count()).select_from(Alert).where(Alert.store_id == store.id, Alert.read_at.is_(None))
    return {"count": db.scalar(query) or 0}


@router.post("/read", status_code=204)
def mark_read(store_id: int, body: ReadUpTo, user: CurrentUser, db: Db) -> None:
    store = get_store(db, user, store_id, manage=True)
    unread = update(Alert).where(Alert.store_id == store.id, Alert.id <= body.up_to, Alert.read_at.is_(None))
    db.execute(unread.values(read_at=datetime.now(UTC)))
    db.commit()
