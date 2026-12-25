"""Membuat dan menutup alert dari periode area kerja, antrean, dan status kamera."""

from collections.abc import Iterable
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.duty import duty_at, zone_hours
from app.media import active_cameras
from app.models import (
    Alert,
    AlertKind,
    AreaStatus,
    Camera,
    CameraHour,
    EndReason,
    MessageEvent,
    VisitState,
    WorkAreaPeriod,
    Zone,
    ZoneKind,
    ZoneVisit,
)
from app.telegram import queue_messages

# Lebih lama dari ini tanpa frame berarti statusnya tidak diketahui.
FRESH_SECONDS = 10
# Lama kamera teramati hanya ditulis tiap 10 detik, jadi batasnya lebih longgar.
WATCHED_SECONDS = 25
CAMERA_OFFLINE_SECONDS = 60
# Antrean harus sepanjang ini selama ini, dan kembali pendek selama ini, supaya alertnya tidak kedap-kedip.
QUEUE_SECONDS = 30
CHECK_SECONDS = 2


def latest_period(db: Session, zone_id: int) -> WorkAreaPeriod | None:
    query = select(WorkAreaPeriod).where(WorkAreaPeriod.zone_id == zone_id)
    return db.scalar(query.order_by(WorkAreaPeriod.started_at.desc()).limit(1))


def is_fresh(record: WorkAreaPeriod | ZoneVisit, now: datetime) -> bool:
    return now - record.observed_at <= timedelta(seconds=FRESH_SECONDS)


def watched_cameras(db: Session, now: datetime) -> set[int]:
    """Kamera yang sedang diamati modul pelanggan."""
    since = now - timedelta(seconds=WATCHED_SECONDS)
    query = select(CameraHour.camera_id).where(
        CameraHour.hour >= now - timedelta(hours=2), CameraHour.observed_at >= since
    )
    return set(db.scalars(query))


def open_visits(db: Session, zone_ids: Iterable[int], now: datetime) -> dict[int, list[ZoneVisit]]:
    """Kunjungan yang masih berlangsung per zona, termasuk yang datanya baru saja berhenti.

    Yang sudah lama berhenti ditinggalkan mesin, misalnya karena zonanya digambar ulang."""
    query = select(ZoneVisit).where(
        ZoneVisit.zone_id.in_(zone_ids),
        ZoneVisit.state == VisitState.open,
        ZoneVisit.started_at >= now - timedelta(days=1),
        ZoneVisit.observed_at >= now - timedelta(seconds=WATCHED_SECONDS),
    )
    found: dict[int, list[ZoneVisit]] = {}
    for visit in db.scalars(query.order_by(ZoneVisit.started_at)):
        found.setdefault(visit.zone_id, []).append(visit)
    return found


def _open(db: Session, alert: Alert, *, notify: bool) -> None:
    db.add(alert)
    db.flush()
    if notify:
        queue_messages(db, alert, MessageEvent.opened, alert.opened_at)


def _close(db: Session, alert: Alert, reason: EndReason, ended_at: datetime, now: datetime, *, notify: bool) -> None:
    alert.end_reason, alert.ended_at = reason, max(ended_at, alert.started_at)
    db.flush()
    if notify:
        queue_messages(db, alert, MessageEvent.ended, now)


def _open_alerts(db: Session, kind: AlertKind) -> list[Alert]:
    return list(db.scalars(select(Alert).where(Alert.kind == kind, Alert.ended_at.is_(None)).order_by(Alert.id)))


def check_areas(db: Session, now: datetime, *, notify: bool = True) -> None:
    """`notify` mati jika Telegram tidak disiapkan."""
    cameras = [camera.id for camera in active_cameras(db)]
    zones = {
        zone.id: zone
        for zone in db.scalars(select(Zone).where(Zone.kind == ZoneKind.work_area, Zone.camera_id.in_(cameras)))
    }
    still_open = set()
    for alert in _open_alerts(db, AlertKind.area_empty):
        zone = zones.get(alert.zone_id)
        end = (EndReason.removed, now) if zone is None else _area_end(db, alert, zone, now)
        if end is None:
            still_open.add(alert.zone_id)
        else:
            _close(db, alert, *end, now, notify=notify)
    for zone in zones.values():
        if zone.id not in still_open:
            _open_if_empty(db, zone, now, notify=notify)
    db.commit()


