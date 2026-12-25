import logging
from datetime import UTC, datetime, timedelta

import httpx2
import pytest
from fastapi.testclient import TestClient

from app.alerts import CameraWatch, check_areas, check_queues
from app.main import create_app
from app.models import Alert, AlertKind, AlertMessage, Role, TelegramLink, VisitState, ZoneKind
from app.telegram import BotError, TelegramBot, handle_update, message_text, send_pending
from tests.helpers import login_as

# 14.02 di Jakarta.
START = datetime(2026, 12, 24, 7, 2, tzinfo=UTC)
EXPIRED = "Tautan ini tidak berlaku lagi. Buat tautan baru di halaman Akun."


def after(minutes=0, seconds=0):
    return START + timedelta(minutes=minutes, seconds=seconds)


def start(code, chat=100, kind="private"):
    return {"update_id": 1, "message": {"chat": {"id": chat, "type": kind}, "text": f"/start {code}"}}


@pytest.fixture
def store(make_store):
    return make_store("Toko A")


@pytest.fixture
def empty(db, store, make_camera, make_zone, make_period):
    """Kasir kosong sejak START. `fill` mengisinya lagi di menit tertentu."""
    area = make_zone(make_camera(store), name="Kasir", kind=ZoneKind.work_area)
    period = make_period(area, "empty", START, after(5), source="deepstream")

    class Empty:
        def open(self):
            check_areas(db, after(5))

        def fill(self, minute):
            period.until_at = period.observed_at = after(minute)
            db.commit()
            make_period(area, "occupied", after(minute), after(minute), source="deepstream")
            check_areas(db, after(minute))

    return Empty()


def statuses(db):
    return [(m.user.username, m.event.value, m.status.value) for m in db.query(AlertMessage).order_by(AlertMessage.id)]


OPENED = "[Toko A] Kasir kosong 5 menit, sejak 14.02"


@pytest.mark.parametrize("fields, event, expected", [
    ({}, "opened", OPENED),
    ({"source": "sample"}, "opened", f"[Data contoh] {OPENED}"),
    ({"ended_at": after(9, 59)}, "ended", "[Toko A] Kasir terisi kembali, kosong selama 9 menit"),
    ({"kind": "camera_offline", "subject": "Area Makan"}, "opened", "[Toko A] Kamera Area Makan terputus sejak 14.02"),
    (
        {"kind": "camera_offline", "subject": "Kamera Uji", "ended_at": after(3)},
        "ended",
        "[Toko A] Kamera Uji tersambung lagi, terputus selama 3 menit",
    ),
    ({"kind": "queue_long", "people": 6}, "opened", "[Toko A] Antrean Kasir 6 orang, sejak 14.02"),
    (
        {"kind": "queue_long", "people": 6, "subject": "Antrean depan", "ended_at": after(7, 30)},
        "ended",
        "[Toko A] Antrean depan kembali normal setelah 7 menit",
    ),
])
def test_message_text(store, fields, event, expected):
    values = {"kind": "area_empty", "subject": "Kasir", "source": "deepstream", "opened_at": after(5, 1)} | fields
    values["kind"] = AlertKind(values["kind"])
    assert message_text(Alert(store=store, started_at=START, **values), event) == expected


def test_queue_back_to_normal_is_sent(db, bot, store, make_user, make_camera, make_zone, make_visit, make_hour):
    make_user(Role.admin, store, telegram_chat_id=100)
    camera = make_camera(store)
    zone = make_zone(camera, name="Kasir", kind=ZoneKind.queue, queue_limit=2)
    visits = [make_visit(zone, START, after(1), "open", person=n, source="python") for n in (1, 2)]
    make_hour(camera, START, observed_at=after(8), source="python")
    check_queues(db, after(1))
    for visit in visits:
        visit.until_at = visit.observed_at = after(7)
        visit.state = VisitState.done
    db.commit()
    check_queues(db, after(8))
    for _ in range(2):
        send_pending(db, bot, after(8))
    assert [text for _chat, text in bot.sent] == [
        "[Toko A] Antrean Kasir 2 orang, sejak 14.02",
        "[Toko A] Antrean Kasir kembali normal setelah 7 menit",
    ]


