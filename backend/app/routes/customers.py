from datetime import UTC, datetime

from fastapi import APIRouter

from app.access import CurrentUser, get_camera, get_store
from app.customers import Customers, Heat, customers, heatmap
from app.db import Db
from app.fields import Day

router = APIRouter(prefix="/api")


@router.get("/stores/{store_id}/customers")
def read_customers(store_id: int, user: CurrentUser, db: Db, day: Day) -> Customers:
    store = get_store(db, user, store_id, manage=True)
    return customers(db, store, day, datetime.now(UTC))


@router.get("/cameras/{camera_id}/heatmap")
def read_heatmap(camera_id: int, user: CurrentUser, db: Db, day: Day) -> Heat:
    return heatmap(db, get_camera(db, user, camera_id, manage=True), day)