def _area_end(db: Session, alert: Alert, zone: Zone, now: datetime) -> tuple[EndReason, datetime] | None:
    """Alasan dan waktu kejadian kosong berakhir, atau None jika masih berlangsung."""
    period = db.get(WorkAreaPeriod, alert.period_id) if alert.period_id else None
    if period is None:
        return EndReason.removed, now
    following = db.scalar(
        select(WorkAreaPeriod)
        .where(WorkAreaPeriod.zone_id == zone.id, WorkAreaPeriod.started_at > period.started_at)
        .order_by(WorkAreaPeriod.started_at)
        .limit(1)
    )
    end = None
    if following is not None and following.started_at == period.until_at:
        end = EndReason.filled, period.until_at
    elif following is not None or not is_fresh(period, now):
        end = EndReason.unknown, period.until_at
    duty = duty_at(alert.started_at, *zone_hours(zone), zone.camera.store.timezone)
    # Jam kerja bisa diubah selama alert terbuka, sampai awal kejadiannya tidak lagi termasuk.
    duty_end = duty[1] if duty else now
    if duty_end <= (end[1] if end else now):
        return EndReason.off_duty, duty_end
    return end


def _open_if_empty(db: Session, zone: Zone, now: datetime, *, notify: bool) -> None:
    period = latest_period(db, zone.id)
    if period is None or period.status is not AreaStatus.empty or not is_fresh(period, now):
        return
    duty = duty_at(now, *zone_hours(zone), zone.camera.store.timezone)
    if duty is None:
        return
    since = max(period.started_at, duty[0])
    if period.until_at - since < timedelta(minutes=zone.alert_after_minutes):
        return
    known = db.scalar(select(Alert).where(Alert.zone_id == zone.id, Alert.started_at == since).limit(1))
    if known is not None:
        # Database sempat mati, jadi periodenya terlihat berhenti padahal pengamatannya berlanjut.
        late = known.end_reason is EndReason.unknown and known.period_id == period.id
        if late and known.ended_at is not None and period.until_at > known.ended_at:
            known.ended_at = known.end_reason = None
        return
    _open(
        db,
        Alert(
            store_id=zone.store_id,
            kind=AlertKind.area_empty,
            camera_id=zone.camera_id,
            zone_id=zone.id,
            period_id=period.id,
            subject=zone.name,
            source=period.source,
            started_at=since,
            opened_at=now,
        ),
        notify=notify,
    )


def check_queues(db: Session, now: datetime, *, notify: bool = True) -> None:
    cameras = [camera.id for camera in active_cameras(db)]
    zones = {
        zone.id: zone
        for zone in db.scalars(select(Zone).where(Zone.kind == ZoneKind.queue, Zone.camera_id.in_(cameras)))
    }
    watched = watched_cameras(db, now)
    still_open = set()
    for alert in _open_alerts(db, AlertKind.queue_long):
        zone = zones.get(alert.zone_id)
        end = (EndReason.removed, now) if zone is None else _queue_end(db, alert, zone, now, watched)
        if end is None:
            still_open.add(alert.zone_id)
        else:
            _close(db, alert, *end, now, notify=notify)
    current = open_visits(db, zones, now)
    for zone in zones.values():
        if zone.id not in still_open:
            waiting = [visit for visit in current.get(zone.id, []) if is_fresh(visit, now)]
            _open_queue(db, zone, waiting, now, notify=notify)
    db.commit()


def _last_long(visits: list[ZoneVisit], limit: int) -> datetime | None:
    """Saat terakhir sedikitnya `limit` orang berada di antrean bersamaan."""
    # Pada waktu yang sama, yang datang dihitung sebelum yang pergi.
    events = sorted(
        [(visit.started_at, 0) for visit in visits] + [(visit.until_at, 1) for visit in visits]
    )
    last, people = None, 0
    for moment, leaves in events:
        if leaves:
            if people >= limit:
                last = moment
            people -= 1
        else:
            people += 1
    return last