@pytest.fixture
def admin(client, db, store, make_user):
    user = make_user(Role.admin, store)
    login_as(client, db, user)
    return user


def new_code(client):
    url = client.post("/api/me/telegram/link").json()["url"]
    prefix = "https://t.me/ivs_uji_bot?start="
    assert url.startswith(prefix)
    return url.removeprefix(prefix)


def test_link_once(client, db, bot, admin, make_user, store):
    code = new_code(client)
    assert db.query(TelegramLink).one().code_hash != code
    now = datetime.now(UTC)
    handle_update(db, bot, start(code, kind="group"), now)
    assert bot.sent == [] and admin.telegram_chat_id is None
    handle_update(db, bot, start(code, chat=100), now)
    handle_update(db, bot, start(code, chat=200), now)
    assert bot.sent == [
        (100, f"Telegram terhubung dengan akun {admin.name}. Alert toko akan dikirim ke sini."),
        (200, EXPIRED),
    ]
    assert client.get("/api/me/telegram").json() == {"available": True, "linked": True, "enabled": True}
    db.refresh(admin)
    assert admin.telegram_chat_id == 100


def test_link_expires_after_10_minutes(client, db, bot, admin):
    code = new_code(client)
    handle_update(db, bot, start(code), datetime.now(UTC) + timedelta(minutes=10, seconds=1))
    assert bot.sent == [(100, EXPIRED)]


def test_new_link_cancels_old(client, db, bot, admin):
    old, new = new_code(client), new_code(client)
    handle_update(db, bot, start(old), datetime.now(UTC))
    assert bot.sent == [(100, EXPIRED)]
    handle_update(db, bot, start(new), datetime.now(UTC))
    assert len(bot.sent) == 2 and bot.sent[1][1] != EXPIRED


def test_linking_with_notifications_off_says_so(client, db, bot, store, make_user):
    login_as(client, db, make_user(store=store, username="sari"))
    handle_update(db, bot, start(new_code(client)), datetime.now(UTC))
    text = "Telegram terhubung dengan akun sari. Nyalakan notifikasi di halaman Akun untuk menerima alert."
    assert bot.sent == [(100, text)]


@pytest.mark.parametrize("update", [
    {"update_id": 1},
    {"update_id": 1, "message": {"chat": {"id": 1, "type": "private"}}},
    {"update_id": 1, "message": {"chat": {"id": 1, "type": "private"}, "text": "halo"}},
])
def test_other_messages_are_ignored(db, bot, update):
    handle_update(db, bot, update, datetime.now(UTC))
    assert bot.sent == []


def test_switch_and_unlink(client, db, admin):
    admin.telegram_chat_id = 100
    db.commit()
    off = client.patch("/api/me/telegram", json={"enabled": False})
    assert off.json() == {"available": True, "linked": True, "enabled": False}
    assert client.delete("/api/me/telegram").status_code == 204
    assert client.get("/api/me/telegram").json()["linked"] is False


def test_link_when_telegram_unreachable(client, bot, admin):
    bot.error = BotError("ConnectError")
    response = client.post("/api/me/telegram/link")
    assert (response.status_code, response.json()["detail"]) == (502, "Telegram tidak bisa dihubungi. Coba lagi nanti")


def test_recipients(db, bot, store, empty, make_store, make_user):
    make_user(Role.admin, store, "admin-a", telegram_chat_id=1)
    make_user(Role.admin, make_store(), "admin-b", telegram_chat_id=2)
    make_user(Role.employee, store, "pegawai", telegram_chat_id=3)
    make_user(Role.superadmin, None, "super-mati", telegram_chat_id=4)
    make_user(Role.superadmin, None, "super-nyala", telegram_chat_id=5, telegram_enabled=True)
    make_user(Role.admin, store, "belum-terhubung")
    make_user(Role.admin, store, "nonaktif", telegram_chat_id=6, active=False)
    empty.open()
    send_pending(db, bot, after(5))
    assert sorted(bot.sent) == [(1, OPENED), (5, OPENED)]
    send_pending(db, bot, after(6))
    assert len(bot.sent) == 2


