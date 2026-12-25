import pytest

from app.analytics_status import AnalyticsStatus
from tests.helpers import login_as
from tests.test_live_access import INGEST, packet


def test_status_stopped_after_10_seconds():
    now = [0.0]
    status = AnalyticsStatus(clock=lambda: now[0])
    assert status.current() == "stopped"
    status.observe("deepstream")
    now[0] = 10
    assert status.current() == "live"
    now[0] = 10.1
    assert status.current() == "stopped"


@pytest.mark.parametrize("source, expected", [("sample", "sample"), ("marker", "sample"), ("deepstream", "live")])
def test_status_sample_and_live(client, db, make_user, make_store, make_camera, source, expected):
    camera = make_camera(make_store())
    assert client.get("/api/status").status_code == 401
    login_as(client, db, make_user(store=camera.store))
    assert client.get("/api/status").json() == {"analytics": "stopped"}
    with (
        client.websocket_connect(f"/ws/boxes/{camera.id}") as viewer,
        client.websocket_connect("/internal/ingest", headers=INGEST) as engine,
    ):
        engine.send_text(packet(camera.path, source=source))
        viewer.receive_text()
    assert client.get("/api/status").json() == {"analytics": expected}


def test_python_source_is_live():
    status = AnalyticsStatus()
    status.observe("python")
    assert status.current() == "live"
