from datetime import UTC, datetime

from fastapi import APIRouter

from app.access import CurrentUser, get_store
from app.customers import Summary, summary
from app.db import Db

router = APIRouter(prefix="/api/stores/{store_id}/summary")


@router.get("")
def read_summary(store_id: int, user: CurrentUser, db: Db) -> Summary:
    store = get_store(db, user, store_id, manage=False)
    return summary(db, store, datetime.now(UTC))