def _queue_end(
    db: Session, alert: Alert, zone: Zone, now: datetime, watched: set[int]
) -> tuple[EndReason, datetime] | None:
    """Alasan dan waktu antrean panjang berakhir, atau None jika masih berlangsung."""
    query = select(ZoneVisit).where(
        ZoneVisit.zone_id == zone.id,
        ZoneVisit.started_at >= alert.started_at - timedelta(days=1),
        ZoneVisit.until_at >= alert.started_at,
    )
    visits = list(db.scalars(query))
    last = _last_long(visits, zone.queue_limit) or alert.started_at
    cut = any(
        visit.state is VisitState.incomplete or (visit.state is VisitState.open and not is_fresh(visit, now))
        for visit in visits
        if visit.until_at >= last
    )
    end = None
    if cut or not (zone.camera_id in watched or any(is_fresh(visit, now) for visit in visits)):
        end = EndReason.unknown, last
    elif now - last >= timedelta(seconds=QUEUE_SECONDS):
        end = EndReason.normal, last
    store = zone.camera.store
    duty = duty_at(alert.started_at, store.opens_at, store.closes_at, store.timezone)
    duty_end = duty[1] if duty else now
    if duty_end <= (end[1] if end else now):
        return EndReason.off_duty, duty_end
    return end


def _open_queue(db: Session, zone: Zone, waiting: list[ZoneVisit], now: datetime, *, notify: bool) -> None:
    """`waiting` diurutkan dari yang paling lama datang."""
    if len(waiting) < zone.queue_limit:
        return
    store = zone.camera.store
    duty = duty_at(now, store.opens_at, store.closes_at, store.timezone)
    if duty is None:
        return
    # Orang yang melengkapi batasnya.
    last = waiting[zone.queue_limit - 1]
    since = max(last.started_at, duty[0])
    if last.until_at - since < timedelta(seconds=QUEUE_SECONDS):
        return
    known = db.scalar(select(Alert).where(Alert.zone_id == zone.id, Alert.started_at == since).limit(1))
    if known is not None:
        # Database sempat mati, jadi datanya terlihat berhenti padahal pengamatannya berlanjut.
        if known.end_reason is EndReason.unknown and known.ended_at is not None and last.until_at > known.ended_at:
            known.ended_at = known.end_reason = None
        return
    _open(
        db,
        Alert(
            store_id=zone.store_id,
            kind=AlertKind.queue_long,
            camera_id=zone.camera_id,
            zone_id=zone.id,
            subject=zone.name,
            source=last.source,
            people=len(waiting),
            started_at=since,
            opened_at=now,
        ),
        notify=notify,
    )


class CameraWatch:
    """Mengingat sejak kapan setiap kamera terputus. Alert yang terbuka tersimpan di database."""

    def __init__(self, *, notify: bool = True) -> None:
        self._notify = notify
        self._offline_since: dict[int, datetime] = {}

    def check(self, db: Session, online: set[str] | None, now: datetime) -> None:
        if online is None:
            # Keadaan kamera tidak diketahui, jadi hitungannya diulang dari nol.
            self._offline_since.clear()
            return
        cameras = {camera.id: camera for camera in active_cameras(db)}
        offline = {camera.id for camera in cameras.values() if camera.path not in online}
        self._offline_since = {id: self._offline_since.get(id, now) for id in offline}
        still_open = set()
        for alert in _open_alerts(db, AlertKind.camera_offline):
            camera = cameras.get(alert.camera_id)
            if camera is None:
                _close(db, alert, EndReason.removed, now, now, notify=self._notify)
            elif camera.id not in offline:
                _close(db, alert, EndReason.online, now, now, notify=self._notify)
            elif (duty := self._duty(camera, alert.started_at)) is None or duty[1] <= now:
                _close(db, alert, EndReason.off_duty, duty[1] if duty else now, now, notify=self._notify)
            else:
                still_open.add(camera.id)
        for id in offline - still_open:
            self._open_if_long(db, cameras[id], now)
        db.commit()

    @staticmethod
    def _duty(camera: Camera, moment: datetime) -> tuple[datetime, datetime] | None:
        return duty_at(moment, camera.store.opens_at, camera.store.closes_at, camera.store.timezone)

    def _open_if_long(self, db: Session, camera: Camera, now: datetime) -> None:
        duty = self._duty(camera, now)
        if duty is None:
            return
        since = max(self._offline_since[camera.id], duty[0])
        if now - since < timedelta(seconds=CAMERA_OFFLINE_SECONDS):
            return
        _open(
            db,
            Alert(
                store_id=camera.store_id,
                kind=AlertKind.camera_offline,
                camera_id=camera.id,
                subject=camera.name,
                source="mediamtx",
                started_at=since,
                opened_at=now,
            ),
            notify=self._notify,
        )