def test_same_chat_gets_one_message(db, bot, store, empty, make_user):
    for _ in range(2):
        make_user(Role.admin, store, telegram_chat_id=1)
    empty.open()
    send_pending(db, bot, after(5))
    empty.fill(9)
    send_pending(db, bot, after(9))
    assert [text for _, text in bot.sent] == [OPENED, "[Toko A] Kasir terisi kembali, kosong selama 9 menit"]


@pytest.mark.parametrize("change", [{"active": False}, {"telegram_enabled": False}, {"telegram_chat_id": None}])
def test_revoked_before_sending(db, bot, store, empty, make_user, change):
    user = make_user(Role.admin, store, "admin-a", telegram_chat_id=1)
    empty.open()
    for field, value in change.items():
        setattr(user, field, value)
    db.commit()
    send_pending(db, bot, after(5))
    assert bot.sent == [] and statuses(db) == [("admin-a", "opened", "failed")]


def test_retry_then_sent(db, bot, store, empty, make_user):
    make_user(Role.admin, store, "admin-a", telegram_chat_id=1)
    empty.open()
    bot.error = BotError("ConnectError")
    tried = []
    for seconds in range(0, 14 * 60, 5):
        before = bot.calls
        send_pending(db, bot, after(5, seconds))
        if bot.calls > before:
            tried.append(seconds)
    assert tried[:7] == [0, 5, 15, 35, 75, 135, 195]
    bot.error = None
    for seconds in range(14 * 60, 16 * 60, 5):
        send_pending(db, bot, after(5, seconds))
    assert bot.sent == [(1, OPENED)] and statuses(db) == [("admin-a", "opened", "sent")]


def test_gives_up_after_15_minutes(db, bot, store, empty, make_user):
    make_user(Role.admin, store, "admin-a", telegram_chat_id=1)
    empty.open()
    bot.error = BotError("ConnectError")
    send_pending(db, bot, after(5))
    bot.error = None
    send_pending(db, bot, after(20, 1))
    assert bot.sent == [] and statuses(db) == [("admin-a", "opened", "failed")]
    alert = db.query(Alert).one()
    assert alert.ended_at is None and alert.read_at is None


def test_retry_after_is_respected(db, bot, store, empty, make_user):
    make_user(Role.admin, store, telegram_chat_id=1)
    empty.open()
    bot.error = BotError("status 429", retry_after=30)
    send_pending(db, bot, after(5))
    bot.error = None
    send_pending(db, bot, after(5, 29))
    assert bot.sent == []
    send_pending(db, bot, after(5, 30))
    assert len(bot.sent) == 1


def test_blocked_bot_unlinks_only_that_user(db, bot, store, empty, make_user):
    gone = make_user(Role.admin, store, "a", telegram_chat_id=1)
    stays = make_user(Role.admin, store, "b", telegram_chat_id=2)
    empty.open()
    bot.errors_by_chat = {1: BotError("status 403", permanent=True, blocked=True)}
    send_pending(db, bot, after(5))
    assert bot.sent == [(2, OPENED)]
    assert statuses(db) == [("a", "opened", "failed"), ("b", "opened", "sent")]
    db.refresh(gone), db.refresh(stays)
    assert (gone.telegram_chat_id, stays.telegram_chat_id) == (None, 2)


def test_ended_not_sent_if_opened_failed(db, bot, store, empty, make_user):
    make_user(Role.admin, store, "a", telegram_chat_id=1)
    empty.open()
    bot.error = BotError("status 400", permanent=True)
    send_pending(db, bot, after(5))
    bot.error = None
    empty.fill(9)
    send_pending(db, bot, after(9))
    assert bot.sent == [] and statuses(db) == [("a", "opened", "failed")]


def test_ended_waits_for_opened(db, bot, store, empty, make_user):
    """Area terisi lagi selama internet putus: kedua pesan tetap sampai, berurutan."""
    make_user(Role.admin, store, telegram_chat_id=1)
    empty.open()
    bot.error = BotError("ConnectError")
    send_pending(db, bot, after(5))
    send_pending(db, bot, after(5, 58))
    empty.fill(6)
    bot.error = None
    send_pending(db, bot, after(6))
    assert bot.sent == []
    send_pending(db, bot, after(6, 10))
    send_pending(db, bot, after(6, 12))
    assert [text for _, text in bot.sent] == [OPENED, "[Toko A] Kasir terisi kembali, kosong selama 6 menit"]


def test_only_filled_and_online_are_announced(db, bot, store, empty, make_user):
    make_user(Role.admin, store, telegram_chat_id=1)
    empty.open()
    send_pending(db, bot, after(5))
    check_areas(db, after(6))  # tidak ada frame baru, jadi statusnya tidak diketahui
    send_pending(db, bot, after(6))
    assert db.query(Alert).one().end_reason == "unknown" and len(bot.sent) == 1


@pytest.mark.parametrize("why, failed", [("internet", True), ("dicabut", False), (None, False)])
def test_failed_delivery_shows_in_history(client, db, bot, store, empty, make_user, why, failed):
    user = make_user(Role.admin, store, telegram_chat_id=1)
    login_as(client, db, user)
    empty.open()
    if why == "internet":
        bot.error = BotError("ConnectError")
    if why == "dicabut":
        user.telegram_enabled = False
        db.commit()
    send_pending(db, bot, after(5))
    send_pending(db, bot, after(20, 1))
    (alert,) = client.get(f"/api/stores/{store.id}/alerts").json()
    assert alert["telegram_failed"] is failed


def test_token_never_logged(caplog):
    caplog.set_level(logging.DEBUG)
    bot = TelegramBot("123:RAHASIA", url="http://127.0.0.1:9")
    for call in (bot.username, lambda: bot.updates(None), lambda: bot.send(1, "halo")):
        with pytest.raises(BotError) as error:
            call()
        assert "RAHASIA" not in str(error.value) + repr(error.value)
    assert "RAHASIA" not in caplog.text


@pytest.mark.parametrize("status, body, expected", [
    (403, {"ok": False}, (None, True, True)),
    (400, {"ok": False}, (None, True, False)),
    (429, {"ok": False, "parameters": {"retry_after": 7}}, (7, False, False)),
    (500, None, (None, False, False)),
])
def test_bot_errors(caplog, status, body, expected):
    caplog.set_level(logging.DEBUG)
    response = httpx2.Response(status, json=body) if body else httpx2.Response(status, text="<html>")
    bot = TelegramBot("123:RAHASIA", transport=httpx2.MockTransport(lambda _request: response))
    with pytest.raises(BotError) as error:
        bot.send(1, "halo")
    assert (error.value.retry_after, error.value.permanent, error.value.blocked) == expected
    assert "RAHASIA" not in caplog.text


def test_bot_requests():
    seen = []

    def answer(request):
        seen.append((request.url.path, request.read()))
        result = {"username": "ivs_uji_bot"} if "getMe" in request.url.path else [{"update_id": 5}]
        return httpx2.Response(200, json={"ok": True, "result": result})

    bot = TelegramBot("123:X", transport=httpx2.MockTransport(answer))
    assert bot.username() == bot.username() == "ivs_uji_bot"
    assert bot.updates(5) == [{"update_id": 5}]
    assert [path for path, _ in seen] == ["/bot123:X/getMe", "/bot123:X/getUpdates"]


def test_without_token(db, settings, media, store, empty, make_user):
    admin = make_user(Role.admin, store, telegram_chat_id=1)
    with TestClient(create_app(settings, media=media, background=False)) as client:
        login_as(client, db, admin)
        assert client.get("/api/me/telegram").json() == {"available": False, "linked": True, "enabled": True}
        response = client.post("/api/me/telegram/link")
        assert (response.status_code, response.json()["detail"]) == (409, "Telegram belum disiapkan di server")
    check_areas(db, after(5), notify=False)
    watch = CameraWatch(notify=False)
    watch.check(db, set(), START)
    watch.check(db, set(), after(1))
    assert db.query(Alert).count() == 2 and db.query(AlertMessage).count() == 0
